# Language models

A language model reads the book: who is in it, who speaks each line and how, and what is
heard. It never writes a word of what is spoken. Recitara also works
[without one](analysis.md#reading-by-rule-rules), less perceptively.

**Who gets the text.** A language model has to read the book, so the text goes to wherever the model
is. With Anthropic or OpenAI it is sent to that company, passage by passage. With another server
it is sent to the address you enter, which may be your own computer or anybody else's. By hand, you
carry it to a chat yourself. Only Ollama and other servers on this computer keep it here, and even
Ollama has models that run elsewhere: their names end in `cloud`, and the text goes to ollama.com. The
window says so where you choose, and `recitara make --help` does.

## Which one?

| You have | Choose | Notes |
|---|---|---|
| An API key, and quality matters | Claude Sonnet 5.6 or GPT-6.2 Sol | $3 to $4 per novel |
| An API key, and money matters | Claude Haiku 5.5 or GPT-6 Luna | about $0.20 per novel |
| A recent graphics card | Ollama with `qwen3.5:9b` or `gemma4:12b` | free and private |
| A chat subscription, no key | *By hand* | fine for a story, tedious for a novel |
| None of these | no model | instant and free, see the accuracy table |

Prices are those of December 2026; see [what it costs](analysis.md#what-it-costs).

**Tested for real:** Ollama 0.40 with `qwen3.5:4b`, and the relay with a large Claude model.
**Tested against a simulated server only:** Anthropic, OpenAI and OpenAI-compatible servers,
because no key was available. Their request formats follow the vendors' documentation.

## How small may a local model be?

Tried on the conversation in the library from chapter I of *The Canterville Ghost*, eleven
lines, most of them with a plain "said Mrs. Otis" (December 2026, two processor cores, no
graphics card):

| Model | Speakers right, alone | Together with the rules | Delivery | Needs |
|---|---|---|---|---|
| `qwen3.5:2b` | 2 of 11 | 11 of 11, by ignoring the model | useless | about 3 GB |
| `qwen3.5:4b` | 10 of 11 | 11 of 11 | plausible but nearly always neutral | about 5 GB |
| no model | | 11 of 11 | what verbs and adverbs say | nothing |

- Asked who appears in the same passage, `qwen3.5:4b` gave ten quotations that all exist, but
  took Washington Otis and his father, the Minister, for one person.
- **4 billion parameters are the least that helps**, and 8 to 12 billion is what we suggest.
  Larger local models are a recommendation, not a measurement: they did not fit the test
  machine.
- A model that fails on lines whose speaker the text names outright is not believed about
  the others. The rules take over and the project shows a warning. So a small model wastes
  time, but does not spoil the reading.
- **Without a graphics card, a local model is not practical for a book.** The eleven lines
  took ten minutes on the busy test machine. Use no model, or a hosted one.

## Setting up

**Anthropic, OpenAI.** Create a key in the vendor's console and enter it in the settings,
or in the terminal with `recitara config key anthropic`. Keys are never written to logs or error messages.

Nobody on the internet is asked anything because you look at a page. The window suggests models it
knows, and any other name can be typed in; the button *Ask … which models it has* gets the list of
today. A server on this computer is asked by itself.

**Ollama.** Install it from <https://ollama.com/download>, then `ollama pull qwen3.5:9b`.
Recitara asks for a context window of 16,384 tokens, because Ollama's own default is small
and silently drops the beginning of longer prompts. If memory allows, a larger
`llm_context_tokens` means fewer questions. A prompt that does not fit is refused, never cut.

**Another server** (LM Studio, llama.cpp, vLLM, OpenRouter …). Give its address including
`/v1` and the name of the model. Recitara asks for structured output by JSON schema, then
for plain JSON, then for text it can find JSON in, and remembers what worked. Set
`llm_context_tokens` to the window the server was started with; 16,384 is assumed.

**By hand (relay).** Every question becomes a file such as `0003-1f2e3d4c.prompt.md` in the
folder given as the address (default: `relay` in Recitara's home). Paste it into a chat
window and save the reply next to it as `0003-1f2e3d4c.answer.json`; text around the JSON
does no harm. Answers are kept, so you can stop at any time. A short story takes about three
questions, two per chapter, and two or three about names and unusual words.

The progress message names the waiting file at once. A question waits for a day unless you
set a time limit, cancelling takes effect within about a second, and a file that is still
being saved is not read before it has stopped changing. An answer that cannot be used stays where
it is; the message says what is wrong with it, and the question waits until the file has changed.
A program can show the question itself: `AnsweredByHand` in `ports.py` hands it number, text, both
paths, and why the last answer was refused.

## What happens when something goes wrong

- Too many requests, server errors and timeouts are retried up to five times, waiting as
  long as the service asks for.
- An answer in the wrong form is sent back once with the reason; a person who answers by hand has
  three tries. If that fails, the text is asked about again in halves, and at last read by rule.
  The project then shows a warning saying which paragraphs.
- Wrong keys, missing models and services that are not running stop the job with a sentence
  that says what to do. Everything answered so far is kept.

## Adding a provider

Write a class with one method, `_ask`, that sends a conversation and returns the text of the
answer (`llm/structured.py` does the checking and repairing), and add it to the table in
`llm/providers.py`. `llm/http.py` has the retries and the error messages.
