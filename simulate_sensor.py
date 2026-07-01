import json
import random
import time

import paho.mqtt.client as mqtt

BROKER_HOST = "localhost"
BROKER_PORT = 1883
SENSOR_TOPIC = "factory/sensor/reading"
CONTROL_TOPIC = "factory/machine/control"

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sensor-simulator")


def on_control_message(client, userdata, msg):
    print(f"[control] {msg.payload.decode()}")


def make_reading(anomaly=False):
    if anomaly:
        return {
            "voltage": round(random.uniform(260, 300), 2),
            "current": round(random.uniform(15, 25), 2),
            "temperature": round(random.uniform(80, 100), 2),
        }
    return {
        "voltage": round(random.uniform(215, 225), 2),
        "current": round(random.uniform(4, 8), 2),
        "temperature": round(random.uniform(30, 45), 2),
    }


def main():
    client.on_message = on_control_message
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.subscribe(CONTROL_TOPIC)
    client.loop_start()

    print("Publishing simulated readings. Ctrl+C to stop.")
    try:
        while True:
            anomaly = random.random() < 0.2
            reading = make_reading(anomaly)
            client.publish(SENSOR_TOPIC, json.dumps(reading), qos=1)
            print(f"[sensor] {reading} {'(anomaly-like)' if anomaly else ''}")
            time.sleep(2)
    except KeyboardInterrupt:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
