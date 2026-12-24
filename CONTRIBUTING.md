# Contributing to wlpworld

Thanks for trying wlpworld! Issues, integration reports, docs fixes and PRs are welcome.

## Ground rules

The paradigm has four invariants; changes must not break them:

1. Three layers split by stability: Surface / Middle / Deep
2. Three checkpoints: recall / writeback / consolidate
3. Retrieval priority: memory library → code/git → ask the user
4. Deep layer is append-only; tenets/philosophy are arbitrated, never silently rewritten

## Development

```bash
git clone https://github.com/cultwlpbmx/wlpworld.git
cd wlpworld
python -m venv .venv && . .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[mcp]" pytest
pytest -q
./scripts/secret-scan.sh
```

- Keep the core `three_layer_memory/` zero-dependency; MCP is an optional extra.
- Add a regression test for bug fixes (see `tests/`).
- Run `pytest -q` and `./scripts/secret-scan.sh` before opening a PR.
- Never commit real credentials, personal memory libraries, or server details.
