#!/usr/bin/env python3
"""
Recall Deck Forge: turn a plain-text card list into a spaced-repetition deck
and a printable cut-out card sheet.

    python3 build.py configs/intro-statistics.json
    python3 build.py configs/intro-statistics.json --svg-cover samples/preview-cover.svg \
                                                   --svg-sheet samples/preview-cards.svg

One config file holds the deck metadata and the cards (front, back, tag). The
build writes:

    build/deck.tsv    tab-separated, imports straight into Anki (front, back, tags)
    build/deck.csv    the same cards as RFC 4180 CSV for any other tool
    build/deck.html   the printable sheet, six cards to an A4 page
    build/deck.pdf    the same sheet as PDF, printed by headless Chrome

Front sheets and their matching back sheets are interleaved, so a duplex print
(flip on the long edge) gives you cut-out cards that line up.

Free tools only: Python standard library and headless Chrome.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PER_PAGE = 6  # two columns by three rows


def esc(text: str) -> str:
    keep = {"<b>", "</b>", "<i>", "</i>", "<sup>", "</sup>", "<sub>", "</sub>"}
    out = html.escape(str(text), quote=False)
    for tag in keep:
        out = out.replace(html.escape(tag, quote=False), tag)
    return out


_NAMED = {
    "&middot;": "&#183;",
    "&nbsp;": "&#160;",
    "&times;": "&#215;",
    "&mdash;": "&#8212;",
    "&ndash;": "&#8211;",
    "&rarr;": "&#8594;",
    "&larr;": "&#8592;",
    "&hellip;": "&#8230;",
}


def xml_safe(svg: str) -> str:
    """SVG is parsed as XML, which knows only five named entities. Swap the rest."""
    for name, ref in _NAMED.items():
        svg = svg.replace(name, ref)
    return svg


def find_chrome() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        path = shutil.which(name)
        if path:
            return path
    raise SystemExit("No Chrome or Chromium found. Install Google Chrome, or set CHROME=/path/to/chrome.")


def count_pages(pdf: Path) -> int:
    for cmd in (["pdfinfo"], ["qpdf", "--show-npages"]):
        if not shutil.which(cmd[0]):
            continue
        res = subprocess.run(cmd + [str(pdf)], capture_output=True, text=True)
        if res.returncode:
            continue
        if cmd[0] == "pdfinfo":
            for line in res.stdout.splitlines():
                if line.lower().startswith("pages:"):
                    return int(line.split()[1])
        else:
            return int(res.stdout.strip())
    return 0


def chunks(items: list[dict], size: int) -> list[list[dict]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def load_deck(path: Path) -> dict:
    deck = json.loads(path.read_text(encoding="utf-8"))
    if not deck.get("cards"):
        raise SystemExit(f"{path} has no cards.")
    for i, card in enumerate(deck["cards"], start=1):
        card.setdefault("id", f"c{i:02d}")
        card.setdefault("tag", deck.get("default_tag", "general"))
        for field in ("front", "back"):
            if not str(card.get(field, "")).strip():
                raise SystemExit(f"card {card['id']} is missing its {field}.")
    return deck


def tag_counts(deck: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for card in deck["cards"]:
        counts[card["tag"]] = counts.get(card["tag"], 0) + 1
    return dict(sorted(counts.items()))


def card_html(card: dict, index: int, side: str) -> str:
    body = card["front"] if side == "front" else card["back"]
    kicker = f"<span class='num'>{index}</span><span class='chip'>{esc(card['tag'])}</span>"
    if side == "back":
        return (
            f"<div class='card back'><div class='kicker'>{kicker}<span class='side'>back</span></div>"
            f"<div class='body answer'>{esc(body)}</div></div>"
        )
    return (
        f"<div class='card front'><div class='kicker'>{kicker}<span class='side'>front</span></div>"
        f"<div class='body question'>{esc(body)}</div></div>"
    )


def sheet_html(cards: list[dict], start: int, side: str, sheet_no: int, sheets: int) -> str:
    cells = [card_html(c, start + i, side) for i, c in enumerate(cards)]
    while len(cells) < PER_PAGE:
        cells.append("<div class='card blank'></div>")
    return (
        f"<section class='sheet'><div class='grid'>{''.join(cells)}</div>"
        f"<div class='foot'><span>cut on the dashed lines</span>"
        f"<span>sheet {sheet_no} of {sheets} &middot; {side}s</span></div></section>"
    )


def render_html(deck: dict) -> str:
    meta = deck["deck"]
    cards = deck["cards"]
    css = (ROOT / "theme/deck.css").read_text(encoding="utf-8")
    counts = tag_counts(deck)
    groups = chunks(cards, PER_PAGE)
    sheets: list[str] = []
    for n, group in enumerate(groups, start=1):
        sheets.append(sheet_html(group, (n - 1) * PER_PAGE + 1, "front", n, len(groups)))
        sheets.append(sheet_html(group, (n - 1) * PER_PAGE + 1, "back", n, len(groups)))

    tag_list = "".join(
        f"<li><b>{esc(tag)}</b><span>{count} card{'s' if count != 1 else ''}</span></li>"
        for tag, count in counts.items()
    )
    cover = f"""<section class="cover">
  <div class="eyebrow">{esc(meta['code'])} &middot; {esc(meta['term'])}</div>
  <h1>{esc(meta['name'])}</h1>
  <p class="lede">{esc(meta.get('lede', ''))}</p>
  <dl class="facts">
    <div><dt>Cards</dt><dd>{len(cards)}</dd></div>
    <div><dt>Topics</dt><dd>{len(counts)}</dd></div>
    <div><dt>Sheets</dt><dd>{len(groups)}</dd></div>
  </dl>
  <ul class="tags">{tag_list}</ul>
  <div class="how">
    <div class="lbl">How to use this deck</div>
    <ol>
      <li>Import <code>build/deck.tsv</code> into Anki: File &rarr; Import, fields separated by tab, tags in the third column.</li>
      <li>Or print this file double-sided, flipping on the long edge, and cut on the dashed lines.</li>
      <li>Answer out loud before you turn the card. Cards you get wrong come back sooner.</li>
    </ol>
  </div>
  <div class="cover-foot"><span>Cards drawn from {esc(meta['source']['name'])} ({esc(meta['source']['license'])})</span><span>{len(cards)} cards</span></div>
