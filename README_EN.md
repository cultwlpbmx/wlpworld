# wlpworld

[![PyPI version](https://img.shields.io/pypi/v/wlpworld?color=8FC8F0)](https://pypi.org/project/wlpworld/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://pypi.org/project/wlpworld/)
[![MCP tools: 27](https://img.shields.io/badge/MCP-27%20tools-8FC8F0)](examples/mcp_server.py)

> A filesystem-native, version-controllable **long-memory paradigm for AI agents**.
>
> [中文](README.md) | [English](README_EN.md)
> Keeping agents on long horizons **lossless in tenets, undiluted in memory, capable of self-evolution**.

**Abstract:** A minimal, framework-agnostic memory architecture for long-horizon AI agents. Memory is split by *stability* into three layers — **Surface** (stable tenets/philosophy/needs), **Middle** (timestamped task logs), **Deep** (agent metacognition & reflection). A small **recall/writeback protocol** binds when each layer is read and written. The Deep layer plus the rolling index forms a persisted self-improvement loop — the agent reads its own past reflections, mines recurring failure modes, and rewrites its tenets. Storage is plain Markdown on disk: human-readable, git-diffable, zero infrastructure. This repo contains the protocol spec, storage schema, template kit, integration guide, and a sanitized case study.

---

## What Is This

A **universal long-memory paradigm for any AI agent**. It takes "memory" out of the model context window and externalizes it into a three-layer Markdown structure on disk, with a lightweight protocol governing when each layer is read and written.

![wlpworld terminal demo](docs/assets/demo.gif)

It is not a database, not RAG, not a vector store. It is the **minimal persistable form of a cognitive architecture**:

## Patch 0.9.1

- **MCP server supports `mcp` 2.x**: 2.x renamed `FastMCP` to `MCPServer`; `examples/mcp_server.py` now imports and runs on both 1.x and 2.x (covered by CI on both). `pip install "wlpworld[mcp]"` no longer crashes on fresh environments after 2026-12-25.

## What's New in 0.9.0

- **`pip install wlpworld` now ships 0.9.1** — the first PyPI release series with the full reliability layer.
- **Resume checkpoints** (`.progress/checkpoint.json`): an interrupted session (quota, disconnect, killed process) is recovered automatically on the next `recall()`. In Claude Code a `Stop` hook can heartbeat every turn.
- **Integrity ledger** (`.integrity/ledger.jsonl`): append-only SHA-256 hash chain over the memory files; `integrity_verify()` detects silent changes, deletions, and rewritten history.
- **27 MCP tools** (core + checkpoint + integrity + cognitive features + OSS/GitHub sync + revisit) so Claude Code, Codex and Cursor can share one memory library.
- **Cloud sync / console / all features are currently free** (no paid tiers; see [Commercial](#commercial)).

| Cognitive Science Concept | Paradigm Equivalent | Physical Form |
|---|---|---|
| Semantic memory (slow-changing facts/beliefs) | Surface | `Surface/00-overview.md` |
| Episodic memory (timestamped events) | Middle | `Middle/YYYY-MM-DD_*.md` (with tags associative index) |
| Metacognition (reflection on self) | Deep | `Deep/AI-deep-reflection.md` |
| Working memory initialization | Mandatory startup protocol | recall 6 steps |
| Memory consolidation (replay/rewrite during sleep) | Log to middle + daily update surface/deep + **extract recurring patterns** | writeback + consolidate |
| Memory compression/archiving (prevent bloat) | Middle archive mechanism | `Middle/archive/` (compress to summary rows when exceeding threshold) |
| Associative memory (scene-triggered recall) | Tag-based associative lookup | `--tag` parameter filters by tag |
| Cross-project memory transfer | Global deep layer | `~/.agent-memory/global-deep/` |
| Metacognitive boundary (knowing what you don't know) | Unknowns & open questions | `Surface/02-unknowns.md` |

## Why It's Needed

Single-session context is limited; long task horizons get compressed and forgotten. AI will **lose project tenets**, drift off course, repeat the same mistakes, and narrate "what was done" eloquently while failing to provide "a structurally better path."

This paradigm counters that with an externalized, stability-layered memory body. The core insight:

> **Memory should be layered by "how stable it is," not by "what category it belongs to."**
> The less likely something is to change, the earlier it should be read. The more volatile, the later it should be written and the more frequently refreshed.

## Three-Layer Structure

```
<project>/
├── Surface/                   # Stable. Read at startup to recover tenets.
│   ├── 00-overview.md         # Name/purpose/tenets/philosophy/needs/preferences/server guide/summary/outline
│   ├── 01-todo.md             # High-frequency updates, separate file
│   └── 02-unknowns.md          # Cognitive gaps + open questions (recommended, optional)
├── Middle/                    # Flow. One task record per milestone, with tags line (associative lookup).
│   ├── INDEX-task-log.md      # Timeline index, new entries prepended
│   ├── YYYY-MM-DD_<version-or-topic>_<short>.md
│   ├── _task-template.md       # Kept for copying
│   └── archive/               # Archive zone (archived per protocol when >20 entries; manual/agent-run, not automatic)
└── Deep/                      # Reflection. AI examination beyond normal human cognition.
    └── AI-deep-reflection.md   # Appended by date section, no file splitting, no old section deletion

~/.agent-memory/global-deep/   # User-level, cross-project experience laws (not inside any project library)
└── global-reflection.md        # Read first on new project recall, inherits all project experience
```

## Protocol (3 checkpoints the agent must follow)

1. **Startup / task start** → recall: read surface overview → todo → unknowns (if present) → middle recent 1–2 entries → deep tail → global deep tail (if configured).
2. **Milestone complete** → writeback: create a new task record in middle (with **agent signature** + tags line), prepend pointer to INDEX.
3. **Day end / major node** → consolidate: update surface todo and summary, **extract recurring patterns from middle as experience laws**, **append** a reflection to deep (with agent signature + status review / better path / risks / forecast). If laws are cross-project, also write to global deep.

See [`PROTOCOL.md`](PROTOCOL.md).

## Self-Evolution Mechanism

Deep + INDEX form a **persisted self-improvement loop**: each reflection is appended to `AI-deep-reflection.md`, mandatory reading on next startup. During consolidate, the system **extracts cross-task recurring patterns** (N>=2 only) and converts them into experience laws. Repeatedly appearing risks get identified as structural problems, driving updates to surface tenets/rules. Cross-project-universal laws are written to global deep, letting new projects inherit all prior projects' experience. This is the agent's "evolution" — not changing weights, but changing its own **beliefs and behavioral rules**.

See [`EVOLUTION.md`](EVOLUTION.md).

## Repository Contents

| File | Description |
|---|---|
| [`PROTOCOL.md`](PROTOCOL.md) | Protocol spec: recall / writeback / consolidate checkpoints (incl. extraction protocol) |
| [`SCHEMA.md`](SCHEMA.md) | Storage schema: layout / naming / fields / tags / archive / global deep / localization |
| [`PARADIGM.md`](PARADIGM.md) | Paradigm positioning: why this is a program paradigm (9-row cognitive system mapping) |
| [`EVOLUTION.md`](EVOLUTION.md) | Self-evolution mechanism (5-action loop + extraction rules + 4 anti-degradation rules) |
| [`INTEGRATION.md`](INTEGRATION.md) | Integration: hook contract + global deep + aggregate view + auth discovery |
| [`case-study.md`](case-study.md) | Sanitized case study |
| [`adapters/claude-code.md`](adapters/claude-code.md) | Claude Code adapter |
| [`three_layer_memory/`](three_layer_memory/) | **v0.9.0 Python library**: importable `Memory`/`recall`/`log`/`consolidate`/`init`/`snapshot`/`validate`, plus checkpoint (resume) and integrity ledger; zero dependencies, `log`/`consolidate` with `agent` signature param |
| [`examples/mcp_server.py`](examples/mcp_server.py) | **v0.9.0 MCP server**: 27 tools (core + checkpoint + integrity + cognitive features + sync + revisit), any MCP client connects with zero code, cross-agent shared memory, with agent signature |
| [`examples/memory_adapter.py`](examples/memory_adapter.py) | CLI (thin wrapper over library) |
| [`examples/aggregate.py`](examples/aggregate.py) | Cross-project deep-layer aggregation (read-only report) |
| [`scripts/secret-scan.sh`](scripts/secret-scan.sh) | Pre-push secret scan |
| [`.github/workflows/secret-scan.yml`](.github/workflows/secret-scan.yml) | Optional CI |
| [`_template/`](_template/) | Chinese template (canonical) |
| [`_template-en/`](_template-en/) | English template |

## Applicable Boundaries

This paradigm is good at:
- Long-horizon projects (weeks+), multi-session, multi-agent relay workflows
- Projects with clear tenets/philosophy that need anchoring against drift
- Projects that need traceable "why did we make this decision" audit trails

This paradigm is not good at:
- One-shot Q&A, short tasks (overhead exceeds benefit)
- Pure retrieval tasks (vector RAG is more direct)
- Sandboxed agents with no filesystem access (need adapter for remote storage)

**Honest boundary**: This paradigm only enforces *mechanics* (which file to read/write, which template to use), **not reflection quality**. How deep the deep-layer four sections go depends on the model's reflection ability — **the weaker the model, the slower the evolution**. Weak models will write the deep layer as diary entries, degrading the evolution loop into "journaling." The extraction protocol (N>=2 only, evidence chain enforced) is a countermeasure but not a cure — it prevents "arbitrary extraction," not "inability to extract." It does not conflict with RAG/vector retrieval — the latter solves "find relevant knowledge," this paradigm solves "maintain direction and self," and they can be stacked. Global deep, tags, archive, unknowns are all **optional enhancements**; the four core invariants remain unchanged.

## Quick Start

### Option A: Python library (one-line integration for any Python agent)

```bash
pip install wlpworld   # brand name (equivalent to legacy three-layer-agent-memory; same three_layer_memory module)
# or from source: git clone ... && cd three-layer-agent-memory && pip install -e .
```

```bash
# Bundled CLI (works right after pip install)
python -m three_layer_memory init /path/to/project-memory --locale en  # scaffold
python -m three_layer_memory log /path/to/project-memory --version V0.1 --summary "first task" --agent claude-code
python -m three_layer_memory recall /path/to/project-memory            # boot-time recall
```

```python
# Resume layer + integrity ledger are available from the library API
from three_layer_memory import Memory, integrity_attest, integrity_verify
m = Memory("/path/to/my-project-memory")
m.start_checkpoint(task="wire auth", agent="claude-code")
integrity_attest("/path/to/my-project-memory", agent="claude-code")
assert integrity_verify("/path/to/my-project-memory")["chain_ok"]
```

> The full `memory_adapter.py` CLI (checkpoint / integrity / graph / revisit subcommands) lives in [`examples/memory_adapter.py`](examples/memory_adapter.py); the zero-dependency package CLI ships the six core commands.

```python
from three_layer_memory import Memory, init, snapshot

# One-shot library creation (scaffold from template)
init("/path/to/my-project-memory", locale="en")

# Agent gets three-question answers + full context in one line
m = Memory("/path/to/my-project-memory")
r = m.recall()                      # on_session_start → {overview, todo, unknowns, recent_middle, last_deep, ...}
print(r.as_prompt_block())           # inject into model context

# Log milestone to middle (unique filename, zero collision for concurrent agents)
m.log(version="V0.1", summary="first task", tags=("#auth", "#deploy"), agent="claude-code")

# Day end: append deep reflection (append-only, atomic append)
m.consolidate(topic="kickoff", review="...", plan="...", risk="...", forecast="...", agent="claude-code")

# Validate + visual snapshot
print(m.validate())                 # schema validation
snapshot("/path/to/...", "out.html")  # single-page HTML, opens in browser
```

The three basic questions (what is this project / where are we / what's next) are already answered by `recall()`'s `overview` + `todo` + `last_deep` — no separate brief needed.

### Option B: MCP server (cross-agent + cross-model shared memory)

```bash
pip install -e ".[mcp]"            # install mcp optional dependency
python examples/mcp_server.py       # stdio MCP server
```

Any MCP client (Claude Desktop / Cursor / Codex / Windsurf / Cline) connects with one line in MCP config:

```json
{
  "mcpServers": {
    "three-layer-agent-memory": {
      "command": "python",
      "args": ["<path-to-repo>/examples/mcp_server.py"]
    }
  }
}
```

27 tools: core `three_layer_recall` / `_log` / `_consolidate` / `_snapshot` / `_init` / `_validate` / `_aggregate`; reliability `_checkpoint_start` / `_checkpoint_heartbeat` / `_checkpoint_step` / `_checkpoint_restore` / `_checkpoint_finish` / `_integrity_attest` / `_integrity_verify`; cognitive `_graph` / `_activate` / `_check_deviation` / `_consolidate_patterns` / `_assess_quality` / `_meta_cognition` / `_transfer` / `_track_predictions` / `_self_correct` / `_revisit`; sync `_sync` / `_oss_sync` / `_auto_sync` (full signatures in `examples/mcp_server.py`).
**Agents and models are transients, memory persists** — switching agents doesn't lose memory, which is structurally impossible for Mem0/Letta (per-agent runtime).

### Option C: CLI (5-minute readable paradigm facade)

```bash
python examples/memory_adapter.py init /path/to/my-project-memory --locale en
python examples/memory_adapter.py recall /path/to/my-project-memory --budget 2000
python examples/memory_adapter.py log /path/to/my-project-memory --version V0.1 --summary "first task" --tags "#auth #deploy" --agent claude-code
python examples/memory_adapter.py consolidate /path/to/my-project-memory --topic "..." --review "..." --plan "..." --risk "..." --forecast "..." --agent claude-code
python examples/memory_adapter.py validate /path/to/my-project-memory
python examples/memory_adapter.py snapshot /path/to/my-project-memory out.html
```

### Concurrent Write Coordination (resolved by structure)

Multiple agents writing to the same memory library don't need locks — resolved by design:
- Middle-layer task records are uniquely named (date+version+summary) → zero collision for concurrent writes
- Deep layer is append-only → atomic append is safe
- Surface todo by design only written by single consolidate writer (agent proposes in middle, consolidate merges)
- recall reads recent INDEX = implicit coordination (agent knows what others just did)

Optional `Memory.claim()` lock remains an escape-hatch stub (0.9.0 still has no enforced lock); real locking is deferred until real concurrent conflicts emerge.

### Configure Global Deep (cross-project memory)

```bash
mkdir -p ~/.agent-memory/global-deep
echo "# Global reflection" > ~/.agent-memory/global-deep/global-reflection.md
# recall will auto-read the tail section, consolidate can write cross-project laws
```

### Pre-Push Secret Scan

```bash
./scripts/secret-scan.sh   # confirm no real secrets in the library
```

## Aspiration vs Verified

The long-term goal of this project is to **surpass the limits of human memory**. To honestly separate "where we aim" from "where we are", the goal is decomposed into a six-level ladder (see [EVOLUTION.md](EVOLUTION.md)):

| Level | Name | Status (2026-08-15) |
|---|---|---|
| L0 | Outlive agents — takeover with zero human explanation | ✅ Verified ×3 |
| L1 | Auditable — any decision reconstructable | ◐ Partial |
| L2 | Errors guard the path — mistakes reclassified as boundaries, actively recalled, periodically revisited | ◐ Prototype |
| L3 | Knows its blind spots | ◐ Prototype |
| L4 | Calibrated self-prediction | ◐ Prototype |
| L5 | Closed-loop self-revision (permanent human veto) | ❌ Not started |

Core claim (L2): **there is no forgetting, only classification**. The human weakness is that boundaries fade — the scar heals and the pain is forgotten, so mistakes repeat. This paradigm's answer: never delete a mistake; reclassify it as a boundary, actively recall it when the path approaches, and revisit it periodically. Demotion is not forgetting — it is a transfer from *directing* behavior to *guarding* behavior.

### Verified case: cross-model cold-start takeover (L0, 2026-08-15)

A third model family (zcode / GLM-5.3, never before exposed to this project), given nothing but the memory-bank path and zero human explanation: read all three layers → located real defects (surface layer three weeks stale, contradictory todo items, archiving never executed) → repaired them under the paradigm's own rules (never touched verbatim-preserved zones, archived instead of deleting, append-only deep layer) → fixed real bugs in the public repo and sync code. The entire handoff context came **100% from the memory bank**. Third verification of "agents pass, memory stays" — and the first across model families.

## Commercial

All wlpworld features are currently free — there are no paid plans and no auto-renewal (paid subscriptions are not open while the relevant business licence is being processed). If paid plans launch in the future, pricing, scope and billing will be announced in advance.

| Capability | Current status |
|---|---|
| Local library + CLI + MCP server | ✅ Free |
| OSS cloud sync / auto-sync | ✅ Free |
| Web console | ✅ Free |
| Multi-user collaboration / cross-project transfer / meta-cognition + prediction | ✅ Free |
| Projects / storage | Unlimited projects / 10GB |

**Usage:**

```python
from three_layer_memory import Memory
from three_layer_memory.auto_sync import AutoSync

# Local use
m = Memory("/path/to/project-memory")
r = m.recall()

# Cloud sync (currently all free)
m = AutoSync(Memory("/path/to/project"),
    api_key="tlam_sk_xxxx",
    device_id="my-laptop")
r = m.recall()    # auto pull
m.log(...)        # auto push
```

**Console**: [wlpworld.com](https://wlpworld.com) (ICP filed, full-site HTTPS)

**Core philosophy**: Memory is cognition, cognition is memory. We sell not storage, but cognitive assets — making cognition persist across devices and agents.

## License

MIT — see [`LICENSE`](LICENSE). If you built your own agent memory library with this, feel free to open an issue and share the link.

## Origin

This paradigm was distilled from a real long-horizon project (family education AI agent, Flutter + FastAPI + MongoDB) — that project ran dozens of versions over months, relying on this structure to maintain direction anchoring without vector databases or additional services. Case study: [`case-study.md`](case-study.md) (sanitized).
