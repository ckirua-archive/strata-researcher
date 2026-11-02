"""Low-latency Mind Over Markets text library.

The 17.5 MB PDF is parsed ONCE into cache/pages.json; every query
(chapters, pages, text, search) is served from JSON + in-memory cache.
The notebook never touches the PDF at runtime.

CLI:
  python lib/mom.py extract [--force]
  python lib/mom.py chapters
  python lib/mom.py chapter <id>
  python lib/mom.py search <query>
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PDF = BASE.parent / "quant" / "3. Market Profile" / (
    "064_Mind Over Markets_ Power Trading with Market Generated Information, "
    "Updated Edition.pdf"
)
CACHE = BASE / "cache"
PAGES_F = CACHE / "pages.json"
CHAPTERS_F = CACHE / "chapters.json"
CHAPTER_DIR = CACHE / "chapters"

# Unit definitions: (id, title). Boundaries are detected from the text.
UNITS = [
    (0, "Front matter (Preface, Acknowledgments)"),
    (1, "Chapter 1 — Introduction"),
    (2, "Chapter 2 — Novice"),
    (3, "Chapter 3 — Advanced Beginner"),
    (4, "Chapter 4 — Competent, Section I (Day Timeframe)"),
    (5, "Chapter 4 — Competent, Section II (Long-Term)"),
    (6, "Chapter 5 — Proficient"),
    (7, "Chapter 6 — The Expert Trader"),
    (8, "Chapter 7 — Experience"),
    (9, "Appendices 1–2"),
]

def source_hash() -> str:
    return hashlib.sha1(PDF.read_bytes()).hexdigest()


def extract(force: bool = False) -> dict:
    """Parse the PDF once into cache/pages.json. Idempotent."""
    if PAGES_F.exists() and not force:
        data = json.loads(PAGES_F.read_text())
        if not CHAPTERS_F.exists():
            _detect_units(data["pages"])
        return data
    if not PDF.exists():
        raise FileNotFoundError(f"PDF not found: {PDF}")
    from pypdf import PdfReader

    reader = PdfReader(str(PDF))
    pages = [
        {"page": i, "text": (p.extract_text() or "").strip()}
        for i, p in enumerate(reader.pages)
    ]
    CACHE.mkdir(parents=True, exist_ok=True)
    meta = {"source": str(PDF), "hash": source_hash(), "n_pages": len(pages)}
    PAGES_F.write_text(json.dumps({"meta": meta, "pages": pages}))
    _detect_units(pages)
    return {"meta": meta, "pages": pages}


def _tag_of(text: str) -> str:
    """Publisher page tag on the first line, e.g. '3GC04' -> chapter 4."""
    m = re.match(r"3G([A-Z]+)(\d*)", text.strip())
    return m.group(1) + m.group(2) if m else ""


def _detect_units(pages: list[dict]) -> list[dict]:
    """Find unit boundaries from publisher page tags (3GC01..3GC07, 3GBAPP01/02).
    Untagged pages (full-page figures) inherit the previous unit."""
    starts: dict[str, int] = {}
    for p in pages:
        tag = _tag_of(p["text"])
        if tag and tag not in starts:
            starts[tag] = p["page"]
    need = [f"C0{c}" for c in range(1, 8)]
    missing = [t for t in need if t not in starts]
    if missing:
        raise RuntimeError(f"could not detect unit tags: missing {missing}")

    ch_start = {c: starts[f"C0{c}"] for c in range(1, 8)}
    appendix = min(starts.get("BAPP01", 10**9), starts.get("BAPP02", 10**9))
    if appendix == 10**9:
        raise RuntimeError("no APPENDIX tags found")

    sec2 = next(
        (p["page"] for p in pages
         if ch_start[4] < p["page"] < ch_start[5]
         and re.search(r"Section\s+II\b", p["text"])),
        None,
    )
    if sec2 is None:
        raise RuntimeError("could not find Section II (Long-Term Trading) split")

    units = [
        {"id": 0, "title": UNITS[0][1], "start": starts.get("PREF", 1), "end": ch_start[1] - 1},
        {"id": 1, "title": UNITS[1][1], "start": ch_start[1], "end": ch_start[2] - 1},
        {"id": 2, "title": UNITS[2][1], "start": ch_start[2], "end": ch_start[3] - 1},
        {"id": 3, "title": UNITS[3][1], "start": ch_start[3], "end": ch_start[4] - 1},
        {"id": 4, "title": UNITS[4][1], "start": ch_start[4], "end": sec2 - 1},
        {"id": 5, "title": UNITS[5][1], "start": sec2, "end": ch_start[5] - 1},
        {"id": 6, "title": UNITS[6][1], "start": ch_start[5], "end": ch_start[6] - 1},
        {"id": 7, "title": UNITS[7][1], "start": ch_start[6], "end": ch_start[7] - 1},
        {"id": 8, "title": UNITS[8][1], "start": ch_start[7], "end": appendix - 1},
        {"id": 9, "title": UNITS[9][1], "start": appendix,
         "end": starts.get("BINDEX", len(pages)) - 1},
    ]

    CHAPTERS_F.write_text(json.dumps({"units": units}, indent=2))
    CHAPTER_DIR.mkdir(exist_ok=True)
    for u in units:
        txt = "\n\n".join(pages[p]["text"] for p in range(u["start"], u["end"] + 1))
        (CHAPTER_DIR / f"unit-{u['id']}.txt").write_text(txt)
    return units


@lru_cache(maxsize=1)
def _load() -> dict:
    if not PAGES_F.exists():
        return extract()
    return json.loads(PAGES_F.read_text())


def units() -> list[dict]:
    if not CHAPTERS_F.exists():
        extract()
    return json.loads(CHAPTERS_F.read_text())["units"]


def chapter_text(unit_id: int) -> str:
    f = CHAPTER_DIR / f"unit-{unit_id}.txt"
    if not f.exists():
        extract()
    return f.read_text()


def page(pdf_page: int) -> str:
    return _load()["pages"][pdf_page]["text"]


def search(query: str, max_hits: int = 40) -> list[dict]:
    q = query.lower()
    hits = []
    for p in _load()["pages"]:
        t = p["text"]
        low = t.lower()
        i = low.find(q)
        while i != -1 and len(hits) < max_hits:
            hits.append({
                "page": p["page"],
                "snippet": t[max(0, i - 60):i + 120],
            })
            i = low.find(q, i + 1)
    return hits


def stats() -> dict:
    data = _load()
    total_chars = sum(len(p["text"]) for p in data["pages"])
    return {
        "source": data["meta"]["source"],
        "source_hash": data["meta"]["hash"],
        "n_pages": data["meta"]["n_pages"],
        "total_chars": total_chars,
        "units": len(units()),
    }


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    if cmd == "extract":
        extract(force="--force" in sys.argv)
        print(json.dumps(stats(), indent=2))
    elif cmd == "chapters":
        print(json.dumps(units(), indent=2))
    elif cmd == "chapter":
        print(chapter_text(int(sys.argv[2])))
    elif cmd == "search":
        print(json.dumps(search(" ".join(sys.argv[2:])), indent=2))
    else:
        print(json.dumps(stats(), indent=2))
