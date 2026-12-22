import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { MockServer } from "@mock/server";

import { startApp } from "../app";

const panel = (name: string) => screen.findByRole("complementary", { name });

describe("the library", () => {
  it("invites you when it is empty", async () => {
    startApp("/", "empty");
    expect(await screen.findByText("Which book would you like to hear?")).toBeInTheDocument();
  });

  it("names the next thing to do for the latest book", async () => {
    startApp("/");
    const current = await screen.findByRole("region", { name: "Carry on" });
    expect(within(current).getByText("2 of 7 chapters recorded")).toBeInTheDocument();
    expect(within(current).getByRole("link", { name: "Record the rest" })).toHaveAttribute(
      "href",
      "/books/canterville/make",
    );
  });
});

describe("a new book", () => {
  it("goes from the catalogue through the first reading to a cast", async () => {
    const { user } = startApp("/new", "empty");
    await user.type(screen.getByLabelText("Title or author"), "canterville");
    await user.click(await screen.findByRole("button", { name: /^Add The Canterville Ghost/ }));
    await user.click(await screen.findByRole("button", { name: "Read the book" }));
    await user.click(await screen.findByRole("link", { name: "Meet the cast" }));
    expect(await screen.findByRole("link", { name: "Virginia Otis" })).toBeInTheDocument();
  });

  it("can be read by hand, question by question", async () => {
    const { user } = startApp("/books/worlds/text");
    await user.click(await screen.findByLabelText(/^By hand, with a chat you already have/));
    await user.click(screen.getByRole("button", { name: "Read the book" }));
    await screen.findByRole("heading", { name: "Question 1 is ready for you" });
    expect(screen.getAllByText("Waiting for your answer")).not.toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Copy the question" }));
    expect(await navigator.clipboard.readText()).toMatch(/^You prepare a book/);
    const field = screen.getByLabelText("Paste the answer here");
    await waitFor(() => expect(field).toHaveFocus());
    await user.paste("I am afraid I cannot do that.");
    await user.click(screen.getByRole("button", { name: "Hand in the answer" }));
    await screen.findByRole("heading", { name: "Question 2 is ready for you" });
    expect(screen.getByText(/The last answer could not be used/)).toBeInTheDocument();
    expect(field).toHaveValue("");
    fireEvent.change(field, { target: { value: '{"characters": []}' } });
    await user.click(screen.getByRole("button", { name: "Hand in the answer" }));
    await screen.findByRole("heading", { name: "Question 3 is ready for you" });
    expect(field).toBeEnabled();
  });

  it("mentions doubts about the chapters next to them", async () => {
    startApp("/books/worlds/text");
    const note = await screen.findByRole("note");
    expect(within(note).getByText(/Perhaps a heading was missed/)).toBeInTheDocument();
  });

  it("asks for the address of your own server where you choose it", async () => {
    const { user, server } = startApp("/books/worlds/text");
    await user.click(await screen.findByLabelText(/^Another server/));
    await user.type(screen.getByLabelText("Address of the server"), "http://localhost:1234/v1");
    await user.click(screen.getByRole("button", { name: "Save address" }));
    await waitFor(() =>
      expect(server.state.config).toMatchObject({
        llm_provider: "openai-compatible",
        llm_base_url: "http://localhost:1234/v1",
      }),
    );
  });

  it("shows what will not be read, with the exact words", async () => {
    const { user } = startApp("/books/canterville/text");
    await user.click(await screen.findByText("Captions of pictures"));
    expect(screen.getByText("[Illustration: MISS VIRGINIA E. OTIS]")).toBeVisible();
  });
});

