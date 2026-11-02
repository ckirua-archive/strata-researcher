# Plan: Mind Over Markets — slow, careful chapter-by-chapter Marimo reader

## Goal
Turn the *Mind Over Markets* PDF (folder `quant/3. Market Profile/`) into:
1. a **low-latency text library** (`lib/mom.py`) — one-time PDF extraction cached as JSON, instant chapter/page/search access;
2. **per-chapter study notes** (`notes/chapter-N.md`) produced by spawned subagents, one chapter at a time;
3. a **Marimo notebook** (`notebook/mind-over-markets.marimo.py`) that renders all chapters, notes, and full-text search through the library;
4. a **context loop** (`loop.py`) that refreshes plan + state, emits the next work brief, and tracks progress.

## Layout
```
mind-over-markets/
  plan.md                       # this file
  state.json                    # authoritative progress state
  lib/mom.py                    # extraction + query API (lazy, cached)
  cache/pages.json              # generated: one entry per book page (gitignored)
  cache/chapters.json           # generated: chapter boundaries + metadata
  notes/chapter-0..7.md         # subagent-produced notes
  briefs/chapter-N.json         # loop-generated task briefs
  notebook/mind-over-markets.marimo.py
  .venv/                        # gitignored
```

## Low-latency design
- PDF is parsed **once** by `pypdf` into `cache/pages.json` (`{"page": i, "text": ...}`), keyed by PDF page.
- Chapter boundaries auto-detected from `CHAPTER n` headers (validated against known TOC pages); stored in `cache/chapters.json`.
- In-memory `functools.lru_cache` on the loaded pages; search is a linear scan (~350 pages, sub-50 ms) with an optional lazy token index if needed. No PDF parsing at notebook runtime — the notebook never touches the 17 MB file.

## Context loop protocol (how the work advances)
Each cycle:
1. **Refresh context**: read `plan.md` + `state.json` + cache stats (`loop.py status`).
2. **Emit brief**: `loop.py next` finds the first chapter with `status == "pending"` and writes `briefs/chapter-N.json` (page range, required sections, output path).
3. **Spawn subagent**: the brief is handed to a scout subagent that reads only the cached pages of that chapter and writes `notes/chapter-N.md` (summary, key concepts, notable quotes, page anchors).
4. **Update state**: `loop.py complete N` records word count, sections, timestamp.
5. Repeat until all 8 units (Ch 1–7 + Appendices) are done, then build the notebook and smoke-test.

## Chapter schedule (book print pages; PDF = print + 20)
| Unit | Chapter | Print pages | Status flow |
|---|---|---:|---|
| 0 | Introduction/Preface | xiii–xviii | pending |
| 1 | Introduction | 1–6 | pending |
| 2 | Novice | 7–32 | pending |
| 3 | Advanced Beginner | 33–58 | pending |
| 4 | Competent | 59–276 | pending |
| 5 | Proficient | 277–294 | pending |
| 6 | The Expert Trader | 295–296 | pending |
| 7 | Experience | 297–330 | pending |
| 8 | Appendices 1–2 | 331–345 | pending |

Chapter 4 is 9× the size of the others — it gets split into Section I (day timeframe) and Section II (long-term) briefs if the subagent output is thin.

## Acceptance criteria
- `lib/mom.py`: first run extracts (< 10 s), second run is cache-only; `chapters()`, `chapter_text(n)`, `page(i)`, `search(q)` all work offline.
- All 9 notes files exist, each grounded in the actual chapter text (page anchors).
- Notebook runs: `marimo run notebook/mind-over-markets.marimo.py` serves; selecting a chapter renders its note + raw text; search returns page hits.
- `state.json` reflects every unit as `done` with metrics.
- Everything committed on `work/3-market-profile` and pushed.

## Risks / mitigations
- pypdf text quality on chart-heavy pages → notes rely on text; figures noted as `[figure]`.
- Subagent drift (hallucinated concepts) → briefs require page-anchored quotes; loop validates output file exists and is non-trivial before marking done.
- Cache staleness → `loop.py status` shows source file hash; `lib/mom.py extract --force` regenerates.
