# How a book is read

`analysis` turns a `Book` into a `Cast` (who speaks and how they sound) and one
`ChapterScript` per chapter (who says which characters of the text, how, and what is heard
around it). `analyse_book` in `recitara/analysis/__init__.py` is the only entry point.

```
Book ─► segmentation ─► pieces ──┬─► with a model:  people ► merging ► voices ► lines, scenes
        (code only)              └─► without:       rules/
                                          │
                        existing cast ► combine ► verify_coverage ► Analysis
```

The one rule behind everything is [decision 1](decisions/0001-labels-not-text.md): code cuts
the text, the model puts labels on numbered pieces. Whatever a model answers, the words of
the book cannot change.

## Cutting: `segmentation.py`, `quotes.py`, `dashes.py`

A model may later correct *who* speaks, but it cannot move the border between speech and
narration, so this has to be right.

1. **Which marks does the book use?** `detect_style` counts over the whole book: “double”,
   ‘single’ (British), «guillemets» or „German“, and whether paragraphs open with a dialogue
   dash (French, Spanish, Russian, Joyce). Single marks count only after punctuation, since
   most are apostrophes.
2. **Where does each quotation begin and end?** Each mark is judged by its neighbours first
   and by its shape second, because "smart" quotes often curl the wrong way. A missing or
   doubled mark is resolved inside its paragraph and never flips the rest of the chapter.
   Speech that continues over paragraphs is recognised by the repeated opening mark, or, for
   verse and letters, by a closing mark that turns up later.
3. **Is it speech at all?** “Red Reuben” as the title of a role stays with the narrator. The
   evidence is a speech verb next to it, the punctuation, and whether the sentence simply
   runs on.

Known limits: a book without any marks for speech (some old French and English prints)
yields no dialogue; a list that starts with single hyphens is not read as dialogue, so
neither is speech marked that way; narration is one piece per paragraph even if its mood
changes halfway.

## Reading with a language model

| Pass | File | Prompt | Asked | Gets | Answers |
|---|---|---|---|---|---|
| 1a | `people.py` | `people.md` | once per ~24,000 tokens of text | numbered paragraphs of the whole book | everyone in them, with quotations |
| 1b | `merging.py` | `merge.md` | once, if the book took several parts | the list of people | who is the same person, who says "I" |
| 1c | `voices.py` | `voices.md` | once per ~20 people | numbered observations | voice, summary, stages of life |
| 2 | `lines.py`, `deciding.py` | `lines.md` | once per ~6,000 tokens | numbered pieces and the cast | speaker and delivery per piece |
| 3 | `scenes.py` | `scenes.md` | once per chapter | numbered paragraphs | scenes, backgrounds, cues |

Parts shrink to fit smaller models: the window is shared between instructions, text and
answer by `share_context`.

**What keeps a model honest**

- *Quotations are checked* (`evidence.py`): exactly, then ignoring case, line breaks and
  quote style, then close by with a word or so different. We keep the book's own wording and
  position. A claim whose quotation is not found becomes *inferred*, and says so.
- *Joining people is guarded*: never two genders, never Mr. with Mrs., never two first names
  of one family, never two proper names the model listed side by side.
- *The text overrules the model*: if a tag names the speaker ("said Mrs. Otis"), that is
  who speaks. If it says "whispered", the line is whispered.
- *The text examines the model*: those same lines show whether it can be trusted. Below four
  in five right, the rules decide about the other lines as well, and a warning says so.
- *Gaps are filled by rule*: unknown ids, missing numbers and unusable answers. An unusable
  answer is first retried in halves. What the rules had to do alone is listed in
  `Analysis.warnings`.
- *Text is data*: it stands between tags, and every prompt says that nothing inside is an
  instruction.

**Answers are remembered** in `cache_dir`, keyed by model, prompt version and the complete
question. An interrupted run resumes, and a second run costs nothing. Change a prompt's
`version` when you change its meaning.

### What it costs

Measured by sending *Pride and Prejudice* (122,000 words, 1,800 lines of speech) through the
pipeline and counting characters, four to a token; answers are scaled from real ones for
*The Canterville Ghost*. Prices of December 2026, without the discount for cached
instructions.

| | Requests | Tokens in | Tokens out |
|---|---|---|---|
| People, merging, voices | 15 | 203,000 | 52,000 |
| Lines | 65 | 341,000 | 90,000 |
| Scenes | 61 | 220,000 | 19,000 |
| **Whole novel** | **141** | **764,000** | **162,000** |

That is about $0.20 with Claude Haiku 5.5, $3 to $4 with Claude Sonnet 5.6 and $6 to $8 with
Claude Opus 5.6. The upper ends allow for the model's own thinking.

## Reading by rule: `rules/`

`analyse_book(book, None)` needs no model, no network and less than a second for a novel. It
also fills the gaps in the other mode.

- Speakers (`speakers.py`, `situation.py`) come from tags, then from who else spoke in the
  paragraph, who acts in it, who was addressed, and turn-taking. "He" is resolved by gender,
  "his wife" by surname.
- People (`people.py`) are joined by name and by introductions such as "Mrs. Umney, the
  housekeeper,". Ages come from "a girl of fifteen" or from "old", "young", "little".
- Delivery comes from the verb and its adverbs (`lexicon.py`), sounds from a list of words
  (`sound_words.py`) that skips the denied, compared, imagined and remembered.

Share of spoken pieces with the right speaker, against labels made by hand. A person who
appears under two entries counts as wrong.

| Text | Pieces | Right | |
|---|---|---|---|
| *The Canterville Ghost*, I and II | 31 | 100 % | used while writing the rules |
| *The Canterville Ghost*, complete | 114 | 96 % | used while writing the rules |
| *The Wonderful Wizard of Oz*, III and V | 107 | 94 % | 82 % before general fixes |
| *Pride and Prejudice*, I to III | 82 | 89 % | 43 % before general fixes |
| *Alice in Wonderland*, VI | 108 | 94 % | never used for tuning |
| *Alice in Wonderland*, IV | 59 | 61 % | never used; voices shouting off stage |

So: good for conversations of two or three with ordinary tags, poor for crowds and for
speakers who are only hinted at. Speaker rules are written for English. Other languages get
the cutting, but most lines stay `unknown`.

## Changing things

- **A prompt**: edit `prompts/*.md`, raise its version, and run the relay provider (see
  [language models](language-models.md)) on a chapter you know.
- **An answer form**: `answers.py`. End every list item with a short field, or some models
  stop after the first item.
- **A rule**: `tests/unit/analysis/test_canterville.py` holds the accuracy above a floor on
  the complete book.
