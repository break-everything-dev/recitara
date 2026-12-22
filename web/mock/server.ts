/**
 * A stand-in for the Python server, for development, screenshots and tests.
 *
 * It speaks web-standard `Request` and `Response`, so the Vite plugin and the unit tests
 * use the very same code. Everything lives in memory and starts afresh each time.
 * `POST /api/__mock/<scenario>` puts it into a known state.
 */

import type { Call } from "./call";
import { routes } from "./routes";
import { MockState, type Scenario } from "./state";

const problem = (detail: string, status: number) => Response.json({ detail }, { status });

/** A short name for a version of something. */
function tagFor(value: unknown): string {
  let hash = 0;
  for (const letter of JSON.stringify(value)) hash = (hash * 31 + letter.charCodeAt(0)) | 0;
  return `"${hash >>> 0}"`;
}

/** Turns "/projects/:id" into an expression with one named group per part. */
const compiled = routes.map(([method, path, handler]) => ({
  method,
  pattern: new RegExp(`^/api${path.replaceAll(/:(\w+)/g, "(?<$1>[^/]+)")}$`),
  handler,
}));

export class MockServer {
  state: MockState;

  constructor(
    scenario: Scenario = "shelf",
    private readonly stepMs = 900,
  ) {
    this.state = new MockState(scenario, stepMs);
  }

  async handle(request: Request): Promise<Response> {
    const { pathname, searchParams } = new URL(request.url);
    const scenario = /^\/api\/__mock\/(\w+)$/.exec(pathname)?.[1];
    if (scenario) {
      this.state = new MockState(scenario as Scenario, this.stepMs);
      return new Response(null, { status: 204 });
    }
    for (const { method, pattern, handler } of compiled) {
      const parts = method === request.method ? pattern.exec(pathname)?.groups : undefined;
      if (!parts && !(method === request.method && pattern.test(pathname))) continue;
      const call: Call = {
        state: this.state,
        request,
        query: searchParams,
        part: (name) => decodeURIComponent(parts?.[name] ?? ""),
      };
      try {
        const conflict = this.conflict(request, call);
        if (conflict) return problem(conflict, 412);
        return this.tagged(await handler(call), call);
      } catch (error) {
        return problem(error instanceof Error ? error.message : "Something went wrong.", 404);
      }
    }
    return problem(`The mock server has no ${request.method} ${pathname}.`, 404);
  }

  private conflict(request: Request, call: Call): string {
    const wanted = request.headers.get("If-Match");
    if (!wanted || this.tagsOf(call).includes(wanted)) return "";
    return "This was changed somewhere else in the meantime.";
  }

  /** Versions that stand for the document of a call: its own and that of the whole cast. */
  private tagsOf({ state, part }: Call): string[] {
    const project = part("id") && state.projects.find((p) => p.id === part("id"));
    if (!project) return [];
    const character = project.cast?.characters.find((c) => c.id === part("character"));
    const documents = part("n") ? [project.scripts[Number(part("n"))]] : [character, project.cast];
    return documents.filter(Boolean).map(tagFor);
  }

  private tagged(response: Response, call: Call): Response {
    const [tag] = this.tagsOf(call);
    if (tag) response.headers.set("ETag", tag);
    return response;
  }
}
