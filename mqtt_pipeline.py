import json
import logging
import time
from datetime import datetime, timezone

import joblib
import paho.mqtt.client as mqtt

BROKER_HOST = "localhost"
BROKER_PORT = 1883
SENSOR_TOPIC = "factory/sensor/reading"
CONTROL_TOPIC = "factory/machine/control"
MODEL_PATH = "anomaly_model.pkl"
ANOMALY_PROB_THRESHOLD = 0.5
CONSEC_ANOMALIES_TO_STOP = 1

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("mqtt_pipeline")


class AnomalyPipeline:
    def __init__(self):
        bundle = joblib.load(MODEL_PATH)
        self.model = bundle["model"]
        self.features = bundle["features"]
        self._consec_anomalies = 0
        log.info(f"Model loaded. Features expected: {self.features}")

    def predict(self, reading):
        try:
            row = [[reading[f] for f in self.features]]
        except KeyError as e:
            raise ValueError(f"Missing field in reading: {e}")

        pred = int(self.model.predict(row)[0])
        proba = float(self.model.predict_proba(row)[0][1])

        is_anomaly = pred == 1 and proba >= ANOMALY_PROB_THRESHOLD
        self._consec_anomalies = self._consec_anomalies + 1 if is_anomaly else 0
        should_stop = self._consec_anomalies >= CONSEC_ANOMALIES_TO_STOP

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "input": reading,
            "prediction": pred,
            "anomaly_probability": round(proba, 4),
            "is_anomaly": is_anomaly,
            "action": "STOP_MACHINE" if should_stop else "CONTINUE",
        }


pipeline = None


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        log.info(f"Connected to broker. Subscribing to '{SENSOR_TOPIC}'")
        client.subscribe(SENSOR_TOPIC, qos=1)
    else:
        log.error(f"Connection failed, reason code: {reason_code}")


def on_message(client, userdata, msg):
    global pipeline
    try:
        reading = json.loads(msg.payload.decode("utf-8"))
    except json.JSONDecodeError:
        log.error(f"Invalid JSON on {msg.topic}: {msg.payload}")
        return

    try:
        result = pipeline.predict(reading)
    except ValueError as e:
        log.error(str(e))
        return

    payload = json.dumps(result)
    client.publish(CONTROL_TOPIC, payload, qos=1)

    if result["action"] == "STOP_MACHINE":
        log.warning(f"ANOMALY DETECTED -> STOP_MACHINE | {payload}")
    else:
        log.info(f"Normal reading -> CONTINUE | prob={result['anomaly_probability']}")


def main():
    global pipeline
    pipeline = AnomalyPipeline()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="anomaly-inference-service")
    client.on_connect = on_connect
    client.on_message = on_message

    while True:
        try:
            client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
            break
        except (ConnectionRefusedError, OSError) as e:
            log.error(f"Broker not reachable ({e}), retrying in 5s...")
            time.sleep(5)

    client.loop_forever()


if __name__ == "__main__":
    main()
