# Recall Deck Forge

**Recall Deck Forge turns one plain-text card list into two study artifacts at once: a spaced-repetition deck you can import into Anki, and a printable sheet of cut-out cards for the days you want to study away from a screen.**

![Deck cover](samples/preview-cover.svg)

Making flashcards is not hard, it is just tedious, and tedious is why most decks never get finished. The cards already exist in a student's head, in a lecture handout, or in the back of a textbook chapter. This repo is the small pipeline that takes that list once, in a single JSON file, and produces everything else: the import file, the CSV, the printable sheet, and a vector cover so the repo can show a preview without committing a binary.

## The sample

`samples/` is a 24-card deck built from the opening chapters of OpenStax *Introductory Statistics 2e*: four topics, four sheets of six cards.

![A sheet of cards](samples/preview-cards.svg)

The build wrote both previews as SVG, so they stay in step with the content and nothing binary needs to live in the repository. The PDF is built by the same command and uploaded as a workflow artifact.

## Use it

```bash
python3 build.py configs/intro-statistics.json
```

That writes:

| File | What it is |
| --- | --- |
| `build/deck.tsv` | front, back and tag separated by tabs: Anki's plain-text import, third column read as tags |
| `build/deck.csv` | the same cards as RFC 4180 CSV, with an id column, for any other tool |
| `build/deck.html` | the printable sheet, six cards to an A4 page |
| `build/deck.pdf` | the same sheet as PDF, printed by headless Chrome |

Add the previews:

```bash
python3 build.py configs/intro-statistics.json \
  --svg-cover samples/preview-cover.svg \
  --svg-sheet samples/preview-cards.svg \
  --report
```

`--report` prints the card count, the count per topic, the number of sheets and the page count as JSON.

## Printing that actually lines up

The PDF interleaves each sheet of fronts with its matching sheet of backs, in the same positions on the page. Print double-sided, flip on the long edge, and every front ends up behind its own back. Cut on the dashed lines and you have cards. There is a cover page first, then front/back pairs.

## The config file

```json
{
  "deck": {
    "name": "Introductory Statistics: Core Recall",
    "code": "STAT 101",
    "term": "Exam week",
    "lede": "One line about what the deck covers.",
    "default_tag": "general",
    "source": { "name": "OpenStax Introductory Statistics 2e", "license": "CC BY 4.0" }
  },
  "cards": [
    {
      "id": "c01",
      "tag": "describing-data",
      "front": "Mean or median: which one moves when an outlier arrives?",
      "back": "The mean. It adds up every value, so one extreme value drags it."
    }
  ]
}
```

Only `front` and `back` are required. A card without a `tag` takes `deck.default_tag`, and a card without an `id` is numbered in order. The build stops with a clear message if a card is missing its front or back, because a half-empty card is worse than no card.

Cards are written for recall, not recognition: one idea per card, a question on the front that can be answered out loud, and a short answer on the back that restates the idea rather than hinting at it.

## What is in the repository

```
build.py                     the whole pipeline, standard library only
configs/intro-statistics.json  the sample deck: 24 cards, 4 topics
theme/deck.css               print styles: A4, six cards a sheet, cut lines
samples/preview-cover.svg    vector cover, written by the build
samples/preview-cards.svg    vector sheet of six cards, written by the build
tools/fetch_fonts.sh         optional: download the webfonts used when they are available
.github/workflows/build.yml  builds the PDF on every push and uploads it as an artifact
```

## Requirements

Python 3.9 or newer, and Chrome or Chromium on the `PATH`. Nothing else is needed for the deck, the CSV or the PDF. `pdfinfo` or `qpdf` are used only to report the page count, and are optional.

## Adding your own deck

1. Copy `configs/intro-statistics.json` to `configs/your-topic.json`.
2. Replace the `deck` block and the cards.
3. Run the build with `--svg-cover samples/your-topic-cover.svg --svg-sheet samples/your-topic-cards.svg`.
4. Import `build/deck.tsv` into Anki, or print `build/deck.pdf`.

The pipeline does not care what the subject is. History dates, anatomy terms, irregular verbs and API methods all work the same way, because the only thing it needs is a front and a back.

## License

MIT for the code. The sample cards paraphrase material from OpenStax *Introductory Statistics 2e*, which is CC BY 4.0.
