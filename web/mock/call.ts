/** What every route of the mock server gets, and the answers it can give. */

import type { MockState } from "./state";

export interface Call {
  state: MockState;
  request: Request;
  query: URLSearchParams;
  /** A named part of the path. */
  part: (name: string) => string;
}

export type Handler = (call: Call) => Response | Promise<Response>;
export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

export const json = (value: unknown, status = 200) => Response.json(value, { status });
export const nothing = () => new Response(null, { status: 204 });
export const projectOf = ({ state, part }: Call) => state.project(part("id"));
export const chapterOf = ({ part }: Call) => Number(part("n"));
export const scriptOf = (call: Call) => {
  const script = projectOf(call).scripts[chapterOf(call)];
  if (!script) throw new Error("This chapter has not been analysed yet.");
  return script;
};
