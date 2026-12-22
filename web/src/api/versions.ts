/**
 * Remembers which version of a document we have seen, so that a change can say what it was
 * based on. The server then refuses to overwrite what somebody else did in the meantime.
 *
 * Documents are named by the address they are read from. A document can be part of another,
 * as a character is part of the cast; whoever has seen the whole has seen the part.
 */
export class Versions {
  private readonly tags = new Map<string, string>();
  /** Counts beginnings and ends of our own changes, by document. */
  private readonly steps = new Map<string, number>();

  /** Notes the version of what was read. */
  async seen(document: string, answer: Promise<Response>): Promise<Response> {
    const before = this.steps.get(document);
    const response = await answer;
    // An answer that crossed one of our own changes on its way shows the state before it.
    if (this.steps.get(document) !== before) return response;
    this.note(document, response);
    for (const part of this.tags.keys()) {
      if (part.startsWith(`${document}/`)) this.tags.delete(part);
    }
    return response;
  }

  /** Makes a change and notes the version it led to. */
  async changed(
    document: string,
    whole: string | undefined,
    send: (condition: Record<string, string>) => Promise<Response>,
  ): Promise<Response> {
    const tag = this.tags.get(document) ?? (whole && this.tags.get(whole));
    this.step(document, whole);
    try {
      const response = await send(tag ? { "If-Match": tag } : {});
      this.note(document, response);
      return response;
    } finally {
      this.step(document, whole);
    }
  }

  private note(document: string, response: Response): void {
    const tag = response.headers.get("ETag");
    if (tag) this.tags.set(document, tag);
    else this.tags.delete(document);
  }

  /** Our own change makes the version of the whole a thing of the past, too. */
  private step(document: string, whole: string | undefined): void {
    if (whole) this.tags.delete(whole);
    for (const name of whole ? [document, whole] : [document]) {
      this.steps.set(name, (this.steps.get(name) ?? 0) + 1);
    }
  }
}
