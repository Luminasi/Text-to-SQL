import json
import os

from app.db import MEMORY_FILE, ensure_data_dir


def read_messages() -> list[dict]:
    # 文件不存在 → 返回 []
    # 内容不是 list → 返回 []
    # 丢掉非 dict 的项、丢掉 role 不在 ("user", "assistant") 里的项
    # ⚠️ 不要在 import 时建文件
    if not os.path.exists(MEMORY_FILE):
        return []
    try:
        with open(MEMORY_FILE,encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                return []
            return [item for item in data if isinstance(item, dict) and item.get("role") in ("user", "assistant")]
    except(json.JSONDecodeError, OSError):
        return []
    
def write_messages(messages: list[dict]) -> None:
    ensure_data_dir()
    # DATA_DIR 不存在先建
    # 原子写三步：先写 memory.json.tmp → 再 os.replace(tmp, MEMORY_FILE)
    # 中文不转义（ensure_ascii=False）、indent=2
    TEMP_FILE = MEMORY_FILE.with_name(MEMORY_FILE.name + ".tmp")
    with open(TEMP_FILE, "w",encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)
    os.replace(TEMP_FILE, MEMORY_FILE)
