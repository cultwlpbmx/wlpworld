"""
Integrity ledger — append-only hash chain over the memory files.

Why (2026-10-05): plain Markdown memory is easy to silently corrupt or alter —
by an external program (this project lost 4 files to a GBK/UTF-8 mismatch
2026-08-28~09-03), by a careless edit, or by an agent that overwrote a file it
should have appended to. Daily snapshots catch "the whole library at time T",
but not "which single file quietly changed between T and now". This ledger adds
a per-file, append-only, tamper-evident record — independent of git.

Design:
  <project-library>/.integrity/ledger.jsonl   # one JSON object per line, append-only

Each line (an "attest"):
  {
    "ts":    ISO-8601 UTC,
    "agent": who attested,
    "note":  free text,
    "files": { "<relpath>": "<sha256>", ... },   # full manifest at attest time
    "prev":  "<chain hash of the previous line>" (or "" for the first),
    "chain": "<sha256(prev + canonical(files))>"
  }

Properties:
- **Append-only**: past lines are never rewritten → the chain is evidence.
- **Chained**: each `chain` folds in the previous `chain` → editing/deleting any
  past line breaks the chain from that point on (`verify` reports `chain_ok=False`).
- **Manifest**: `verify` compares the LIVE files against the LAST attest's manifest →
  reports exactly which files changed / were added / were **deleted** since then.
  A deleted `.md` is the signature of the "误删" (accidental deletion) this guards.

Honest limits (not oversold):
- A local ledger can be rewritten wholesale by someone with full filesystem access.
  This catches **accidental corruption / careless edits / external tools** — the
  real threat here — and pairs with git + snapshots + an off-site copy. It is not
  a defense against a determined root-level attacker.
- It records what the library looked like at attest points; between attests,
  changes are invisible until the next `verify`.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

# 不纳入账本（临时/生成/备份/版本控制目录）
_SKIP_DIRS = {".progress", ".integrity", "_snapshots", ".git", "__pycache__",
              "_corrupt_backup"}
_LEDGER = ".integrity/ledger.jsonl"


def _ledger_path(project_dir: str | Path) -> Path:
    return Path(project_dir) / _LEDGER


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _canonical(files: dict) -> str:
    """稳定序列化（键排序）——保证同一批文件哈希得到同一链值。"""
    return json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def manifest(project_dir: str | Path) -> dict:
    """全库 .md 文件的 {相对路径: sha256}（按相对路径排序）。排除临时/生成目录。"""
    root = Path(project_dir)
    files: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
        for name in filenames:
            if not name.endswith(".md"):
                continue
            p = Path(dirpath) / name
            try:
                files[str(p.relative_to(root)).replace(os.sep, "/")] = _sha256_file(p)
            except OSError:
                continue
    return dict(sorted(files.items()))


def _read_ledger(project_dir: str | Path) -> tuple[list[dict], str | None]:
    """Read the ledger. Returns (entries, error).

    An unreadable/corrupted line is NOT silently skipped (2026-12-24): returning
    only the valid prefix let `verify()` report `ok=True` after an attacker or a
    bug corrupted the tail. Stop at the first bad line and surface the error.
    """
    p = _ledger_path(project_dir)
    if not p.exists():
        return [], None
    out: list[dict] = []
    for lineno, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception as e:
            return out, f"line {lineno}: invalid JSON ({type(e).__name__})"
        if not isinstance(obj, dict):
            return out, f"line {lineno}: not a JSON object"
        out.append(obj)
    return out, None


def attest(project_dir: str | Path, *, agent: str = "unknown", note: str = "") -> dict:
    """把当前全库清单 + 链哈希作为新的一行追加到账本。返回该行。

    账本已损坏时拒绝追加（否则会把截断后的错误前缀当成真链继续写）。
    """
    m = manifest(project_dir)
    entries, ledger_error = _read_ledger(project_dir)
    if ledger_error:
        raise ValueError(f"integrity ledger corrupted: {ledger_error}; refusing to append")
    prev = entries[-1]["chain"] if entries else ""
    chain = _sha256_bytes((prev + _canonical(m)).encode("utf-8"))
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "agent": agent,
        "note": note,
        "files": m,
        "prev": prev,
        "chain": chain,
    }
    p = _ledger_path(project_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:      # 追加，永不改写历史
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def verify(project_dir: str | Path) -> dict:
    """校验账本 + 比对实时文件与最后一版清单。

    返回 {ok, chain_ok, entries, last_attest,
          changed:[...], added:[...], deleted:[...]}。
    ok = 链完好 且 无文件被删（"误删"信号）；changed/added 是正常的编辑。
    """
    entries, ledger_error = _read_ledger(project_dir)
    if ledger_error:
        return {"ok": False, "chain_ok": False, "entries": len(entries),
                "last_attest": entries[-1].get("ts") if entries else None,
                "changed": [], "added": [], "deleted": [],
                "ledger_error": ledger_error}
    if not entries:
        return {"ok": True, "chain_ok": True, "entries": 0, "last_attest": None,
                "changed": [], "added": [], "deleted": [], "note": "no ledger yet"}

    # ① 链完整性：逐行重算，且 prev 必须等于上一行的 chain
    chain_ok = True
    prev = ""
    for e in entries:
        want = _sha256_bytes((prev + _canonical(e.get("files", {}))).encode("utf-8"))
        if e.get("prev") != prev or e.get("chain") != want:
            chain_ok = False
            break
        prev = e["chain"]

    # ② 实时文件 vs 最后一版清单
    last = entries[-1]
    old = last.get("files", {})
    live = manifest(project_dir)
    changed = sorted(k for k in old if k in live and live[k] != old[k])
    deleted = sorted(k for k in old if k not in live)
    added = sorted(k for k in live if k not in old)

    return {
        "ok": chain_ok and not deleted,
        "chain_ok": chain_ok,
        "entries": len(entries),
        "last_attest": last.get("ts"),
        "changed": changed,
        "added": added,
        "deleted": deleted,
    }


def verify_report(project_dir: str | Path) -> str:
    r = verify(project_dir)
    lines = [f"[integrity] entries={r['entries']} last_attest={r.get('last_attest')}"]
    if r.get("ledger_error"):
        lines.append(f"  ledger_error={r['ledger_error']}  ← 账本损坏，校验不可信")
    lines.append(f"  chain_ok={r['chain_ok']}" + ("" if r["chain_ok"] else "  ← 账本被改写（链断）"))
    if r.get("note"):
        lines.append(f"  {r['note']}")
    if r["deleted"]:
        lines.append(f"  DELETED ({len(r['deleted'])}) ← 误删信号：")
        lines += [f"    - {x}" for x in r["deleted"]]
    if r["changed"]:
        lines.append(f"  changed since last attest ({len(r['changed'])}): "
                     + ", ".join(r["changed"][:10]) + (" …" if len(r["changed"]) > 10 else ""))
    if r["added"]:
        lines.append(f"  added ({len(r['added'])}): " + ", ".join(r["added"][:10])
                     + (" …" if len(r["added"]) > 10 else ""))
    lines.append("  → " + ("OK" if r["ok"] else "ATTENTION: 有删除或链断，核对 git/快照"))
    return "\n".join(lines)
