# /// script
# dependencies = ["marimo"]
# ///
# /// marimo
# marimo_version = "0.25.2"
# ///
import marimo

app = marimo.App()


@app.cell
def _():
    import marimo as mo
    return mo,


@app.cell
def _(mo):
    import json
    import sys
    from pathlib import Path

    BASE = Path("/home/kirua/dev/strata-researcher/mind-over-markets")
    sys.path.insert(0, str(BASE / "lib"))
    import mom

    state = json.loads((BASE / "state.json").read_text())
    st = mom.stats()
    return BASE, mom, state, st


@app.cell
def _(mo, mom, state, st):
    table = "\n".join(
        f"| {u['id']} | {u['title']} | {u['start']}–{u['end']} | {u['status']} |"
        for u in state["units"]
    )
    mo.md(
        f"""## Mind Over Markets — Study Notebook

**Source:** `{st["source"].rsplit("/", 1)[-1]}` — {st["n_pages"]} pages, {st["total_chars"]:,} chars extracted.

| Unit | Title | PDF pages | Notes |
|---|---|---|---|
{table}
"""
    )


@app.cell
def _(BASE, mo, state):
    notes = []
    for unit in state["units"]:
        note_f = BASE / "notes" / f"unit-{unit['id']}.md"
        body = note_f.read_text() if note_f.exists() else "_Notes not written yet._"
        notes.append(mo.md(body))
    mo.vstack(notes)


@app.cell
def _(mo, mom, state):
    fence = "`" * 3
    full = []
    for ch in state["units"]:
        txt = mom.chapter_text(ch["id"])
        full.append(
            mo.md(
                f"### {ch['title']} — PDF pages {ch['start']}–{ch['end']}\n\n"
                f"{fence}text\n{txt}\n{fence}"
            )
        )
    mo.vstack(full)


@app.cell
def _(mo, mom):
    query = "value area"
    hits = mom.search(query, max_hits=15)
    mo.md(
        f"**Search “{query}”:** {len(hits)} hits\n\n"
        + "\n".join(f"- p{h['page']}: …{h['snippet']}…" for h in hits)
    )


if __name__ == "__main__":
    app.run()
