#!/usr/bin/env python3

import os
import time
import logging
import serial
import paho.mqtt.client as mqtt

from prometheus_client import Counter, Gauge, start_http_server

# Configuracion MQTT
MQTT_ADDRESS = os.getenv("MQTT_ADDRESS")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))

# Configuracion del registro
logging.basicConfig(
    filename="/mqtt_exporter/log/register.log",
    level=logging.DEBUG
)

LOG = logging.getLogger("[mqtt-exporter]")

# Metricas de Prometheus
prom_msg_counter = Counter(
    "number_msgs", "Number of received messages"
)

metrics = {
    "temp_c": Gauge("temp_c", "Temperature Celsius"),
    "temp_F": Gauge("temp_F", "Temperature Fahrenheit"),
    "switch": Gauge("switch", "Switch state")
}

# Suscripcion a los tres topics
def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        LOG.info("Connected to Mosquitto")

        for topic in metrics:
            client.subscribe(topic)
    else:
        LOG.error("Connection error: %s", rc)

# Recepcion de mensajes MQTT
def on_message(client, userdata, msg):
    try:
        topic = msg.topic
        value = float(msg.payload.decode())

        if topic in metrics:
            metrics[topic].set(value)
            prom_msg_counter.inc()

            LOG.info("Topic: %s, Value: %s", topic, value)

    except (ValueError, UnicodeDecodeError):
        LOG.error("Invalid message")

def main():

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    client.on_connect = on_connect
    client.on_message = on_message

    # Servidor de metricas
    start_http_server(9000)

    # Conexion con Mosquitto
    while True:
        try:
            client.connect(MQTT_ADDRESS, MQTT_PORT, 60)
            break
        except OSError:
            time.sleep(5)

    client.loop_start()

    # Puerto serie
    ser = serial.Serial(
        port="/dev/ttyACM0",
        baudrate=115200,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE,
        bytesize=serial.EIGHTBITS,
        timeout=2
    )

    ser.reset_input_buffer()

    while True:
        try:
            line = ser.readline().decode("ascii").strip()

            topic, value = line.split()
            value = float(value)

            if topic in metrics:
                client.publish(
                    topic=topic,
                    payload=value,
                    qos=0,
                    retain=False
                )

                print(f"{topic}: {value}", flush=True)

        except (ValueError, UnicodeDecodeError):
            continue

if __name__ == "__main__":
    main()