#!/usr/bin/env python
"""Context loop: refresh plan/state.json and emit per-unit briefs.

Usage:
  python loop.py refresh    # sync state from cache, write briefs/unit-N.md
  python loop.py status     # progress table
  python loop.py mark <id>  # mark unit notes as done
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE / "lib"))
import mom  # noqa: E402

STATE_F = BASE / "state.json"
BRIEF_DIR = BASE / "briefs"
NOTES_DIR = BASE / "notes"

VOCAB = [
    "value area", "TPO", "POC", "tails", "balance", "excess", "breakout",
    "timeframe", "auction", "island", "profile", "conviction", "trend",
    "range", "support", "resistance", "sentiment", "step", "gap", "bracket",
]

PRINT_TO_PDF = 19  # print page 1 is PDF index 20


def toc_headings() -> list[dict]:
    """Parse the table-of-contents pages (PDF 6-13) into (title, pdf_page)."""
    heads = []
    for p in range(6, 14):
        for line in mom.page(p).splitlines():
            line = line.strip()
            m = re.match(r"^(.{3,60}?)\s+(\d{1,3})$", line)
            if m and not m.group(1).startswith(("Figure", "CHAPTER")):
                heads.append({
                    "title": m.group(1).strip(),
                    "pdf_page": int(m.group(2)) + PRINT_TO_PDF,
                })
    return heads


def refresh() -> dict:
    units = mom.units()
    heads = toc_headings()
    BRIEF_DIR.mkdir(exist_ok=True)

    for u in units:
        unit_heads = [
            h for h in heads
            if u["start"] <= h["pdf_page"] <= u["end"]
        ]
        txt = mom.chapter_text(u["id"])
        low = txt.lower()
        terms = sorted(
            ((t, low.count(t)) for t in VOCAB),
            key=lambda x: -x[1],
        )
        brief = [
            f"# {u['title']}",
            f"PDF pages {u['start']}-{u['end']} "
            f"({u['end'] - u['start'] + 1} pages, {len(txt):,} chars)",
            "",
            "## Headings",
            "\n".join(f"- p{h['pdf_page']}: {h['title']}" for h in unit_heads) or "- (none detected)",
            "",
            "## Key terms",
            "\n".join(f"- {t}: {c}" for t, c in terms if c),
            "",
            "## Preview",
            txt[:600],
        ]
        (BRIEF_DIR / f"unit-{u['id']}.md").write_text("\n".join(brief))

    state = json.loads(STATE_F.read_text()) if STATE_F.exists() else {
        "project": "mind-over-markets",
        "source": {"pdf": str(mom.PDF), "hash": mom.source_hash(), "pages": mom.stats()["n_pages"]},
        "units": [],
    }
    existing = {u["id"]: u for u in state["units"]}
    for u in units:
        prev = existing.get(u["id"], {})
        state["units"].append({
            **u,
            "status": prev.get("status", "pending"),
            "brief": f"briefs/unit-{u['id']}.md",
            "note": prev.get("note") or (f"notes/unit-{u['id']}.md" if (NOTES_DIR / f"unit-{u['id']}.md").exists() else None),
        })
    state["units"] = sorted(state["units"], key=lambda x: x["id"])
    state["updated"] = datetime.now(timezone.utc).isoformat()
    STATE_F.write_text(json.dumps(state, indent=2))
    return state


def status() -> None:
    state = json.loads(STATE_F.read_text())
    for u in state["units"]:
        note = "notes/unit-%d.md" % u["id"]
        done = "done" if Path(note).exists() else u["status"]
        print(f"unit {u['id']} | {u['title']:<45} | {done}")


def mark(unit_id: int) -> None:
    state = json.loads(STATE_F.read_text())
    for u in state["units"]:
        if u["id"] == unit_id:
            u["status"] = "done"
            u["note"] = f"notes/unit-{unit_id}.md"
    state["updated"] = datetime.now(timezone.utc).isoformat()
    STATE_F.write_text(json.dumps(state, indent=2))
    print(f"unit {unit_id} marked done")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "refresh"
    if cmd == "refresh":
        s = refresh()
        print(f"state refreshed: {len(s['units'])} units, briefs written")
    elif cmd == "status":
        status()
    elif cmd == "mark":
        mark(int(sys.argv[2]))
    else:
        raise SystemExit(f"unknown command: {cmd}")