</section>"""
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        f"<title>{esc(meta['name'])}</title><style>{css}</style></head><body>"
        + cover
        + "".join(sheets)
        + "</body></html>"
    )


def cover_svg(deck: dict) -> str:
    """Cover as vector artwork, so the repository can show a preview without a binary."""
    meta = deck["deck"]
    counts = tag_counts(deck)
    accent, ink, rule, muted = "#1f5f4e", "#14161a", "#cfd3da", "#5a616b"
    rows = []
    y = 470
    for tag, count in counts.items():
        rows.append(
            f'<text x="98" y="{y}" font-family="Georgia, serif" font-size="15" fill="{ink}">{html.escape(tag)}</text>'
            f'<text x="696" y="{y}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="12" fill="{muted}">'
            f'{count} card{"s" if count != 1 else ""}</text>'
            f'<line x1="98" y1="{y + 10}" x2="696" y2="{y + 10}" stroke="{rule}"/>'
        )
        y += 32
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 794 1123" width="794" height="1123" role="img" aria-label="{html.escape(meta['name'])} deck cover">
  <rect width="794" height="1123" fill="#ffffff"/>
  <rect x="0" y="0" width="794" height="10" fill="{accent}"/>
  <text x="98" y="150" font-family="Helvetica, Arial, sans-serif" font-size="11" letter-spacing="3" fill="{accent}">{html.escape(meta['code'].upper())} &middot; {html.escape(meta['term'].upper())}</text>
  <text x="98" y="212" font-family="Georgia, serif" font-size="40" font-weight="600" fill="{ink}">Recall deck</text>
  <text x="98" y="256" font-family="Georgia, serif" font-size="22" fill="{muted}">{html.escape(meta['name'])}</text>
  <line x1="98" y1="286" x2="696" y2="286" stroke="{accent}" stroke-width="2"/>
  <text x="98" y="330" font-family="Helvetica, Arial, sans-serif" font-size="13" fill="{ink}">{len(deck['cards'])} cards &nbsp;&middot;&nbsp; {len(counts)} topics &nbsp;&middot;&nbsp; importable as TSV and printable as cut-out cards</text>
  <text x="98" y="436" font-family="Helvetica, Arial, sans-serif" font-size="11" letter-spacing="2" fill="{muted}">TOPICS</text>
  {''.join(rows)}
  <text x="98" y="1004" font-family="Helvetica, Arial, sans-serif" font-size="9" fill="#6b7280">Built from {html.escape(meta['source']['name'])} ({html.escape(meta['source']['license'])})</text>
  <text x="696" y="1004" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="9" fill="#6b7280">spaced repetition &middot; one idea per card</text>
</svg>
"""


