import logging
import os
from pathlib import Path
from dotenv import load_dotenv
import yaml


load_dotenv()

logger = logging.getLogger(__name__)

# In a container (or anywhere the layout differs) set CONFIG_PATH instead.
_DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "config.yaml"
_path = Path(os.environ.get("CONFIG_PATH", _DEFAULT_PATH))

with open(_path) as f: # read at module load
	config = yaml.safe_load(f)
if not isinstance(config, dict):
	raise ValueError(f"{_path} must contain a YAML mapping, got {type(config).__name__}")
logger.info("Loaded config from %s", _path)

del f, _path, _DEFAULT_PATH