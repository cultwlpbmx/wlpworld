"""P0 security/reliability regression tests — 2026-12-24 global audit fixes.

Covers:
- core.log: `version` path traversal + INDEX table formatting/escaping
- core.consolidate: real OS append (not read-modify-write)
- integrity: corrupted ledger tail is detected (no silent truncation)
- checkpoint: restore is read-only; naive timestamps tolerated; unique tmp path
- oss_sync: sync scope limited to memory layers; pull path traversal blocked
- auto_sync: api_key-only mode pushes; default cloud_server is HTTPS
- MCP: os imported; revisit registered before mcp.run(); empty-library tools no KeyError
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from three_layer_memory import core  # noqa: E402
from three_layer_memory import integrity as ig  # noqa: E402
from three_layer_memory import checkpoint as cp  # noqa: E402
from three_layer_memory.core import Memory  # noqa: E402
from three_layer_memory.oss_sync import OSSSync, _should_sync  # noqa: E402
from three_layer_memory.auto_sync import AutoSync  # noqa: E402


def _make_lib(root: Path) -> Path:
    for d in ("表层", "中层", "深层"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "表层" / "00-项目总览.md").write_text("# 总览\n", encoding="utf-8")
    (root / "表层" / "01-待完成任务.md").write_text("- [ ] x\n", encoding="utf-8")
    (root / "中层" / "INDEX-任务流水.md").write_text(
        "# INDEX\n\n| 日期 | 任务记录 | 一句话 |\n|------|----------|--------|\n", encoding="utf-8")
    (root / "深层" / "AI深度思考.md").write_text("## 2026-01-01 x\n\nold\n", encoding="utf-8")
    return root


# ---------- core.log: version traversal & INDEX ----------

def test_log_sanitizes_version_path_traversal(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    m = Memory(lib)
    p = m.log(version="a/../../../../evil", summary="穿越测试", agent="t")
    assert p.resolve().parent == (lib / "中层").resolve()
    assert p.exists()
    assert ".." not in p.name and "/" not in p.name and "\\" not in p.name
    assert not (tmp_path / "evil_.md").exists()
    # nothing escaped the library
    for f in tmp_path.rglob("*.md"):
        assert lib.resolve() in f.resolve().parents


def test_log_escapes_summary_and_keeps_index_table_contiguous(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    m = Memory(lib)
    m.log(version="V1", summary="first | pipe\nsecond", agent="t")
    m.log(version="V2", summary="later", agent="t")
    text = (lib / "中层" / "INDEX-任务流水.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    idx = next(i for i, l in enumerate(lines) if l.startswith("|------"))
    # two rows immediately follow the separator; no blank line fragments the table
    assert lines[idx + 1].startswith("| 20")
    assert lines[idx + 2].startswith("| 20")
    assert "first \\| pipe second" in lines[idx + 1] + lines[idx + 2]
    r = m.recall()
    summaries = [x["summary"] for x in r.recent_middle]
    assert "later" in summaries
    assert "first | pipe second" in summaries


# ---------- consolidate: true append ----------

def test_consolidate_uses_atomic_append(monkeypatch, tmp_path):
    lib = _make_lib(tmp_path / "lib")
    m = Memory(lib)
    calls = []
    orig = core._atomic_append
    monkeypatch.setattr(core, "_atomic_append", lambda path, content: (calls.append((path, content)), orig(path, content)))
    m.consolidate(topic="t1", review="r1", plan="p1", risk="k1", forecast="f1", agent="t")
    m.consolidate(topic="t2", review="r2", plan="p2", risk="k2", forecast="f2", agent="t")
    assert len(calls) == 2
    assert all(path == m.p["deep_file"] for path, _ in calls)
    deep = m.p["deep_file"].read_text(encoding="utf-8")
    assert "t1" in deep and "t2" in deep
    assert deep.count("## ") >= 3  # initial section + 2 new


# ---------- integrity: corrupted tail ----------

def test_integrity_corrupted_tail_detected(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    ig.attest(lib, agent="a", note="1")
    ig.attest(lib, agent="a", note="2")
    p = lib / ".integrity" / "ledger.jsonl"
    lines = p.read_text(encoding="utf-8").splitlines()
    lines[1] = "{corrupted json"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    r = ig.verify(lib)
    assert r["ok"] is False
    assert r["chain_ok"] is False
    assert "ledger_error" in r and "line 2" in r["ledger_error"]
    # validate must surface the corruption as an ERROR (not silently ignore)
    res = Memory(lib).validate()
    assert any("integrity ledger corrupted" in x for x in res.violations), res.violations
    # attesting onto a corrupted ledger must refuse
    with pytest.raises(ValueError):
        ig.attest(lib, agent="a", note="3")


# ---------- checkpoint: read path + naive timestamp ----------

def test_restore_checkpoint_does_not_create_progress_dir(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    assert cp.restore_checkpoint(lib) is None
    assert not (lib / ".progress").exists()


def test_restore_checkpoint_tolerates_naive_timestamp(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    cp.create_checkpoint(lib, task="x", agent="t")
    p = lib / ".progress" / "checkpoint.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["last_heartbeat"] = "2020-01-01T00:00:00"  # naive legacy timestamp
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    r = cp.restore_checkpoint(lib)
    assert r is not None and r["task"] == "x" and r["_age_minutes"] > 0


# ---------- oss_sync: scope + traversal ----------

def test_oss_should_sync_scope_only_memory_layers(tmp_path):
    lib = tmp_path / "lib"
    assert _should_sync(lib / "表层" / "00.md", lib)
    assert _should_sync(lib / "中层" / "archive" / "old.md", lib)
    assert _should_sync(lib / ".progress" / "checkpoint.json", lib)
    assert not _should_sync(lib / "README.md", lib)
    assert not _should_sync(lib / "package.json", lib)
    assert not _should_sync(lib / "secrets.json", lib)
    assert not _should_sync(lib / ".sync-version.json", lib)
    assert not _should_sync(lib / "docs" / "note.md", lib)


def test_oss_local_path_rejects_traversal(tmp_path):
    syncer = OSSSync.__new__(OSSSync)
    syncer.prefix = "memory-sync/"
    lib = tmp_path / "lib"
    lib.mkdir()
    assert syncer._local_path("memory-sync/表层/a.md", lib) == (lib / "表层" / "a.md").resolve()
    for bad in [
        "memory-sync/../evil.md",
        "memory-sync/a/../../evil.md",
        "memory-sync/..\\evil.md",
        "other-prefix/evil.md",
        "memory-sync/",
    ]:
        with pytest.raises(ValueError):
            syncer._local_path(bad, lib)


# ---------- auto_sync: api_key-only mode ----------

def test_auto_sync_api_key_only_pushes_and_pulls(monkeypatch, tmp_path):
    lib = _make_lib(tmp_path / "lib")
    monkeypatch.setattr(AutoSync, "_verify_api_key", lambda self: {"user_id": 1})
    calls = []
    monkeypatch.setattr(AutoSync, "_cloud_sync", lambda self, direction: (calls.append(direction) or {"ok": True, "direction": direction}))
    m = AutoSync(Memory(lib), api_key="tlam_sk_test")
    assert m.cloud_server.startswith("https://")
    m.log(version="V1", summary="x", agent="t")   # must trigger push in api_key-only mode
    assert calls == ["push"]
    m.recall()                                     # must trigger pull in api_key-only mode
    assert calls == ["push", "pull"]
    assert m.force_push() == {"ok": True, "direction": "push"}
    assert m.force_pull() == {"ok": True, "direction": "pull"}


def test_auto_sync_cloud_sync_sends_api_key_in_header_not_query(monkeypatch, tmp_path):
    import urllib.request
    lib = _make_lib(tmp_path / "lib")
    monkeypatch.setattr(AutoSync, "_verify_api_key", lambda self: {"user_id": 1})
    captured = {}

    class _Resp:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self): return b'{"ok": true}'

    def fake_urlopen(req, timeout=0):
        captured["url"] = req.full_url
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        return _Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    m = AutoSync(Memory(lib), api_key="tlam_sk_test")
    assert m._cloud_sync("push") == {"ok": True}
    assert "api_key=" not in captured["url"]
    assert captured["url"].startswith("https://")
    assert captured["headers"].get("authorization") == "Bearer tlam_sk_test"


# ---------- MCP server fixes ----------

def _load_mcp():
    pytest.importorskip("mcp", reason="optional MCP extra is not installed")
    path = ROOT / "examples" / "mcp_server.py"
    spec = importlib.util.spec_from_file_location("wlp_mcp_server_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_mcp_imports_os_and_revisit_defined_before_main(tmp_path):
    src = (ROOT / "examples" / "mcp_server.py").read_text(encoding="utf-8")
    assert "import os" in src.splitlines()
    assert src.rfind("if __name__") > src.rfind("def three_layer_revisit")
    mod = _load_mcp()
    assert hasattr(mod, "three_layer_revisit")


def test_mcp_empty_library_tools_do_not_keyerror(tmp_path):
    lib = _make_lib(tmp_path / "lib")
    (lib / "深层" / "AI深度思考.md").unlink()   # brand-new library without deep file
    mod = _load_mcp()
    q = mod.three_layer_assess_quality(str(lib))
    assert q["degraded_count"] == 0 and q["total_sections"] == 0
    p = mod.three_layer_track_predictions(str(lib))
    assert p["confirmed"] == 0 and p["falsified"] == 0 and p["touched"] == 0 and p["unverified"] == 0
