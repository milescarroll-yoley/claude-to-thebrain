# claude-to-thebrain

Export a project from **Claude** (or anywhere) into **[TheBrain](https://thebrain.com)** as a navigable graph — thoughts with notes, a parent/child hierarchy, and cross-cutting "jump" links — via TheBrain's **local HTTP API**.

It ships in two forms:

- **A Claude skill** (`SKILL.md`) — so a Claude / Cowork user can just say *"put this project into my Brain"* and Claude assembles the graph from the conversation, files, or memory and imports it.
- **A standalone CLI** (`scripts/thebrain_import.py`) — feed it a JSON graph and it builds it. Pure Python standard library, no dependencies.

Everything runs locally against the desktop app; nothing leaves your machine.

## Why this exists

TheBrain 15 exposes a fast local HTTP API, but a few non-obvious things will waste your afternoon. This tool bakes in the lessons:

- **Don't send `typeId` when creating a thought** — the local build returns `403`. Create with only `{name, kind, acType, sourceThoughtId, relation}`.
- **Build the parent/child hierarchy with explicit `POST /links` calls** (`relation: 1`), *not* via the create call's `sourceThoughtId`. Create-time linking silently produces no usable tree.
- **API-set colours don't render** — use clear names and structure instead of colour-coding.
- A fresh brain has a **default home thought** separate from your import root, so a new import can look "empty" until you navigate to the root. Right-click the root → *Make Home Thought* to fix that.
- The desktop app must be **running** for the API to answer. A wrong port shows up as a connection *timeout*, not a refusal.

## Requirements

- TheBrain desktop **15.0.534+**, running, with a brain open.
- The endpoint + API key from **Settings → User → Local API** (use the copy buttons).
- Python 3 (standard library only).

## Quick start (CLI)

```bash
# 1. find the target brain's id
python3 scripts/thebrain_import.py --base-url http://localhost:8003/api/ --api-key KEY --list-brains

# 2. validate your graph offline
python3 scripts/thebrain_import.py --spec examples/graph.example.json --dry-run

# 3. import
python3 scripts/thebrain_import.py --spec examples/graph.example.json \
    --base-url http://localhost:8003/api/ --api-key KEY --brain-id BRAIN_ID
```

Config can also come from env vars: `THEBRAIN_BASE_URL`, `THEBRAIN_API_KEY`, `THEBRAIN_BRAIN_ID`.

> Re-importing into a non-empty brain **duplicates** everything. Use a fresh/empty brain.

## Graph format

```json
{
  "thoughts": [
    {"key": "root",  "name": "My Project", "note": "One-paragraph overview."},
    {"key": "area1", "name": "Theme A", "parent": "root",  "note": "..."},
    {"key": "d1",    "name": "Detail 1", "parent": "area1", "note": "..."}
  ],
  "jumps": [
    ["d1", "area1", "supports"]
  ]
}
```

- Every `key` is unique.
- `parent` references another key; omit it for the single root thought.
- Each `jump` is `[keyA, keyB]` with an optional third element used as the link label. Jumps are the cross-branch connections that make the map valuable.

See [`examples/graph.example.json`](examples/graph.example.json) for a worked example.

## Use it with Claude

Install `SKILL.md` (and `scripts/`) as a skill in Claude Code / Cowork, then tell Claude *"load this project into my Brain."* Claude will build the graph from your material, ask for your local-API endpoint and key, and run the importer. See [`SKILL.md`](SKILL.md).

## API reference (what the engine calls)

| Purpose | Method | Path |
| --- | --- | --- |
| List brains | GET | `/brains` |
| Create thought | POST | `/thoughts/{brainId}` |
| Set note | POST | `/notes/{brainId}/{thoughtId}/update` |
| Create link | POST | `/links/{brainId}` |

Auth: `Authorization: Bearer <key>` on every request. Link `relation`: 1=Child, 2=Parent, 3=Jump, 4=Sibling.

## License

MIT — see [LICENSE](LICENSE).