describe("the cast", () => {
  it("turns an attribute into your choice and finds a voice that fits, without being asked", async () => {
    const { user, server } = startApp("/books/canterville/cast/virginia-otis?why=gender");
    const virginia = await panel("Virginia Otis");
    expect(within(virginia).getByText("“a little girl of fifteen”")).toBeInTheDocument();
    expect(within(virginia).getByText(/^Voice made of Emma/)).toBeInTheDocument();
    await user.click(within(virginia).getByLabelText("Neither"));
    expect(await within(virginia).findByText(/A new voice was chosen/)).toBeInTheDocument();
    expect(within(virginia).getByText("Voice made of Voice 1")).toBeInTheDocument();
    const saved = server.state.character(server.state.project("canterville"), "virginia-otis");
    expect(saved.design.gender).toMatchObject({ value: "neutral", basis: "user", evidence: [] });
  });

  it("keeps an age that was still on its way when the page is left", async () => {
    const { user, server } = startApp("/books/canterville/cast/mrs-umney?why=age");
    const umney = await panel("Mrs. Umney");
    fireEvent.change(within(umney).getByLabelText("Change it to"), { target: { value: "81" } });
    await user.click(screen.getByRole("link", { name: "Library" }));
    await waitFor(() => {
      const saved = server.state.character(server.state.project("canterville"), "mrs-umney");
      expect(saved.design.age).toMatchObject({ value: 81, basis: "user" });
    });
  });

  it("shows age and voice of the stage of life that is open", async () => {
    const { user } = startApp("/books/canterville/cast/mrs-umney?why=age");
    const umney = await panel("Mrs. Umney");
    await user.click(within(umney).getByRole("button", { name: "Let it change during the book" }));
    await within(umney).findByRole("button", { name: "Later", pressed: true });
    const age = () => within(umney).getByLabelText("Change it to");
    fireEvent.change(age(), { target: { value: "85" } });
    fireEvent.pointerUp(age());
    expect(await within(umney).findByText("Voice made of Voice 2")).toBeInTheDocument();
    await user.click(within(umney).getByRole("button", { name: "At first" }));
    expect(age()).toHaveValue("72");
    expect(within(umney).getByText(/^Voice made of Alice/)).toBeInTheDocument();
  });

  it("does not promise a gradual change where voices cannot be mixed", async () => {
    const { user, server } = startApp("/books/canterville/cast/sir-simon");
    server.state.engines = server.state.engines.map((engine) => ({
      ...engine,
      info: {
        ...engine.info,
        capabilities: { ...engine.info.capabilities, voice_blending: false },
      },
    }));
    const simon = await panel("Sir Simon de Canterville");
    await user.click(within(simon).getByRole("button", { name: "Weary" }));
    await user.click(within(simon).getByText("Name, place and manner of this change"));
    expect(await within(simon).findByText(/Kokoro cannot mix its voices/)).toBeInTheDocument();
    expect(within(simon).getByLabelText("Gradually, until here")).toBeDisabled();
  });

  it("merges two entries for the same person", async () => {
    const { user } = startApp("/books/canterville/cast/carved-animals");
    const animals = await panel("The carved animals");
    await user.selectOptions(
      within(animals).getByLabelText("The same person as"),
      "The embroidered huntsmen",
    );
    await user.click(within(animals).getByRole("button", { name: "Merge" }));
    const huntsmen = await panel("The embroidered huntsmen");
    expect(within(huntsmen).getByText(/Also The carved animals/)).toBeInTheDocument();
  });

  it("gives a voice a second stretch of the book", async () => {
    const { user, server } = startApp("/books/canterville/cast/mrs-umney");
    const umney = await panel("Mrs. Umney");
    await user.click(within(umney).getByRole("button", { name: "Let it change during the book" }));
    expect(await within(umney).findByRole("button", { name: "Later" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await waitFor(() => {
      const saved = server.state.character(server.state.project("canterville"), "mrs-umney");
      expect(saved.phases).toHaveLength(1);
    });
  });
});

describe("the script", () => {
  it("steps through uncertain lines and settles them", async () => {
    const { user } = startApp("/books/canterville/script/1");
    expect(await screen.findByText("1 line to check")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next line to check" }));
    await user.click(screen.getByRole("button", { name: "Yes, Mr. Hiram B. Otis" }));
    expect(await screen.findByText("Nothing to check in this chapter")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Go to Chapter V" })).toBeInTheDocument();
  });

  it("can be worked with the keyboard alone", async () => {
    const { user, server } = startApp("/books/canterville/script/1?line=c0-p2-s0");
    const line = await screen.findByRole("button", { name: /We have not cared to live/ });
    line.focus();
    await user.keyboard("{ArrowDown}{ArrowDown}");
    expect(document.activeElement).toHaveTextContent(/^“since my grandaunt/);
    await user.keyboard("{Enter}");
    await waitFor(() => expect(screen.getByLabelText("Who speaks")).toHaveFocus());
    await user.selectOptions(screen.getByLabelText("Who speaks"), "Narrator");
    await waitFor(() => {
      const [script] = server.state.project("canterville").scripts;
      const changed = script?.segments.find((s) => s.id === "c0-p2-s2");
      expect(changed).toMatchObject({ speaker: "narrator", speaker_basis: "user" });
    });
    await user.keyboard("{Escape}");
    expect(screen.queryByLabelText("Who speaks")).not.toBeInTheDocument();
  });

  it("takes a change back when another tab was faster, and shows what is true now", async () => {
    const { user, server } = startApp("/books/canterville/script/1?line=c0-p2-s0");
    const speaker = await screen.findByLabelText("Who speaks");
    const [script] = server.state.project("canterville").scripts;
    const line = script?.segments.find((s) => s.id === "c0-p2-s0");
    if (line) line.speaker = "mrs-umney";
    await user.selectOptions(speaker, "Narrator");
    expect(await screen.findByText(/changed somewhere else in the meantime/)).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByLabelText("Who speaks")).toHaveDisplayValue("Mrs. Umney"),
    );
    // The same change again is based on what is there now, and goes through.
    await user.selectOptions(screen.getByLabelText("Who speaks"), "Narrator");
    await waitFor(() =>
      expect(server.state.project("canterville").scripts[0]?.segments).toContainEqual(
        expect.objectContaining({ id: "c0-p2-s0", speaker: "narrator" }),
      ),
    );
  });
});

describe("sounds and scenes", () => {
  const scriptOf = (server: MockServer) => {
    const [script] = server.state.project("canterville").scripts;
    if (!script) throw new Error("no script");
    return script;
  };

  it("can be added at selected words", async () => {
    const { user, server } = startApp("/books/canterville/script/1");
    const line = await screen.findByRole("button", { name: /^As Canterville Chase is seven/ });
    const words = Array.from(line.querySelectorAll("[data-start]")).find((piece) =>
      piece.textContent.includes("big drops of rain"),
    )?.firstChild;
    if (!words?.textContent) throw new Error("no such words");
    const start = words.textContent.indexOf("rops of rai");
    document.getSelection()?.setBaseAndExtent(words, start, words, start + 11);
    await user.click(await screen.findByRole("button", { name: "Add a sound here" }));
    expect(screen.getByText("“drops of rain”")).toBeInTheDocument();
    await user.type(screen.getByLabelText("What can be heard"), "first drops on leaves");
    await user.click(screen.getByRole("button", { name: "Hear it: first drops on leaves" }));
    expect(
      await screen.findByText(/Wind in beech trees, by A field recordist/),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Add this sound" }));
    await screen.findByRole("button", { name: "Change the sound: first drops on leaves" });
    const { cues } = scriptOf(server);
    const text = server.state.project("canterville").chapters[0]?.chapter.text ?? "";
    const added = cues.find((cue) => cue.basis === "user");
    expect(text.slice(added?.at, added?.until)).toBe("drops of rain");
  });

  it("can be added with the keyboard alone, word by word", async () => {
    const { user, server } = startApp("/books/canterville/script/1?line=c0-p2-s0");
    const line = await screen.findByRole("button", { name: /We have not cared to live/ });
    line.focus();
    await user.keyboard("s");
    const words = within(await screen.findByRole("group", { name: /At which words/ }));
    await user.click(words.getByRole("button", { name: "cared" }));
    await user.click(words.getByRole("button", { name: "live" }));
    expect(words.getByRole("button", { name: "to" })).toHaveAttribute("aria-pressed", "true");
    await user.type(screen.getByLabelText("What can be heard"), "a sigh{Enter}");
    await screen.findByRole("button", { name: "Change the sound: a sigh" });
    const text = server.state.project("canterville").chapters[0]?.chapter.text ?? "";
    const added = scriptOf(server).cues.find((cue) => cue.sound === "a sigh");
    expect(text.slice(added?.at, added?.until)).toBe("cared to live");
  });

  it("can be silenced, changed, removed and put back", async () => {
    const { user, server } = startApp("/books/canterville/script/1");
    const thunder = () => scriptOf(server).cues.find((cue) => cue.sound.includes("thunder"));
    await user.click(
      await screen.findByRole("button", { name: "Change the sound: close thunderclap" }),
    );
    await user.click(screen.getByRole("button", { name: "Silence it" }));
    await waitFor(() => expect(thunder()).toMatchObject({ level: 0, basis: "user" }));
    await user.click(screen.getByRole("button", { name: "As loud as in the whole book" }));
    await waitFor(() => expect(thunder()?.level).toBeNull());
    const field = screen.getByLabelText("What can be heard");
    await user.clear(field);
    await user.type(field, "distant thunder{Enter}");
    await waitFor(() => expect(thunder()?.sound).toBe("distant thunder"));
    await user.click(screen.getByRole("button", { name: "Remove this sound" }));
    await waitFor(() => expect(thunder()).toBeUndefined());
    await user.click(screen.getByRole("button", { name: "Put it back" }));
    await waitFor(() => expect(thunder()?.sound).toBe("distant thunder"));
  });

  it("say so when no recording fits the words", async () => {
    const { user } = startApp("/books/canterville/script/1");
    await user.click(
      await screen.findByRole("button", { name: "Change the sound: close thunderclap" }),
    );
    await user.type(screen.getByLabelText("What can be heard"), " xyz");
    await user.click(screen.getByRole("button", { name: /^Hear it/ }));
    expect(await screen.findByText("No sound fits “close thunderclap xyz”.")).toBeInTheDocument();
  });

  it("give a scene another room and another background", async () => {
    const { user, server } = startApp("/books/canterville/script/1");
    const library = () => scriptOf(server).scenes[2];
    await user.click(await screen.findByRole("button", { name: /^Change the scene: The library/ }));
    await user.selectOptions(screen.getByLabelText("The voices sound as if in"), "A hall");
    await user.click(screen.getByRole("button", { name: "Add a background sound" }));
    await user.type(screen.getByLabelText("Another background sound"), "clock ticking{Enter}");
    await waitFor(() => expect(library()?.ambience).toHaveLength(2));
    expect(library()).toMatchObject({ room: "hall", ambience: [{ basis: "inferred" }, {}] });
    const [first] = screen.getAllByRole("button", { name: "Remove this sound" });
    if (first) await user.click(first);
    await waitFor(() =>
      expect(library()?.ambience.map((bed) => bed.sound)).toEqual(["clock ticking"]),
    );
  });
});

describe("making and hearing the audiobook", () => {
  it("records what is missing and then offers to listen", async () => {
    const { user } = startApp("/books/canterville/make", "shelf", 1);
    await user.click(await screen.findByRole("button", { name: "Record the rest" }));
    expect(await screen.findByRole("region", { name: "Recording" })).toBeInTheDocument();
    expect(
      await screen.findByRole("link", { name: "Listen to it" }, { timeout: 12000 }),
    ).toBeInTheDocument();
  });

  it("can be stopped", async () => {
    const { user } = startApp("/books/canterville/make", "recording", 50);
    await user.click(await screen.findByRole("button", { name: "Stop" }));
    expect(await screen.findByRole("button", { name: "Record the rest" })).toBeInTheDocument();
  });

  it("records a single line again", async () => {
    const { user } = startApp("/books/canterville/listen/1");
    const line = await screen.findByText("“Eleanore” sounded like “Eleanor”.");
    const finding = within(line.closest("li") ?? document.body);
    await user.click(finding.getByRole("button", { name: "Record it again" }));
    expect(await screen.findByText(/Recording this line again/)).toBeInTheDocument();
  });

  it("explains doubtful lines and records the chapter again", async () => {
    const { user } = startApp("/books/canterville/listen/1");
    expect(await screen.findByText(/2 lines need your ear/)).toBeInTheDocument();
    expect(screen.getByText("“Eleanore” sounded like “Eleanor”.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Record this chapter again" }));
    expect(await screen.findByText(/Every word is there/)).toBeInTheDocument();
  });
});

describe("when the server goes away", () => {
  it("says so, and carries on by itself afterwards", async () => {
    const { user, setOnline } = startApp("/books/canterville/text");
    await screen.findByText("Contents");
    setOnline(false);
    await user.click(screen.getByRole("link", { name: /^Cast/ }));
    await user.click(await screen.findByRole("link", { name: "Library" }));
    expect(await screen.findByText("Recitara is not answering.")).toBeInTheDocument();
    setOnline(true);
    await waitFor(
      () => expect(screen.queryByText("Recitara is not answering.")).not.toBeInTheDocument(),
      { timeout: 4000 },
    );
    expect(await screen.findByRole("region", { name: "Carry on" })).toBeInTheDocument();
  });
});

describe("what the listener decides", () => {
  it("settles a remark that is none, and can be taken back", async () => {
    const { user } = startApp("/books/canterville/listen/1");
    expect(await screen.findByText(/2 lines need your ear/)).toBeInTheDocument();
    const [first] = screen.getAllByRole("button", { name: "Sounds fine" });
    if (first) await user.click(first);
    expect(await screen.findByText(/1 line needs your ear/)).toBeInTheDocument();
    expect(await screen.findAllByText(/1 line to hear/)).not.toHaveLength(0);
    expect(screen.queryByText("“Eleanore” sounded like “Eleanor”.")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Undo" }));
    expect(await screen.findByText(/2 lines need your ear/)).toBeInTheDocument();
  });

  it("can be taken home as one download, with the name of the folder", async () => {
    const { user } = startApp("/books/canterville/listen/1", "finished");
    expect(await screen.findByRole("link", { name: "Download everything" })).toHaveAttribute(
      "href",
      "/api/projects/canterville/output.zip",
    );
    await user.click(screen.getByText("Single files, and where they are"));
    await user.click(screen.getByRole("button", { name: "Copy the folder’s name" }));
    expect(await navigator.clipboard.readText()).toMatch(/canterville\/output$/);
  });

  it("writes only what is recorded, because the server refuses an incomplete book", async () => {
    const { user, server } = startApp("/books/canterville/listen/1");
    expect(await screen.findByText(/5 chapters are not recorded yet/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Write MP3 files" }));
    expect(
      await screen.findByRole("heading", { name: "Your audiobook is ready" }),
    ).toBeInTheDocument();
    expect(server.state.project("canterville").output.map((file) => file.chapter)).toEqual([0, 1]);
  });

  it("brings voices from a book in the library", async () => {
    const { user } = startApp("/books/canterville/cast");
    await user.click(await screen.findByRole("button", { name: /^Bring voices from another/ }));
    await user.click(await screen.findByRole("button", { name: /^Middlemarch/ }));
    expect(await screen.findByText(/voices from the other book will be heard/)).toBeInTheDocument();
  });
});

describe("choices made in quick succession", () => {
  it("do not undo each other", async () => {
    const { user, server } = startApp("/books/canterville/make");
    await user.click(await screen.findByLabelText(/^Single reader/));
    await user.click(screen.getByLabelText(/^M4B audiobook/));
    await user.click(screen.getByLabelText(/^Plain/));
    await waitFor(() =>
      expect(server.state.project("canterville").settings).toMatchObject({
        cast_mode: "single_reader",
        reading_style: "plain",
        output: { formats: ["mp3", "m4b"] },
      }),
    );
  });
});
