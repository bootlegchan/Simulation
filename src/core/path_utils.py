
from pathlib import Path

def get_project_root() -> Path:

    return Path(__file__).resolve().parent.parent.parent

def get_default_data_dir() -> Path:

    return get_project_root() / "data"
