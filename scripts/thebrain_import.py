#!/usr/bin/env python3
"""
claude-to-thebrain
==================

Import a project "graph" (thoughts + notes + parent/child hierarchy + jump
links) into TheBrain via the desktop app's LOCAL HTTP API (TheBrain 15.0.534+,
Settings > User > Local API). Pure Python standard library - no dependencies.

The graph is a JSON file:

    {
      "thoughts": [
        {"key": "root",  "name": "My Project",  "note": "One-paragraph overview."},
        {"key": "area1", "name": "Theme A", "parent": "root",  "note": "..."},
        {"key": "d1",    "name": "Detail 1", "parent": "area1", "note": "..."}
      ],
      "jumps": [
        ["d1", "area1", "supports"],
        ["d1", "root"]
      ]
    }

Rules: every `key` is unique; `parent` references another key (omit it for the
root thought); each jump is [keyA, keyB] with an optional third element = label.

Usage:
    # list the brains so you can grab the target id
    python3 thebrain_import.py --base-url http://localhost:8003/api/ --api-key KEY --list-brains

    # validate + preview a spec (offline, no changes)
    python3 thebrain_import.py --spec graph.json --dry-run

    # import
    python3 thebrain_import.py --spec graph.json \\
        --base-url http://localhost:8003/api/ --api-key KEY --brain-id BRAIN_ID

Config can also come from env vars: THEBRAIN_BASE_URL, THEBRAIN_API_KEY,
THEBRAIN_BRAIN_ID. The desktop app must be running; re-importing into a
non-empty brain creates duplicates - use a fresh/empty brain.
"""

import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.error

KIND_NORMAL = 1
REL_CHILD = 1   # B is a child of A
REL_JUMP = 3


def _req(base, key, method, path, payload=None):
    url = base.rstrip("/") + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Authorization": "Bearer " + key, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8").strip()
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw.strip('"')


def load_spec(path):
    with open(path, encoding="utf-8") as f:
        spec = json.load(f)
    return spec.get("thoughts") or [], spec.get("jumps") or []


def validate(thoughts, jumps):
    errs = []
    seen = set()
    for t in thoughts:
        k = t.get("key")
        if not k:
            errs.append("a thought is missing 'key': %r" % (t.get("name"),))
        elif k in seen:
            errs.append("duplicate key: %s" % k)
        seen.add(k)
        if not t.get("name"):
            errs.append("thought %r is missing 'name'" % (k,))
    for t in thoughts:
        p = t.get("parent")
        if p and p not in seen:
            errs.append("thought %r has unknown parent %r" % (t.get("key"), p))
    for j in jumps:
        if not isinstance(j, (list, tuple)) or len(j) < 2:
            errs.append("jump must be [keyA, keyB[, label]]: %r" % (j,))
            continue
        if j[0] not in seen or j[1] not in seen:
            errs.append("jump references unknown key(s): %r" % (j,))
    roots = [t.get("key") for t in thoughts if not t.get("parent")]
    return errs, roots


def print_tree(thoughts):
    children = {}
    for t in thoughts:
        children.setdefault(t.get("parent"), []).append(t)
    def walk(parent, depth):
        for t in children.get(parent, []):
            print("  " * depth + "- " + (t.get("name") or "?"))
            walk(t.get("key"), depth + 1)
    walk(None, 0)


