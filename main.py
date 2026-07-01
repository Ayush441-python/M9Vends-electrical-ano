import os
import sys
import threading
import time

import model
import mqtt_pipeline
import simulate_sensor


def ensure_model():
    if not os.path.exists(model.MODEL_PATH):
        if not os.path.exists(model.DATA_PATH):
            print(f"Missing {model.DATA_PATH}, cannot train")
            sys.exit(1)
        model.train()
    else:
        print(f"Found existing {model.MODEL_PATH}, skipping training")


def run_pipeline():
    mqtt_pipeline.main()


def run_simulator():
    time.sleep(3)
    simulate_sensor.main()


def main():
    ensure_model()

    pipeline_thread = threading.Thread(target=run_pipeline, daemon=True)
    pipeline_thread.start()

    try:
        run_simulator()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
