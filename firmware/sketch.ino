#include <Arduino.h>
#include <ArduinoJson.h>
#include <DHTesp.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <time.h>
#include <cstring>
#include <esp_system.h>
#include "emqx_ca.h"
#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif
#include <math.h>

// ESP32 DevKit V1: GPIO16/17 are labelled RX2/TX2 in diagram.json.
struct RoomConfig {
  const char *id;
  uint8_t dhtPin;
  uint8_t pirPin;
  uint8_t ldrPin;
};

constexpr RoomConfig ROOMS[] = {
  {"living-room", 16, 19, 32},
  {"bedroom", 17, 21, 33},
  {"kitchen", 18, 22, 34},
};
constexpr size_t ROOM_COUNT = sizeof(ROOMS) / sizeof(ROOMS[0]);

struct DeviceConfig {
  const char *id;
  uint8_t roomIndex;
  uint8_t pin;
  uint16_t ratedPowerW;
  bool isOn;
};

DeviceConfig devices[] = {
  {"living-room-lamp", 0, 13, 12, false},
  {"living-room-ac", 0, 25, 750, false},
  {"bedroom-lamp", 1, 14, 12, false},
  {"bedroom-ac", 1, 26, 500, false},
  {"kitchen-lamp", 2, 23, 10, false},
  {"kitchen-fan", 2, 27, 45, false},
};
constexpr size_t DEVICE_COUNT = sizeof(devices) / sizeof(devices[0]);
DHTesp dhtSensors[ROOM_COUNT];

constexpr char NODE_ID[] = "ecohome-esp32-01";
constexpr uint32_t TELEMETRY_INTERVAL_MS = 5000;
constexpr uint32_t WIFI_TIMEOUT_MS = 10000;
constexpr uint32_t WIFI_RETRY_MS = 15000;
constexpr uint32_t MQTT_RETRY_MS = 15000;
constexpr char MQTT_HOST[] = "z1f11121.ala.asia-southeast1.emqxsl.com";
constexpr uint16_t MQTT_PORT = 8883;
constexpr char MQTT_USERNAME[] = "ecohome-esp32";
constexpr char MQTT_ACK_TOPIC[] = "ecohome/v1/acks";
constexpr float LDR_RL10_KOHM = 50.0f;
constexpr float LDR_GAMMA = 0.7f;
constexpr float LDR_FIXED_KOHM = 10.0f;
constexpr float LDR_VCC = 3.3f;
constexpr float ADC_MAX = 4095.0f;  // analogReadResolution(12)

uint32_t sequenceNumber = 0;
uint32_t lastTelemetryAt = 0;
uint32_t wifiAttemptStartedAt = 0;
uint32_t lastWifiAttemptAt = 0;
bool wifiAttemptInProgress = false;
bool wifiAttempted = false;
String serialLine;
WiFiClientSecure secureClient;
PubSubClient mqttClient(secureClient);
uint32_t lastMqttAttemptAt = 0;
bool mqttAttempted = false;
bool timeSyncStarted = false;
String mqttClientId;

void setDevice(size_t index, bool on) {
  if (index >= DEVICE_COUNT) return;
  devices[index].isOn = on;
  digitalWrite(devices[index].pin, on ? HIGH : LOW);
}

void setAllDevices(bool on) {
  for (size_t i = 0; i < DEVICE_COUNT; ++i) setDevice(i, on);
}

void startWifiAttempt(uint32_t now) {
  WiFi.begin("Wokwi-GUEST", "", 6);
  wifiAttemptStartedAt = now;
  lastWifiAttemptAt = now;
  wifiAttemptInProgress = true;
  wifiAttempted = true;
}

void serviceWifi(uint32_t now) {
  if (WiFi.status() == WL_CONNECTED) {
    wifiAttemptInProgress = false;
    if (!timeSyncStarted) {
      configTime(0, 0, "pool.ntp.org");  // TLS certificate validation; no telemetry timestamp is fabricated.
      timeSyncStarted = true;
    }
    return;
  }
  if (wifiAttemptInProgress) {
    if (static_cast<uint32_t>(now - wifiAttemptStartedAt) >= WIFI_TIMEOUT_MS) {
      WiFi.disconnect();
      wifiAttemptInProgress = false;
    }
    return;
  }
  if (!wifiAttempted || static_cast<uint32_t>(now - lastWifiAttemptAt) >= WIFI_RETRY_MS) {
    startWifiAttempt(now);
  }
}