def main():
    ap = argparse.ArgumentParser(
        description="Import a project graph into TheBrain via the local HTTP API.")
    ap.add_argument("--spec", help="path to the graph JSON file")
    ap.add_argument("--base-url", default=os.getenv("THEBRAIN_BASE_URL", ""),
                    help="local API endpoint, e.g. http://localhost:8003/api/")
    ap.add_argument("--api-key", default=os.getenv("THEBRAIN_API_KEY", ""))
    ap.add_argument("--brain-id", default=os.getenv("THEBRAIN_BRAIN_ID", ""))
    ap.add_argument("--list-brains", action="store_true",
                    help="print available brains and exit")
    ap.add_argument("--dry-run", action="store_true",
                    help="validate the spec and preview the tree, offline, no changes")
    a = ap.parse_args()

    # ---- offline validation / preview ----
    if a.dry_run:
        if not a.spec:
            ap.error("--dry-run requires --spec")
        thoughts, jumps = load_spec(a.spec)
        errs, roots = validate(thoughts, jumps)
        print("Spec: %d thoughts, %d jumps, %d root(s)." % (len(thoughts), len(jumps), len(roots)))
        if roots:
            print("Root(s): " + ", ".join(roots))
        print("\nStructure:")
        print_tree(thoughts)
        if errs:
            print("\nVALIDATION ERRORS:")
            for e in errs:
                print("  ! " + e)
            sys.exit(1)
        print("\nValid. (dry run - nothing was changed)")
        return

    if not a.base_url or not a.api_key:
        ap.error("provide --base-url and --api-key (or THEBRAIN_BASE_URL / THEBRAIN_API_KEY)")

    try:
        brains = _req(a.base_url, a.api_key, "GET", "/brains")
    except urllib.error.URLError as e:
        print("!! cannot reach the local API: %s\n   Is the TheBrain desktop app open, "
              "and is the endpoint correct?" % e)
        sys.exit(1)

    if a.list_brains or not a.brain_id:
        print("Brains:")
        for b in (brains or []):
            if isinstance(b, dict):
                print("  - %s  id=%s" % (b.get("name", "?"), b.get("id") or b.get("Id")))
        if not a.brain_id:
            print("\nPass --brain-id <id> (with --spec) to import.")
        return

    if not a.spec:
        ap.error("--spec is required to import")
    thoughts, jumps = load_spec(a.spec)
    errs, roots = validate(thoughts, jumps)
    if errs:
        print("VALIDATION ERRORS:")
        for e in errs:
            print("  ! " + e)
        sys.exit(1)

    base, key, bid = a.base_url, a.api_key, a.brain_id
    print("Importing %d thoughts + %d jump links into brain %s\n" % (len(thoughts), len(jumps), bid))

    # 1. create every thought as an orphan (links come after)
    ids = {}
    print("Creating thoughts...")
    for t in thoughts:
        body = {"name": t["name"], "kind": KIND_NORMAL, "acType": 0,
                "sourceThoughtId": None, "relation": None}  # NB: no typeId (403 on local build)
        try:
            res = _req(base, key, "POST", "/thoughts/%s" % bid, body)
            tid = res.get("id") if isinstance(res, dict) else res
            ids[t["key"]] = tid
            if t.get("note"):
                try:
                    _req(base, key, "POST", "/notes/%s/%s/update" % (bid, tid), {"markdown": t["note"]})
                except Exception as e:
                    print("   ~ note failed for '%s': %s" % (t["name"], e))
            print("   + %s" % t["name"])
        except urllib.error.HTTPError as e:
            print("   ! FAILED '%s': HTTP %s %s"
                  % (t["name"], e.code, e.read().decode("utf-8", "ignore")[:160]))
        time.sleep(0.02)

    # 2. parent -> child hierarchy via explicit links (A=parent, B=child)
    print("\nLinking hierarchy...")
    h = 0
    for t in thoughts:
        p = t.get("parent")
        if not p:
            continue
        a_id, b_id = ids.get(p), ids.get(t["key"])
        if a_id and b_id:
            try:
                _req(base, key, "POST", "/links/%s" % bid,
                     {"thoughtIdA": a_id, "thoughtIdB": b_id, "relation": REL_CHILD})
                h += 1
            except Exception as e:
                print("   ~ child link failed (%s): %s" % (t["key"], e))
        time.sleep(0.02)

    # 3. jump links
    print("Adding jump links...")
    j = 0
    for jump in jumps:
        ka, kb = jump[0], jump[1]
        label = jump[2] if len(jump) > 2 else None
        if ka in ids and kb in ids:
            body = {"thoughtIdA": ids[ka], "thoughtIdB": ids[kb], "relation": REL_JUMP}
            if label:
                body["name"] = label
            try:
                _req(base, key, "POST", "/links/%s" % bid, body)
                j += 1
            except Exception as e:
                print("   ~ jump failed (%s->%s): %s" % (ka, kb, e))
        time.sleep(0.02)

    print("\nDone. Thoughts %d/%d | hierarchy links %d | jump links %d/%d."
          % (len(ids), len(thoughts), h, j, len(jumps)))
    root_name = next((t["name"] for t in thoughts if not t.get("parent")), None)
    if root_name:
        print("In TheBrain, activate '%s' (right-click > Make Home Thought to pin it)." % root_name)


if __name__ == "__main__":
    main()
