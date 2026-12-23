# 6. Sounds beside the text, and only for words that need them

**Status:** accepted

**Context.** Speech engines name the letters of words they have no rule for ("Shh" became
S-H-H, "Kvasir" K-vasir) and guess at names. In classics between 50 and 600 different words are
unknown to a dictionary: 2 to 6 % of the vocabulary, under 1 % of what is spoken, and the
commonest are the main characters. Until now only the user could help, by a respelling that took
the word's place in the text.

**Decision.**

1. A request to an engine keeps the text of the page and carries the sounds of single words
   beside it (`SpeechRequest.sounds`), each in phonetic script and as a respelling. Every engine
   writes them in its own way: phonemes if it takes any, a note to the actor, or the respelling.
2. Which words need that is found by rule: those that a dictionary does not explain, noises, and
   words with two readings. Ordinary words are never touched. A regular-looking name is left to
   the voice unless somebody knows better, because our guess was measured to be no better than
   the engine's.
3. How they sound comes from whoever knows best: the user, an earlier book of the series, the
   book itself, a language model that is asked once per book, and last our own rules, which turn
   any string into syllables. A model gives labels (decision 1): it cannot change what is read.
4. For words with two readings the model chooses between readings we give it. Research found that
   models invent phonemes for them badly (57 % right) and choose well (96 %).
5. The dictionary that ships is the CMU Pronouncing Dictionary (BSD-style), stored as groups of
   letters with their sounds. The same 400 KB then serve as dictionary and as the model that
   guesses unknown words.

**Rejected.**

- *Respelling the text for all engines.* "her-my-uh-nee" is a new unknown word. With Pocket TTS
  0.7 of its sounds were wrong instead of 2.6; with phonemes nothing is left to chance.
- *Marks inside the text*, as SSML and Kokoro's own front end have them. Every engine would have
  to take them out again, and one that forgot would read them aloud.
- *Kokoro's own front end (misaki).* Its dictionaries are good and Apache-2.0, but it hands
  unknown words to eSpeak, which is where the trouble comes from, and serves one engine only.
- *Rules for ten languages.* Written and measured: only those for Polish, Russian, Chinese and
  Greek names beat guessing from the dictionary, which is full of immigrants' names.
- *A long list of names.* It would teach every word instead of finding the few that matter.

**Consequences.** Changing one word records only the lines that contain it. English only, so far.
eSpeak, which does the phonemes of Kokoro and Piper, stays GPL and optional; none of this needs it.
