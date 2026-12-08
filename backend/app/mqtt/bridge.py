"""TLS-only Paho bridge with exact topic checks and no secret logging."""

import json
import logging
import os
import ssl
from threading import Lock
from typing import Callable
from uuid import uuid4

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from app.core.mqtt_config import MqttConfig
from app.schemas.messaging import CommandAck, CommandRequest, ROOM_DEVICES, SensorAck, SensorCommandRequest, Telemetry
from app.services.state import RuntimeState

log = logging.getLogger(__name__)
BASE = "ecohome/v1"
TELEMETRY_TOPICS = {f"{BASE}/telemetry/{room}": room for room in ROOM_DEVICES}
ACK_TOPIC = f"{BASE}/acks"
SENSOR_CONTROL_TOPIC = "ecohome/v2/sensor-control"
SENSOR_ACK_TOPIC = "ecohome/v2/sensor-acks"


class MqttBridge:
    def __init__(self, config: MqttConfig, state: RuntimeState):
        self.config = config
        self.state = state
        self._status = "unconfigured" if not config.password else "disconnected"
        self._lock = Lock()
        self._client: mqtt.Client | None = None
        # A second local Uvicorn worker must not evict the first MQTT session.
        self.client_id = f"ecohome-backend-{os.getpid()}-{uuid4().hex[:8]}"
        self._pending_subscriptions: dict[int, str] = {}
        self._confirmed_subscriptions: set[str] = set()
        self._failed_subscriptions: set[str] = set()
        self.on_disconnect: Callable[[], None] | None = None

    @property
    def status(self) -> str:
        with self._lock:
            return self._status

    @property
    def sensor_control_ready(self) -> bool:
        with self._lock:
            return self._status == "connected" and SENSOR_ACK_TOPIC in self._confirmed_subscriptions

    def _set_status(self, status: str):
        with self._lock:
            was_connected = self._status == "connected"
            self._status = status
        if was_connected and status != "connected" and self.on_disconnect is not None:
            self.on_disconnect()

    def diagnostics(self) -> dict:
        with self._lock:
            return {"connection": self._status, "client_id": self.client_id,
                    "expected_subscriptions": len(TELEMETRY_TOPICS) + 2,
                    "confirmed_subscriptions": sorted(self._confirmed_subscriptions),
                    "failed_subscriptions": sorted(self._failed_subscriptions)}

    def start(self):
        if not self.config.password:
            return
        context = ssl.create_default_context(cafile=str(self.config.ca_file))
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.client_id,
                             protocol=mqtt.MQTTv311, clean_session=True)
        client.username_pw_set(self.config.username, self.config.password)
        client.tls_set_context(context)
        client.reconnect_delay_set(min_delay=2, max_delay=30)
        client.on_connect = self._on_connect
        client.on_connect_fail = self._on_connect_fail
        client.on_disconnect = self._on_disconnect
        client.on_subscribe = self._on_subscribe
        client.on_message = self._on_message
        self._client = client
        self._set_status("connecting")
        client.connect_async(self.config.host, self.config.port, keepalive=30)
        client.loop_start()

    def stop(self):
        if self._client is not None:
            self._client.disconnect()
            self._client.loop_stop()
            self._client = None
            self._set_status("disconnected")

    def _on_connect(self, client, _userdata, _flags, reason_code, _properties):
        if reason_code != 0:
            self._set_status("disconnected")
            log.warning("MQTT connection refused (code %s)", reason_code)
            return
        with self._lock:
            self._pending_subscriptions.clear()
            self._confirmed_subscriptions.clear()
            self._failed_subscriptions.clear()
        for topic in (*TELEMETRY_TOPICS, ACK_TOPIC, SENSOR_ACK_TOPIC):
            result, mid = client.subscribe(topic, qos=1)
            with self._lock:
                if result == mqtt.MQTT_ERR_SUCCESS:
                    self._pending_subscriptions[mid] = topic
                else:
                    self._failed_subscriptions.add(topic)
        self._set_status("connected")

    def _on_disconnect(self, _client, _userdata, _flags, _reason_code, _properties):
        self._set_status("disconnected")
        with self._lock:
            self._pending_subscriptions.clear()
            self._confirmed_subscriptions.clear()

    def _on_connect_fail(self, _client, _userdata):
        self._set_status("disconnected")
        log.warning("MQTT connection attempt failed; reconnect scheduled")

    def _on_subscribe(self, _client, _userdata, mid, reason_codes, _properties):
        with self._lock:
            topic = self._pending_subscriptions.pop(mid, None)
            if topic is None:
                return
            if reason_codes and all(not code.is_failure for code in reason_codes):
                self._confirmed_subscriptions.add(topic)
            else:
                self._failed_subscriptions.add(topic)
                log.warning("MQTT subscription rejected for %s", topic)

    def _on_message(self, _client, _userdata, message):
        if len(message.payload) > 4096:
            return
        try:
            payload = json.loads(message.payload.decode("utf-8"), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
            if message.topic in TELEMETRY_TOPICS:
                sample = Telemetry.model_validate(payload)
                if sample.room_id == TELEMETRY_TOPICS[message.topic]:
                    self.state.receive_telemetry(sample)
            elif message.topic == ACK_TOPIC:
                if not self.state.receive_ack(CommandAck.model_validate(payload)):
                    log.warning("Ignored unmatched MQTT command acknowledgement")
            elif message.topic == SENSOR_ACK_TOPIC:
                if not self.state.receive_sensor_ack(SensorAck.model_validate(payload)):
                    log.warning("Ignored unmatched MQTT sensor acknowledgement")
        except (UnicodeError, ValueError, ValidationError, TypeError):
            log.warning("Rejected invalid MQTT payload on %s", message.topic)

    def publish_command(self, request: CommandRequest) -> str | None:
        if self.status != "connected" or self._client is None:
            return None
        command_id = str(uuid4())
        payload = {"schema_version": 1, "message_type": "command", "command_id": command_id,
                   "device_id": request.device_id, "is_on": request.is_on}
        self.state.register_command(command_id, request.device_id, request.is_on)
        info = self._client.publish(f"{BASE}/commands/{request.device_id}",
                                    json.dumps(payload, separators=(",", ":")), qos=1, retain=False)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            self.state.drop_command(command_id)
            return None
        return command_id

    def publish_sensor_command(self, request: SensorCommandRequest) -> str | None:
        if self.status != "connected" or self._client is None:
            return None
        command_id = str(uuid4())
        payload = {"schema_version": 2, "message_type": "sensor_command", "command_id": command_id,
                   **request.model_dump(exclude_none=True)}
        self.state.register_sensor_command(command_id, request)
        info = self._client.publish(SENSOR_CONTROL_TOPIC, json.dumps(payload, separators=(",", ":")),
                                    qos=1, retain=False)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            self.state.drop_sensor_command(command_id)
            return None
        return command_id
