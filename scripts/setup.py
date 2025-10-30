from pathlib import Path
import subprocess
from .ingest import ingest


def _bring_down_containers(docker_compose_file: Path):
    print("bringing down docker containers")
    subprocess.run(
        ["docker", "compose", "-f", str(docker_compose_file), "down"],
        check=True,
    )


def _bring_up_containers(docker_compose_file: Path):
    print("bringing up docker containers")
    subprocess.run(
        ["docker", "compose", "-f", str(docker_compose_file), "up", "-d"],
        check=True,
    )


def _ingest_tsdb_data(root: Path):
    data_directory = root / "data"
    print(f"Starting ingestion of TSDB data from {data_directory}")
    ingest(root, data_directory)
    # for data in data_directory.iterdir():
    #     if data.is_dir():
    #         ingest(root, data)


def setup():
    """Project setup routine.

    Steps:
    1. Bring down any running docker-compose services.
    2. Ingest time series DB data into Prometheus data directory.
    3. Bring services back up.
    """
    root = Path(__file__).resolve().parent.parent
    print(f"Project root at {root}")
    docker_compose_file = root / "dev" / "docker-compose.yml"
    _bring_down_containers(docker_compose_file)
    _ingest_tsdb_data(root)
    _bring_up_containers(docker_compose_file)


if __name__ == "__main__":
    setup()
