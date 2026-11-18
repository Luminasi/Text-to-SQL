import pytest

import app.db as db
import app.repositories.memory as repo
from app.core.exceptions import AppError
from app.services.memory import Memory


@pytest.fixture
def isolated_memory(tmp_path, monkeypatch):
    # 把 DATA_DIR 和 MEMORY_FILE 都指到 pytest 自动创建的临时目录，
    # 这样测试全程不会碰真实的 data/ 目录，也不会把项目里的 memory.json 写脏；
    # 每个测试独享一个临时目录，互不干扰。
    tmp_data_dir = tmp_path / "data"
    tmp_memory_file = tmp_data_dir / "memory.json"
    monkeypatch.setattr(db, "DATA_DIR", tmp_data_dir)
    monkeypatch.setattr(repo, "MEMORY_FILE", tmp_memory_file)
    return Memory()


# 测试目标：add_exchange 能正常写入一条 user + assistant，顺序正确、内容正确、同轮共用同一个时间戳
def test_add_exchange_basic(isolated_memory):
    isolated_memory.add_exchange("你好", "你好，有什么我可以帮助你的吗？")
    records = isolated_memory.get_all()
    assert len(records) == 2
    assert [r["role"] for r in records] == ["user", "assistant"]
    assert records[0]["content"] == "你好"
    assert records[0]["at"] == records[1]["at"]


# 测试目标：同样的问 + 同样的答再写一遍应该被去重，返回 False，且总条数不变
def test_duplicate_exchange_skipped(isolated_memory):
    r1 = isolated_memory.add_exchange("你好", "在")
    r2 = isolated_memory.add_exchange("你好", "在")
    assert r1 is True
    assert r2 is False
    assert len(isolated_memory.get_all()) == 2


# 测试目标：超过 max_records 之后只保留最后 keep_records 条（裁剪后条数保持偶数，避免断轮）
# 流程：max_records=6, keep_records=2，连续写 4 轮（共 8 条）→ 第 4 轮超限才裁剪 → 最终只剩最后一轮 [u3, a3]
def test_overflow_keeps_tail(tmp_path, monkeypatch):
    tmp_data_dir = tmp_path / "data"
    tmp_memory_file = tmp_data_dir / "memory.json"
    monkeypatch.setattr(db, "DATA_DIR", tmp_data_dir)
    monkeypatch.setattr(repo, "MEMORY_FILE", tmp_memory_file)

    memory = Memory(max_records=6, keep_records=2)
    for i in range(4):
        memory.add_exchange(f"u{i}", f"a{i}")

    records = memory.get_all()
    assert len(records) == 2
    assert [r["content"] for r in records] == ["u3", "a3"]


# 测试目标：strip 后为空的 user 或 assistant 应该直接抛 AppError（EMPTY_MESSAGE），不写入任何东西
def test_blank_input_rejected(isolated_memory):
    with pytest.raises(AppError) as e1:
        isolated_memory.add_exchange("   ", "在。")
    assert e1.value.code == "EMPTY_MESSAGE"
    with pytest.raises(AppError) as e2:
        isolated_memory.add_exchange("你好", "  ")
    assert e2.value.code == "EMPTY_MESSAGE"
    assert isolated_memory.get_all() == []

# 测试目标：get_recent 在边界输入下的行为
# - n <= 0 一律返回空列表
# - 正数 n 返回最后 n 条记录
def test_get_recent_boundary(isolated_memory):
    isolated_memory.add_exchange("u1", "a1")
    isolated_memory.add_exchange("u2", "a2")

    assert isolated_memory.get_recent(0) == []
    assert isolated_memory.get_recent(-5) == []

    last2 = isolated_memory.get_recent(2)
    assert len(last2) == 2
    assert [r["content"] for r in last2] == ["u2", "a2"]