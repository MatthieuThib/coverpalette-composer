from os import environ
from logging import getLogger, basicConfig, INFO

from composition_generator import CompositionGenerator


basicConfig(
    level=INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = getLogger()


def main():
    logger.info(f"{__name__.upper()} Service starting")

    # Run once at startup
    composition_generator = CompositionGenerator(
        kafka_bootstrap_servers=environ["KAFKA_BOOTSTRAP_SERVERS"],
        kafka_sasl_username=environ["KAFKA_SASL_USERNAME"],
        kafka_sasl_password=environ["KAFKA_SASL_PASSWORD"],
        kafka_spotify_topic=environ["KAFKA_SPOTIFY_TOPIC"],
        kafka_composition_topic=environ["KAFKA_COMPOSITION_TOPIC"],
    )
    composition_generator.run()

if __name__ == "__main__":
    main()
