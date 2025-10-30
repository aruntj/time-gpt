"""Time-GPT package initialization."""

from .logging_config import setup_logging

# Set up default logging configuration
setup_logging()

__all__ = ["setup_logging"]
