from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
SAMPLES = ROOT / "samples"
DATA = ROOT / "data"
FIELD_MAP_PATH = CONFIG / "field_map.json"
SETTINGS_PATH = CONFIG / "settings.json"
