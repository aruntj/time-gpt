from pathlib import Path
import subprocess
import logging

# Ensure logging is configured (in case this module is run directly)
if not logging.getLogger().handlers:
    from time_gpt.logging_config import setup_logging

    setup_logging()

logger = logging.getLogger(__name__)


def _prepare_tsdb_data(
    data_directory: Path,
    thanos_convert_config_path: Path,
):
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{data_directory}:/source",
        "-v",
        f"{thanos_convert_config_path}:/config/bucket-config.yaml",
        "quay.io/cortexproject/thanosconvert:latest",
        "-config",
        "/config/bucket-config.yaml",
        "--log.level=debug",
    ]
    logger.info(
        f"Preparing TSDB data in {data_directory} using Thanos Convert with command: {' '.join(cmd)}"
    )
    if not subprocess.run(cmd).returncode == 0:
        raise RuntimeError("Thanos Convert failed to prepare TSDB data")


def _copy_tsdb_data(
    data_directory: Path,
    destination_volume: str,
):
    cmd = [
        "docker",
        "run",
        "--rm",
        "-v",
        f"{destination_volume}:/data",
        "-v",
        f"{data_directory}:/src:ro",
        "ghcr.io/containeroo/alpine-toolbox:latest",
        "sh",
        "-c",
        "rsync -r --ignore-existing --exclude='.*' /src/ /data/blocks/",
    ]
    logger.info(
        f"Copying data from {data_directory} to volume {destination_volume} with command: {' '.join(cmd)}"
    )
    if not subprocess.run(cmd).returncode == 0:
        raise RuntimeError("Failed to copy TSDB data to destination volume")


def ingest(
    root: Path,
    data_directory: Path,
):
    thanos_convert_config = root / "dev" / "thanosconvert" / "bucket-config.yaml"
    _prepare_tsdb_data(data_directory, thanos_convert_config)
    _copy_tsdb_data(data_directory, "dev_cortex_data")


__all__ = ["ingest"]