def sheet_svg(deck: dict, side: str = "front") -> str:
    """One sheet of cards as vector artwork, six to the page, for a preview."""
    accent, ink, rule, muted = "#1f5f4e", "#14161a", "#cfd3da", "#5a616b"
    cards = deck["cards"][:PER_PAGE]
    cw, ch, gap, left, top = 349, 320, 16, 40, 52
    parts: list[str] = []
    for i, card in enumerate(cards):
        col, row = i % 2, i // 2
        x = left + col * (cw + gap)
        y = top + row * (ch + gap)
        text = card["front"] if side == "front" else card["back"]
        lines = wrap(text, 40 if side == "front" else 44)
        size = 17 if side == "front" else 13
        body = "".join(
            f'<text x="{x + 20}" y="{y + 84 + j * (size + 8)}" font-family="Georgia, serif" font-size="{size}" fill="{"#14161a" if side == "front" else "#3b4048"}">{html.escape(line)}</text>'
            for j, line in enumerate(lines)
        )
        parts.append(
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="6" fill="#ffffff" stroke="{rule}" stroke-dasharray="6 5"/>'
            f'<text x="{x + 20}" y="{y + 34}" font-family="Helvetica, Arial, sans-serif" font-size="11" font-weight="700" fill="{accent}">{i + 1}</text>'
            f'<text x="{x + 44}" y="{y + 34}" font-family="Helvetica, Arial, sans-serif" font-size="10" letter-spacing="1.5" fill="{muted}">{html.escape(card["tag"].upper())}</text>'
            f'<text x="{x + cw - 20}" y="{y + 34}" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="9" fill="{muted}">{side}</text>'
            f'<line x1="{x + 20}" y1="{y + 46}" x2="{x + cw - 20}" y2="{y + 46}" stroke="{rule}"/>'
            f"{body}"
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 794 1123" width="794" height="1123" role="img" aria-label="A printable sheet of six {side} cards">
  <rect width="794" height="1123" fill="#f6f5f1"/>
  {''.join(parts)}
  <text x="40" y="1090" font-family="Helvetica, Arial, sans-serif" font-size="9" fill="#6b7280">cut on the dashed lines</text>
  <text x="754" y="1090" text-anchor="end" font-family="Helvetica, Arial, sans-serif" font-size="9" fill="#6b7280">sheet 1 &middot; {side}s</text>
</svg>
"""


def wrap(text: str, width: int) -> list[str]:
    words, lines, line = str(text).split(), [], ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if len(candidate) > width and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines[:8]


def write_tables(deck: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tsv = out_dir / "deck.tsv"
    with tsv.open("w", encoding="utf-8", newline="") as fh:
        for card in deck["cards"]:
            front = " ".join(str(card["front"]).split())
            back = " ".join(str(card["back"]).split())
            fh.write(f"{front}\t{back}\t{card['tag']}\n")
    csv_path = out_dir / "deck.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["front", "back", "tags", "id"])
        for card in deck["cards"]:
            writer.writerow([card["front"], card["back"], card["tag"], card["id"]])
    return tsv, csv_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a flashcard deck and its printable sheet.")
    parser.add_argument("config", nargs="?", default="configs/intro-statistics.json")
    parser.add_argument("--out", default="build/deck.pdf")
    parser.add_argument("--svg-cover", default=None)
    parser.add_argument("--svg-sheet", default=None)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()

    deck = load_deck(ROOT / args.config)
    pdf = ROOT / args.out
    pdf.parent.mkdir(parents=True, exist_ok=True)

    tsv, csv_path = write_tables(deck, pdf.parent)
    html_path = pdf.with_suffix(".html")
    html_path.write_text(render_html(deck), encoding="utf-8")

    if args.svg_cover:
        target = ROOT / args.svg_cover
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(xml_safe(cover_svg(deck)), encoding="utf-8")
        print(f"svg    {target.relative_to(ROOT)}")
    if args.svg_sheet:
        target = ROOT / args.svg_sheet
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(xml_safe(sheet_svg(deck, "front")), encoding="utf-8")
        print(f"svg    {target.relative_to(ROOT)}")

    cmd = [
        find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
        "--run-all-compositor-stages-before-draw", "--virtual-time-budget=15000",
        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html_path.as_uri(),
    ]
    subprocess.run(cmd, capture_output=True, text=True)
    if not pdf.exists():
        raise SystemExit("Chrome did not write a PDF.")

    pages = count_pages(pdf)
    counts = tag_counts(deck)
    print(f"tsv    {tsv.relative_to(ROOT)}  ({len(deck['cards'])} cards)")
    print(f"csv    {csv_path.relative_to(ROOT)}")
    print(f"html   {html_path.relative_to(ROOT)}")
    print(f"pdf    {pdf.relative_to(ROOT)}  ({pages} pages, {pdf.stat().st_size // 1024} KB)")
    if args.report:
        print(json.dumps({
            "cards": len(deck["cards"]),
            "topics": counts,
            "sheets": -(-len(deck["cards"]) // PER_PAGE),
            "pages": pages,
        }, indent=2))


if __name__ == "__main__":
    main()
