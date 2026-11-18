from app.repositories.memory import read_messages as READ, write_messages as WRITE
from datetime import datetime
from app.core.config import settings
from app.core.exceptions import AppError

MAX_RECORDS = settings.max_records
KEEP_RECORDS = settings.keep_records

class Memory:
    def get_all(self) -> list[dict]:
        return READ()

    def get_recent(self, n: int) -> list[dict]:
        if n <= 0:
            return []
        return READ()[-n:]
    # n <= 0 → []；否则取尾部 n 条
    def add_exchange(self, user: str, assistant: str) -> bool:
        user = user.strip()
        assistant = assistant.strip()
        if not user or not assistant:
            raise AppError(code="EMPTY_MESSAGE", message="user 和 assistant 不能为空", status_code=422)
        records = READ()
        for i in range(len(records) - 1):
            a, b = records[i], records[i + 1]
            if (
                    a.get("role") == "user"
                    and b.get("role") == "assistant"
                    and a.get("content") == user
                    and b.get("content") == assistant
            ):
                return False
        at = datetime.now().astimezone().isoformat()
        records.append({"role": "user", "content": user, "at": at})
        records.append({"role": "assistant", "content": assistant, "at": at})
        if len(records) > self.max_records:
            keep = self.keep_records + self.keep_records % 2
            records = records[-keep:]
        WRITE(records)
        return True

    def __init__(self, max_records: int = MAX_RECORDS, keep_records: int = KEEP_RECORDS):
        self.max_records = max_records
        self.keep_records = keep_records