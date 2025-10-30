from pathlib import Path
import subprocess
import logging
from .ingest import ingest
from time_gpt.logging_config import setup_logging

# Set up logging for this script
setup_logging()
logger = logging.getLogger(__name__)


def _bring_down_containers(docker_compose_file: Path):
    logger.info("bringing down docker containers")
    subprocess.run(
        ["docker", "compose", "-f", str(docker_compose_file), "down"],
        check=True,
    )


def _bring_up_containers(docker_compose_file: Path):
    logger.info("bringing up docker containers")
    subprocess.run(
        ["docker", "compose", "-f", str(docker_compose_file), "up", "-d"],
        check=True,
    )


def _ingest_tsdb_data(root: Path):
    data_directory = root / "data"
    logger.info(f"Starting ingestion of TSDB data from {data_directory}")
    ingest(root, data_directory)


def setup():
    """Project setup routine."""
    root = Path(__file__).resolve().parent.parent
    logger.info(f"Project root at {root}")
    docker_compose_file = root / "dev" / "docker-compose.yml"
    _bring_down_containers(docker_compose_file)
    _ingest_tsdb_data(root)
    _bring_up_containers(docker_compose_file)


if __name__ == "__main__":
    setup()
