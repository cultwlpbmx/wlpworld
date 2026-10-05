"""Integrity ledger tests — 2026-10-05.

守"防篡改/防误删"的接口契约：attest 建链、verify 检出改动/新增/删除、
链断裂被识别（历史 entry 被改写）、validate 会报。

纯 stdlib + tmp_path。
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from three_layer_memory import integrity as ig  # noqa: E402
from three_layer_memory.core import Memory  # noqa: E402


def _make_lib(root: Path) -> Path:
    for d in ("表层", "中层", "深层"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "表层" / "00-项目总览.md").write_text("# 总览\n", encoding="utf-8")
    (root / "表层" / "01-待完成任务.md").write_text("- [ ] x\n", encoding="utf-8")
    (root / "中层" / "INDEX-任务流水.md").write_text("| 日期 | 文件 |\n|---|---|\n", encoding="utf-8")
    (root / "深层" / "AI深度思考.md").write_text("## 2026-01-01 x\n\n> agent: t\n", encoding="utf-8")
    return root


# ---- 1. attest + verify 基线 ----

def test_attest_then_verify_clean(tmp_path):
    lib = _make_lib(tmp_path)
    e = ig.attest(lib, agent="test", note="baseline")
    assert e["chain"] and e["prev"] == ""
    r = ig.verify(lib)
    assert r["ok"] and r["chain_ok"] and r["entries"] == 1
    assert r["changed"] == [] and r["added"] == [] and r["deleted"] == []


def test_manifest_excludes_temp_dirs(tmp_path):
    lib = _make_lib(tmp_path)
    (lib / ".progress").mkdir()
    (lib / ".progress" / "checkpoint.json").write_text("{}", encoding="utf-8")
    (lib / ".integrity").mkdir(exist_ok=True)
    m = ig.manifest(lib)
    assert not any(".progress" in k or ".integrity" in k for k in m)
    assert "表层/00-项目总览.md" in m


# ---- 2. 检出改动 / 新增 / 删除 ----

def test_verify_detects_change(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="test")
    f = lib / "表层" / "01-待完成任务.md"
    f.write_text("- [x] 改过了\n", encoding="utf-8")   # 篡改/编辑
    r = ig.verify(lib)
    assert "表层/01-待完成任务.md" in r["changed"]
    assert r["ok"]                          # 改动不是"误删"，ok 仍为真
    assert not r["chain_ok"] is False       # 链本身没断


def test_verify_detects_delete(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="test")
    (lib / "中层" / "INDEX-任务流水.md").unlink()      # 误删
    r = ig.verify(lib)
    assert "中层/INDEX-任务流水.md" in r["deleted"]
    assert r["ok"] is False                 # 删除 → 不 ok（误删信号）


def test_verify_detects_add(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="test")
    (lib / "中层" / "2026-10-05_x.md").write_text("new\n", encoding="utf-8")
    r = ig.verify(lib)
    assert "中层/2026-10-05_x.md" in r["added"]


# ---- 3. 链断裂（历史被改写）----

def test_verify_detects_tampered_history(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="a", note="1")
    ig.attest(lib, agent="a", note="2")
    p = lib / ".integrity" / "ledger.jsonl"
    lines = p.read_text(encoding="utf-8").splitlines()
    e0 = json.loads(lines[0])
    e0["files"]["表层/00-项目总览.md"] = "0"*64      # 篡改历史清单
    lines[0] = json.dumps(e0, ensure_ascii=False, sort_keys=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = ig.verify(lib)
    assert r["chain_ok"] is False and r["ok"] is False


# ---- 4. validate 集成 ----

def test_validate_reports_deleted_via_ledger(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="test")
    (lib / "深层" / "AI深度思考.md").unlink()
    res = Memory(lib).validate()
    assert any("DELETED" in x for x in res.violations), res.violations


def test_validate_reports_broken_chain(tmp_path):
    lib = _make_lib(tmp_path)
    ig.attest(lib, agent="test")
    p = lib / ".integrity" / "ledger.jsonl"
    e = json.loads(p.read_text(encoding="utf-8").strip())
    e["chain"] = "deadbeef"                          # 直接改链值
    p.write_text(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    res = Memory(lib).validate()
    assert any("chain broken" in x for x in res.violations), res.violations
