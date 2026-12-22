# 1. The language model returns labels, never text

**Status:** accepted

**Context.** The obvious design asks a model to rewrite a chapter as a script. Models drop
sentences, fix archaic spelling and merge paragraphs, and nobody notices until a listener
follows along with the book.

**Decision.** Code splits the text into segments by offsets. The model receives numbered
segments and returns labels for the numbers: speaker, delivery, scene, sound. Text to be
spoken is always sliced from the source.

**Consequences.** Verbatim output is a property of the data model and is checked by
`verify_coverage`. Segmentation has to be good without help from the model, which means
careful handling of quotation marks.