void handleMqttMessage(char *topic, byte *payload, unsigned int length) {
  if (length == 0 || length > 384) return;
  JsonDocument command;
  if (deserializeJson(command, payload, length) != DeserializationError::Ok || command.overflowed()) return;
  if (command["schema_version"] != 1 || command["message_type"] != "command" ||
      !command["device_id"].is<const char *>() || !command["is_on"].is<bool>() ||
      !command["command_id"].is<const char *>()) return;
  const char *deviceId = command["device_id"];
  const char *commandId = command["command_id"];
  if (strlen(commandId) != 36) return;
  for (size_t i = 0; i < DEVICE_COUNT; ++i) {
    const String expectedTopic = String("ecohome/v1/commands/") + devices[i].id;
    if (expectedTopic != topic || strcmp(deviceId, devices[i].id) != 0) continue;
    const bool on = command["is_on"].as<bool>();
    setDevice(i, on);
    JsonDocument ack;
    ack["schema_version"] = 1;
    ack["message_type"] = "command_ack";
    ack["node_id"] = NODE_ID;
    ack["command_id"] = commandId;
    ack["device_id"] = devices[i].id;
    ack["is_on"] = on;
    ack["ok"] = true;
    String ackPayload;
    serializeJson(ack, ackPayload);
    mqttClient.publish(MQTT_ACK_TOPIC, ackPayload.c_str(), false);
    return;
  }
}

void serviceMqtt(uint32_t now) {
  if (WiFi.status() != WL_CONNECTED) {
    if (mqttClient.connected()) mqttClient.disconnect();
    return;
  }
  if (ECOHOME_MQTT_PASSWORD[0] == '\0') return;
  if (mqttClient.connected()) {
    mqttClient.loop();
    return;
  }
  if (time(nullptr) < 1700000000) return;  // Wait for a real clock before validating TLS.
  if (mqttAttempted && static_cast<uint32_t>(now - lastMqttAttemptAt) < MQTT_RETRY_MS) return;
  mqttAttempted = true;
  lastMqttAttemptAt = now;
  if (mqttClient.connect(mqttClientId.c_str(), MQTT_USERNAME, ECOHOME_MQTT_PASSWORD)) {
    for (size_t i = 0; i < DEVICE_COUNT; ++i) {
      const String topic = String("ecohome/v1/commands/") + devices[i].id;
      if (!mqttClient.subscribe(topic.c_str(), 1)) Serial.println("MQTT subscribe request failed");
    }
    Serial.println("MQTT connected");
  } else {
    Serial.println("MQTT reconnect scheduled");
  }
}

// Wokwi's LDR module has an LDR over a fixed 10 kOhm resistor. At 3.3 V,
// Vout/Vcc = Rldr/(Rldr+10k). This 12-bit conversion is approximate; ESP32
// ADC nonlinearity and low-light saturation limit real-world accuracy.
float readLightLux(uint8_t pin) {
  const int raw = analogRead(pin);
  if (raw <= 0 || raw >= static_cast<int>(ADC_MAX)) return NAN;
  const float voltage = static_cast<float>(raw) * LDR_VCC / ADC_MAX;
  if (!isfinite(voltage) || voltage <= 0.0f || voltage >= LDR_VCC) return NAN;
  const float resistanceKohm = LDR_FIXED_KOHM * voltage / (LDR_VCC - voltage);
  if (!isfinite(resistanceKohm) || resistanceKohm <= 0.0f) return NAN;
  const float lux = 10.0f * powf(LDR_RL10_KOHM / resistanceKohm, 1.0f / LDR_GAMMA);
  return isfinite(lux) && lux >= 0.0f ? lux : NAN;
}

