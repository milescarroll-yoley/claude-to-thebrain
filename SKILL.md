---
name: project-to-thebrain
description: Export a project, plan, legal case, research, or knowledge map from Claude into TheBrain (the visualization app) via its local HTTP API. Use when the user wants to "put this into TheBrain", "load my project into the Brain", "visualise this in TheBrain", "send to TheBrain", or build a thought graph / mind map of a project in TheBrain. Creates thoughts, notes, a parent-child hierarchy, and cross-cutting jump links.
---

# Export a project from Claude to TheBrain

Load a structured project — people, themes, evidence, tasks, a timeline, whatever it consists of — into [TheBrain](https://thebrain.com) as a navigable graph: thoughts with markdown notes, a parent/child hierarchy, and cross-cutting "jump" links.

It uses TheBrain's **local HTTP API** (TheBrain 15.0.534+), which runs inside the desktop app on the user's own machine, so nothing leaves their computer.

## When to use
The user wants their project/plan/case/research visualised in TheBrain — e.g. "put this project into my Brain", "send this to TheBrain", "visualise this in TheBrain", "make a mind map of this in the Brain".

## How it works
1. **You (Claude) assemble the graph** from wherever the project lives — this conversation, attached files, or memory.
2. You **write it to a JSON spec**.
3. The bundled engine (`scripts/thebrain_import.py`) **pushes it into TheBrain** via the local API.

## Step 1 — Get the connection details from the user
Ask the user to open TheBrain → **Settings → User → Local API** and copy:
- **API Endpoint** — e.g. `http://localhost:8003/api/`. The port varies per machine; tell them to use the copy button rather than typing it (a wrong port shows up as a connection *timeout*, not a refusal).
- **API Key**.

Ask them to **open or create an EMPTY brain** for the import. Re-importing into a brain that already has the data creates duplicates.

## Step 2 — Build the graph spec
Design a readable structure:
- One **root** thought (the project name).
- A handful of **category** thoughts as children of the root (the main themes/areas).
- **Detail** thoughts as children of the relevant category.
- A **note** on each thought: a 1–3 sentence markdown summary. This is where the substance lives (TheBrain shows it in a side panel, not on the card).
- **Jump links**: connections between thoughts in *different* branches. These are what make the map valuable — e.g. linking a piece of evidence to the argument it supports.

Write a JSON file `graph.json`:
```json
{
  "thoughts": [
    {"key": "root",  "name": "Project name", "note": "One-paragraph overview."},
    {"key": "area1", "name": "Theme A", "parent": "root",  "note": "What this area covers."},
    {"key": "d1",    "name": "Detail 1", "parent": "area1", "note": "The detail, in 1-3 sentences."}
  ],
  "jumps": [
    ["d1", "area1", "supports"]
  ]
}
```
Rules: every `key` unique; `parent` references another key (omit for the root); each jump is `[keyA, keyB]` with an optional third element used as the link label.

## Step 3 — Find the brain id, preview, import
The engine needs only Python 3 (no packages). Find the target brain:
```
python3 scripts/thebrain_import.py --base-url "<endpoint>" --api-key "<key>" --list-brains
```
Validate the spec offline, then import:
```
python3 scripts/thebrain_import.py --spec graph.json --dry-run
python3 scripts/thebrain_import.py --spec graph.json \
    --base-url "<endpoint>" --api-key "<key>" --brain-id "<brain id>"
```
(Or set `THEBRAIN_BASE_URL`, `THEBRAIN_API_KEY`, `THEBRAIN_BRAIN_ID` instead of flags.)

## Step 4 — Finish
Tell the user to activate the root thought (search its name in the Search/Create box). Optionally have them right-click it → **Make Home Thought** so the brain opens straight onto the map.

## Gotchas (these cost real time to discover)
- **Never send `typeId` when creating a thought** — the local build returns `403`. The engine omits it.
- **Build the hierarchy with explicit link calls** (`POST /links`, `relation: 1`), *not* via the create call's `sourceThoughtId` — relying on create-time linking produces no usable tree. The engine does it the right way.
- **API-set colours don't render** in TheBrain — don't try to colour-code; rely on clear names and structure.
- A fresh brain has a **default home thought** separate from your root, so a new import can look "empty" until you navigate to the root.
- The desktop app must be **running** for the local API to answer.

## Engine reference
`scripts/thebrain_import.py`, standard library only. Endpoints: `GET /brains`, `POST /thoughts/{brainId}`, `POST /notes/{brainId}/{thoughtId}/update`, `POST /links/{brainId}`. Auth: `Authorization: Bearer <key>` on every request. Relations: 1=Child, 2=Parent, 3=Jump, 4=Sibling.
