from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 数据存放目录与数据库文件
DATA_DIR = BASE_DIR / "data"
DB_FILE = DATA_DIR / "sales.db"
MEMORY_FILE = DATA_DIR / "memory.json"

def ensure_data_dir():
    DATA_DIR.mkdir(parents=True, exist_ok=True)