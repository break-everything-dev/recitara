import { describe, expect, it } from "vitest";

import { Versions } from "@/api/versions";

const answer = (tag: string) => new Response(null, { headers: { ETag: tag } });

/** Records which version a change claims to be based on. */
async function basedOn(versions: Versions, document: string, whole?: string, next = "new") {
  let condition = "";
  await versions.changed(document, whole, (headers) => {
    condition = headers["If-Match"] ?? "none";
    return Promise.resolve(answer(next));
  });
  return condition;
}

describe("the version a change is based on", () => {
  it("is the one that was read, and then the one our own change led to", async () => {
    const versions = new Versions();
    expect(await basedOn(versions, "/script")).toBe("none");
    await versions.seen("/script", Promise.resolve(answer("a")));
    expect(await basedOn(versions, "/script", undefined, "b")).toBe("a");
    expect(await basedOn(versions, "/script")).toBe("b");
  });

  it("is that of the cast for a character nobody has touched yet", async () => {
    const versions = new Versions();
    await versions.seen("/cast", Promise.resolve(answer("cast 1")));
    expect(await basedOn(versions, "/cast/nell", "/cast", "nell 2")).toBe("cast 1");
    expect(await basedOn(versions, "/cast/nell", "/cast")).toBe("nell 2");
  });

  it("is unknown for others after our own change, until the cast is read again", async () => {
    const versions = new Versions();
    await versions.seen("/cast", Promise.resolve(answer("cast 1")));
    await basedOn(versions, "/cast/nell", "/cast", "nell 2");
    expect(await basedOn(versions, "/cast/ida", "/cast")).toBe("none");
    await versions.seen("/cast", Promise.resolve(answer("cast 2")));
    expect(await basedOn(versions, "/cast/nell", "/cast")).toBe("cast 2");
  });

  it("is not taken from an answer that crossed our own change", async () => {
    const versions = new Versions();
    let arrive: (response: Response) => void = () => undefined;
    const late = versions.seen("/script", new Promise((resolve) => (arrive = resolve)));
    await basedOn(versions, "/script", undefined, "after");
    arrive(answer("before"));
    await late;
    expect(await basedOn(versions, "/script")).toBe("after");
  });
});
