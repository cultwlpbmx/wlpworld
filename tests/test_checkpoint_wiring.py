"""Checkpoint (resume layer) wiring tests — 2026-10-05.

锁定"接线"是否真的成立：checkpoint.py 建好很久却从未接进 recall/CLI/MCP，
本测试守住"recall 能恢复、as_prompt_block 会置顶、finish 后不再恢复"。

纯 stdlib + tmp_path，无外部依赖。
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from three_layer_memory.core import Memory, RecallResult  # noqa: E402
from three_layer_memory import checkpoint as cp  # noqa: E402


def _make_lib(root: Path) -> Path:
    """最小项目库骨架（三层的路径存在即可）。"""
    for d in ("表层", "中层", "深层"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "表层" / "00-项目总览.md").write_text("# 总览\n宗旨…\n", encoding="utf-8")
    (root / "表层" / "01-待完成任务.md").write_text("# 待办\n- [ ] x\n", encoding="utf-8")
    (root / "中层" / "INDEX-任务流水.md").write_text("| 日期 | 文件 | 一句话 |\n|---|---|---|\n", encoding="utf-8")
    (root / "深层" / "AI深度思考.md").write_text("## 2026-01-01 x\n\nold\n", encoding="utf-8")
    return root


# ---- 1. as_prompt_block 置顶中断段 ----

def test_as_prompt_block_places_interrupted_on_top():
    r = RecallResult(overview="o", todo="t", unknowns="u", interrupted="[INTERRUPTED] task: x")
    block = r.as_prompt_block()
    assert "# Interrupted session (resume here)" in block
    # 必须在 overview 之前
    assert block.index("Interrupted session") < block.index("Surface — overview")


def test_as_prompt_block_no_interrupted_when_empty():
    r = RecallResult(overview="o", todo="t", unknowns="u")
    assert "Interrupted session" not in r.as_prompt_block()


# ---- 2. recall 自动恢复 stale checkpoint ----

def test_recall_surfaces_interrupted_checkpoint(tmp_path):
    lib = _make_lib(tmp_path)
    cp.create_checkpoint(lib, task="接线 checkpoint", agent="test",
                         steps=["read", "wire", "test"])
    cp.complete_step(lib, "read")
    # 手动把 last_heartbeat 调旧，制造"中断"（stale）
    p = lib / ".progress" / "checkpoint.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    r = Memory(lib).recall()
    assert r.interrupted, "recall 应恢复中断会话摘要"
    assert "接线 checkpoint" in r.interrupted
    assert "read" in r.interrupted  # 已完成步
    assert r.as_prompt_block().lstrip().startswith("# Interrupted session")


def test_recall_no_interrupted_when_no_checkpoint(tmp_path):
    lib = _make_lib(tmp_path)
    r = Memory(lib).recall()
    assert r.interrupted == ""


def test_recall_ignores_active_checkpoint(tmp_path):
    """未过 stale 阈值的活跃 checkpoint 不应被当成'中断'。"""
    lib = _make_lib(tmp_path)
    cp.create_checkpoint(lib, task="进行中", agent="test")
    r = Memory(lib).recall()  # 刚创建，不 stale
    assert r.interrupted == ""


def test_recall_can_disable_checkpoint(tmp_path):
    lib = _make_lib(tmp_path)
    cp.create_checkpoint(lib, task="x", agent="test")
    p = lib / ".progress" / "checkpoint.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    r = Memory(lib).recall(checkpoint=False)
    assert r.interrupted == ""


# ---- 3. finish → 不再恢复 ----

def test_finish_checkpoint_stops_recovery(tmp_path):
    lib = _make_lib(tmp_path)
    cp.create_checkpoint(lib, task="x", agent="test")
    p = lib / ".progress" / "checkpoint.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["last_heartbeat"] = "2020-01-01T00:00:00+00:00"
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    assert cp.restore_checkpoint(lib) is not None  # 中断可恢复

    cp.finish_checkpoint(lib)
    assert cp.restore_checkpoint(lib) is None       # 完成后不可恢复
    assert Memory(lib).recall().interrupted == ""
    # 归档落盘
    assert list((lib / ".progress" / "archive").glob("checkpoint_*.json"))


# ---- 4. Memory 薄封装可用 ----

def test_memory_checkpoint_methods(tmp_path):
    lib = _make_lib(tmp_path)
    m = Memory(lib)
    c = m.start_checkpoint(task="t", agent="a", steps=["s1", "s2"])
    assert c["task"] == "t"
    hb = m.heartbeat(current_step="s1", context_notes="note")
    assert hb["context_notes"] == "note"
    st = m.complete_step("s1")
    assert "s1" in st["completed_steps"]
    assert m.finish_checkpoint()["status"] == "completed"
