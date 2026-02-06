from pydantic_settings import BaseSettings
from pydantic import Field
from pathlib import Path
import yaml


class Settings(BaseSettings):
    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # Machine identification
    machine_id: str = "default"

    # Paths
    models_dir: Path = Path("./data/models")
    cache_dir: Path = Path("./data/cache")

    # Resource limits (can be customized per machine)
    max_concurrent_inference: int = 2
    max_model_memory_gb: float = 4.0

    # Database
    database_url: str = "sqlite:///./data/server.db"

    class Config:
        env_prefix = "SERVER_"
        env_file = ".env"


def load_machine_config(config_path: Path = Path("config.yaml")) -> dict:
    """Load machine-specific configuration from YAML file."""
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    return {}


# Load settings with machine config overrides
_machine_config = load_machine_config()
settings = Settings(**_machine_config)