void readAndEmitRoom(size_t roomIndex) {
  const RoomConfig &room = ROOMS[roomIndex];
  const TempAndHumidity climate = dhtSensors[roomIndex].getTempAndHumidity();
  const bool climateValid = dhtSensors[roomIndex].getStatus() == DHTesp::ERROR_NONE;
  const float lux = readLightLux(room.ldrPin);
  const int motion = digitalRead(room.pirPin);

  JsonDocument doc;
  doc["schema_version"] = 1;
  doc["message_type"] = "telemetry";
  doc["node_id"] = NODE_ID;
  doc["room_id"] = room.id;
  if (++sequenceNumber == 0) ++sequenceNumber;  // Keep the sequence positive after wrap.
  doc["sequence"] = sequenceNumber;
  doc["uptime_ms"] = millis();
  doc["wifi_connected"] = (WiFi.status() == WL_CONNECTED);
  if (climateValid && isfinite(climate.temperature) && climate.temperature >= -40.0f && climate.temperature <= 80.0f) {
    doc["temperature_c"] = climate.temperature;
  } else {
    doc["temperature_c"] = nullptr;
  }
  if (climateValid && isfinite(climate.humidity) && climate.humidity >= 0.0f && climate.humidity <= 100.0f) {
    doc["humidity_pct"] = climate.humidity;
  } else {
    doc["humidity_pct"] = nullptr;
  }
  if (isfinite(lux)) {
    doc["light_lux"] = lux;
  } else {
    doc["light_lux"] = nullptr;
  }
  if (motion == LOW || motion == HIGH) {
    doc["motion_detected"] = (motion == HIGH);
  } else {
    doc["motion_detected"] = nullptr;
  }

  JsonArray roomDevices = doc["devices"].to<JsonArray>();
  for (size_t i = 0; i < DEVICE_COUNT; ++i) {
    if (devices[i].roomIndex != roomIndex) continue;
    JsonObject device = roomDevices.add<JsonObject>();
    device["device_id"] = devices[i].id;
    device["rated_power_w"] = devices[i].ratedPowerW;
    device["is_on"] = devices[i].isOn;
  }
  if (!doc.overflowed()) {
    serializeJson(doc, Serial);
    Serial.println();
    if (WiFi.status() == WL_CONNECTED && mqttClient.connected()) {
      String payload;
      serializeJson(doc, payload);
      const String topic = String("ecohome/v1/telemetry/") + room.id;
      if (!mqttClient.publish(topic.c_str(), payload.c_str(), false)) {
        Serial.println("MQTT telemetry publish failed");
      }
    }
  }
}

void emitCommandAck(const String &target, bool on, bool ok) {
  JsonDocument doc;
  doc["message_type"] = "command_ack";
  doc["target"] = target;
  doc["is_on"] = on;
  doc["ok"] = ok;
  if (!doc.overflowed()) {
    serializeJson(doc, Serial);
    Serial.println();
  }
}

void handleSerialLine(String line) {
  line.trim();
  line.toLowerCase();
  const int separator = line.lastIndexOf(' ');
  if (separator <= 0) {
    emitCommandAck(line, false, false);
    return;
  }
  const String target = line.substring(0, separator);
  const String action = line.substring(separator + 1);
  if (action != "on" && action != "off") {
    emitCommandAck(target, false, false);
    return;
  }
  const bool on = action == "on";
  if (target == "all") {
    setAllDevices(on);
    emitCommandAck(target, on, true);
    return;
  }
  for (size_t i = 0; i < DEVICE_COUNT; ++i) {
    if (target == devices[i].id) {
      setDevice(i, on);
      emitCommandAck(target, on, true);
      return;
    }
  }
  emitCommandAck(target, on, false);
}

void serviceSerial() {
  // Bound work per loop so a long input stream cannot starve sensors/WiFi.
  for (uint8_t processed = 0; processed < 64 && Serial.available() > 0; ++processed) {
    const char incoming = static_cast<char>(Serial.read());
    if (incoming == '\r' || incoming == '\n') {
      if (serialLine.length() > 0) handleSerialLine(serialLine);
      serialLine = "";
    } else if (serialLine.length() < 63) {
      serialLine += incoming;
    } else {
      serialLine = "";  // Discard an overlong command.
    }
  }
}

void setup() {
  Serial.begin(115200);
  serialLine.reserve(64);
  mqttClientId = String(NODE_ID) + "-" + String(esp_random(), HEX);
  Serial.print("MQTT client ID: ");
  Serial.println(mqttClientId);
  for (size_t i = 0; i < DEVICE_COUNT; ++i) {
    pinMode(devices[i].pin, OUTPUT);
    setDevice(i, false);
  }
  for (size_t i = 0; i < ROOM_COUNT; ++i) {
    pinMode(ROOMS[i].pirPin, INPUT);
    pinMode(ROOMS[i].ldrPin, INPUT);
    dhtSensors[i].setup(ROOMS[i].dhtPin, DHTesp::DHT22);
  }
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  secureClient.setCACert(EMQX_CA_CERT);
  secureClient.setTimeout(3000);
  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setCallback(handleMqttMessage);
  mqttClient.setBufferSize(2048);
  mqttClient.setSocketTimeout(3);
  WiFi.mode(WIFI_STA);
  startWifiAttempt(millis());
  lastTelemetryAt = millis();
}

void loop() {
  const uint32_t now = millis();
  serviceWifi(now);
  serviceMqtt(now);
  serviceSerial();
  if (static_cast<uint32_t>(now - lastTelemetryAt) >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryAt = now;
    for (size_t i = 0; i < ROOM_COUNT; ++i) readAndEmitRoom(i);
  }
  delay(1);
}
