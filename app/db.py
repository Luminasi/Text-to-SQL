from app.core.config import settings

DATA_DIR = settings.data_dir
DB_FILE = DATA_DIR / "sales.db"
MEMORY_FILE = DATA_DIR / "memory.json"


def ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
