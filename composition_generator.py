from datetime import datetime
from json import dumps, loads
from logging import getLogger, basicConfig, INFO
from typing import Set

from kafka import KafkaProducer, KafkaConsumer

from utils import (
    get_image_from_url,
    extract_colors,
    create_album_composition,
    convert_img_to_base64,
)

basicConfig(
    level=INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = getLogger(__name__)


class CompositionGenerator:
    def __init__(
            self,
            kafka_bootstrap_servers: str,
            kafka_sasl_username: str,
            kafka_sasl_password: str,
            kafka_spotify_topic: str,
            kafka_composition_topic: str,
    ):
        self.kafka_spotify_consumer_group = "composition-generator-spotify"
        self.kafka_bootstrap_servers = kafka_bootstrap_servers
        self.kafka_sasl_username = kafka_sasl_username
        self.kafka_sasl_password = kafka_sasl_password
        self.kafka_spotify_topic = kafka_spotify_topic
        self.kafka_composition_topic = kafka_composition_topic

        self.kafka_spotify_consumer = KafkaConsumer(
            self.kafka_spotify_topic,
            bootstrap_servers=self.kafka_bootstrap_servers,
            sasl_mechanism="SCRAM-SHA-256",
            sasl_plain_username=self.kafka_sasl_username,
            sasl_plain_password=self.kafka_sasl_password,
            security_protocol="SASL_SSL",
            ssl_cafile="ca.pem",
            auto_offset_reset='earliest',
            enable_auto_commit=True,
            group_id=self.kafka_spotify_consumer_group,
            key_deserializer=lambda x: x.decode("utf-8") if x else None,
            value_deserializer=lambda x: loads(x.decode("utf-8")) if x else None,
        )

        self.kafka_composition_producer = KafkaProducer(
            bootstrap_servers=self.kafka_bootstrap_servers,
            sasl_mechanism="SCRAM-SHA-256",
            sasl_plain_username=self.kafka_sasl_username,
            sasl_plain_password=self.kafka_sasl_password,
            security_protocol="SASL_SSL",
            ssl_cafile="ca.pem",
            key_serializer=lambda x: x.encode("utf-8"),
            value_serializer=lambda v: dumps(v, ensure_ascii=False).encode("utf-8"),
        )

    def process_new_compositions(self):
        # Use the spotify consumer as an infinite iterator to process new incoming messages
        for message in self.kafka_spotify_consumer:
            try:
                logger.info(f"Received message: {message.value}")

                # Extraire les données du message
                payload = message.value.get("payload")
                img = get_image_from_url(url=payload["cover_url"])
                colors = extract_colors(image=img)
                composition = create_album_composition(
                    title=payload["album"],
                    img=img,
                    colors=colors
                )
                img_b64 = convert_img_to_base64(composition)

                key = payload["id"]
                value = {
                    "payload": {
                        "id": payload["id"],
                        "album": payload["album"],
                        "artists": payload["artists"],
                        "colors": colors,
                        "composition": img_b64
                    },
                    "metadata": {
                        "timestamp": datetime.now().isoformat()
                    }
                }

                # Envoyer vers le topic de composition
                self.kafka_composition_producer.send(self.kafka_composition_topic, key=key, value=value)
                self.kafka_composition_producer.flush()
                logger.info(f"Sent composition to topic {self.kafka_composition_topic}: {payload['id']}")

            except Exception as e:
                logger.error(f"Error processing message: {e}", exc_info=True)
                continue

    def run(self):
        self.process_new_compositions()
