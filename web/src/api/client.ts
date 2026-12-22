/** Talks to the local server. Every failure becomes a sentence a person can act on. */

import { reportServerGone } from "./connection";
import { Versions } from "./versions";

const versions = new Versions();

/** The server answered, and said no. `message` is meant for the user. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** Somebody else changed the same thing first, for instance this user in another tab. */
export class ConflictError extends ApiError {
  constructor() {
    super(
      "This was changed somewhere else in the meantime, perhaps in another tab. You now see the " +
        "latest version. Please make your change again.",
      412,
    );
    this.name = "ConflictError";
  }
}

/** Nobody answered. */
export class ServerGoneError extends Error {
  constructor() {
    super("Recitara is not answering.");
    this.name = "ServerGoneError";
  }
}

/** What a proxy says when there is nothing behind it. */
const GATEWAY_ERRORS = new Set([502, 503, 504]);

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    reportServerGone();
    throw new ServerGoneError();
  }
  if (GATEWAY_ERRORS.has(response.status)) {
    reportServerGone();
    throw new ServerGoneError();
  }
  if (response.status === 412) throw new ConflictError();
  if (!response.ok) throw new ApiError(await explain(response), response.status);
  return response;
}

async function explain(response: Response): Promise<string> {
  const body: unknown = await response.json().catch(() => null);
  if (typeof body === "object" && body && "detail" in body && typeof body.detail === "string") {
    return body.detail;
  }
  return `The server answered with error ${response.status}.`;
}

interface Content {
  method: string;
  headers?: Record<string, string>;
  body?: string;
}

const withJson = (method: string, body: unknown): Content => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

const read = async <T>(response: Promise<Response>): Promise<T> => {
  const answer = await response;
  return (answer.status === 204 ? undefined : await answer.json()) as T;
};

interface DocumentChange {
  /** The address the document was read from. */
  document: string;
  /** The larger document it is part of, if there is one. */
  whole?: string;
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  /** What to change, below the address of the document. */
  path?: string;
  body?: unknown;
}

/** The caller names the type it expects; the server's schema is what guarantees it. */
export const api = {
  get: <T>(path: string, signal?: AbortSignal) =>
    read<T>(versions.seen(path, send(path, signal ? { signal } : {}))),
  post: <T>(path: string, body: unknown = null) => read<T>(send(path, withJson("POST", body))),
  put: <T>(path: string, body: unknown) => read<T>(send(path, withJson("PUT", body))),
  patch: <T>(path: string, body: unknown) => read<T>(send(path, withJson("PATCH", body))),
  delete: <T = undefined>(path: string) => read<T>(send(path, { method: "DELETE" })),
  /** Changes a document, unless somebody else changed it since we read it. */
  change: <T>(change: DocumentChange) => {
    const { document, whole, method, path = "", body } = change;
    const content: Content = body === undefined ? { method } : withJson(method, body);
    return read<T>(
      versions.changed(document, whole, (condition) =>
        send(document + path, { ...content, headers: { ...content.headers, ...condition } }),
      ),
    );
  },
  upload: <T>(method: "POST" | "PUT", path: string, form: FormData) =>
    read<T>(send(path, { method, body: form })),
  /** For sounds made on request. The headers say what can be heard. */
  audio: (path: string, body?: unknown): Promise<Response> =>
    send(path, body === undefined ? {} : withJson("POST", body)),
};

/** Encodes ids that become part of a path. */
export const at = (strings: TemplateStringsArray, ...parts: (string | number)[]): string =>
  String.raw({ raw: strings }, ...parts.map((part) => encodeURIComponent(part)));
