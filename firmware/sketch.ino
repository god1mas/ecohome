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
constexpr char SENSOR_CONTROL_TOPIC[] = "ecohome/v2/sensor-control";
constexpr char SENSOR_ACK_TOPIC[] = "ecohome/v2/sensor-acks";
constexpr char *SENSOR_NAMES[] = {"temperature_c", "humidity_pct", "light_lux", "motion_detected"};
bool simulationMode = false;
struct SensorOverride { bool enabled[4] = {}; float value[4] = {}; };
SensorOverride sensorOverrides[ROOM_COUNT];
String recentSensorIds[12];
String recentSensorAcks[12];
size_t nextSensorAck = 0;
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

int sensorIndex(const char *name) {
  for (int i = 0; i < 4; ++i) if (strcmp(name, SENSOR_NAMES[i]) == 0) return i;
  return -1;
}

bool validUuid(const char *id) {
  if (strlen(id) != 36) return false;
  for (int i = 0; i < 36; ++i) {
    if (i == 8 || i == 13 || i == 18 || i == 23) { if (id[i] != '-') return false; }
    else if (!isxdigit(static_cast<unsigned char>(id[i]))) return false;
  }
  return true;
}

void sensorAck(const char *id, const char *operation, const char *room, const char *sensor,
               bool ok, const char *error) {
  JsonDocument ack;
  ack["schema_version"] = 2;
  ack["message_type"] = "sensor_ack";
  ack["node_id"] = NODE_ID;
  ack["command_id"] = id;
  ack["operation"] = operation;
  ack["room_id"] = room;
  ack["sensor"] = sensor;
  ack["mode"] = simulationMode ? "simulation" : "live";
  ack["ok"] = ok;
  if (!ok) ack["error"] = error;
  String output;
  serializeJson(ack, output);
  mqttClient.publish(SENSOR_ACK_TOPIC, output.c_str(), false);
  recentSensorIds[nextSensorAck] = id;
  recentSensorAcks[nextSensorAck] = output;
  nextSensorAck = (nextSensorAck + 1) % 12;
}

void handleSensorControl(byte *payload, unsigned int length) {
  if (length == 0 || length > 512) return;
  JsonDocument command;
  if (deserializeJson(command, payload, length) != DeserializationError::Ok || command.overflowed()) return;
  if (command["schema_version"] != 2 || command["message_type"] != "sensor_command" ||
      !command["command_id"].is<const char *>()) return;
  const char *id = command["command_id"];
  if (!validUuid(id)) return;
  for (size_t i = 0; i < 12; ++i) {
    if (recentSensorIds[i] == id) {
      mqttClient.publish(SENSOR_ACK_TOPIC, recentSensorAcks[i].c_str(), false);
      return;
    }
  }
  const char *operation = command["operation"].is<const char *>() ? command["operation"].as<const char *>() : "";
  const char *room = command["room_id"].is<const char *>() ? command["room_id"].as<const char *>() : "";
  const char *sensor = command["sensor"].is<const char *>() ? command["sensor"].as<const char *>() : "";
  if (strcmp(operation, "mode") == 0 && command["mode"].is<const char *>()) {
    const char *requested = command["mode"];
    if (strcmp(requested, "live") == 0 || strcmp(requested, "simulation") == 0) {
      simulationMode = strcmp(requested, "simulation") == 0;
      if (!simulationMode) for (size_t r = 0; r < ROOM_COUNT; ++r)
        for (int s = 0; s < 4; ++s) sensorOverrides[r].enabled[s] = false;
      sensorAck(id, operation, room, sensor, true, "");
      return;
    }
  }
  int roomIndex = -1;
  for (size_t i = 0; i < ROOM_COUNT; ++i) if (strcmp(room, ROOMS[i].id) == 0) roomIndex = static_cast<int>(i);
  const int field = sensorIndex(sensor);
  if (roomIndex >= 0 && field >= 0 && simulationMode && strcmp(operation, "clear") == 0) {
    sensorOverrides[roomIndex].enabled[field] = false;
    sensorAck(id, operation, room, sensor, true, "");
    return;
  }
  if (roomIndex >= 0 && field >= 0 && simulationMode && strcmp(operation, "set") == 0) {
    bool valid = false;
    float value = 0;
    if (field == 3 && command["value"].is<bool>()) {
      value = command["value"].as<bool>() ? 1.0f : 0.0f;
      valid = true;
    } else if (field != 3 && (command["value"].is<float>() || command["value"].is<int>())) {
      value = command["value"].as<float>();
      valid = isfinite(value) && ((field == 0 && value >= -40 && value <= 80) ||
        (field == 1 && value >= 0 && value <= 100) || (field == 2 && value >= 0 && value <= 100000));
    }
    if (valid) {
      sensorOverrides[roomIndex].value[field] = value;
      sensorOverrides[roomIndex].enabled[field] = true;
      sensorAck(id, operation, room, sensor, true, "");
      return;
    }
  }
  sensorAck(id, operation, room, sensor, false, simulationMode ? "invalid_request" : "live_mode");
}

void handleMqttMessage(char *topic, byte *payload, unsigned int length) {
  if (strcmp(topic, SENSOR_CONTROL_TOPIC) == 0) { handleSensorControl(payload, length); return; }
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
    if (!mqttClient.subscribe(SENSOR_CONTROL_TOPIC, 1)) Serial.println("Sensor control subscribe failed");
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
  doc["schema_version"] = 2;
  doc["message_type"] = "telemetry";
  doc["node_id"] = NODE_ID;
  doc["room_id"] = room.id;
  if (++sequenceNumber == 0) ++sequenceNumber;  // Keep the sequence positive after wrap.
  doc["sequence"] = sequenceNumber;
  doc["uptime_ms"] = millis();
  doc["wifi_connected"] = (WiFi.status() == WL_CONNECTED);
  doc["sensor_mode"] = simulationMode ? "simulation" : "live";
  JsonObject rawSensors = doc["raw_sensors"].to<JsonObject>();
  JsonObject sources = doc["sensor_sources"].to<JsonObject>();
  if (climateValid && isfinite(climate.temperature) && climate.temperature >= -40.0f && climate.temperature <= 80.0f) {
    rawSensors["temperature_c"] = climate.temperature;
  } else {
    rawSensors["temperature_c"] = nullptr;
  }
  if (climateValid && isfinite(climate.humidity) && climate.humidity >= 0.0f && climate.humidity <= 100.0f) {
    rawSensors["humidity_pct"] = climate.humidity;
  } else {
    rawSensors["humidity_pct"] = nullptr;
  }
  if (isfinite(lux)) {
    rawSensors["light_lux"] = lux;
  } else {
    rawSensors["light_lux"] = nullptr;
  }
  if (motion == LOW || motion == HIGH) {
    rawSensors["motion_detected"] = (motion == HIGH);
  } else {
    rawSensors["motion_detected"] = nullptr;
  }
  for (int s = 0; s < 4; ++s) {
    const bool overridden = simulationMode && sensorOverrides[roomIndex].enabled[s];
    sources[SENSOR_NAMES[s]] = overridden ? "override" : "raw";
    if (overridden) {
      if (s == 3) doc[SENSOR_NAMES[s]] = sensorOverrides[roomIndex].value[s] > 0.5f;
      else doc[SENSOR_NAMES[s]] = sensorOverrides[roomIndex].value[s];
    } else {
      doc[SENSOR_NAMES[s]] = rawSensors[SENSOR_NAMES[s]];
    }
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
