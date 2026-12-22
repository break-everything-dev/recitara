import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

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

  it("shows what will not be read, with the exact words", async () => {
    const { user } = startApp("/books/canterville/text");
    await user.click(await screen.findByText("Captions of pictures"));
    expect(screen.getByText("[Illustration: MISS VIRGINIA E. OTIS]")).toBeVisible();
  });
});

describe("the cast", () => {
  it("turns an attribute into your choice and asks for a voice that fits", async () => {
    const { user, server } = startApp("/books/canterville/cast/virginia-otis?why=gender");
    const virginia = await panel("Virginia Otis");
    expect(within(virginia).getByText("“a little girl of fifteen”")).toBeInTheDocument();
    await user.click(within(virginia).getByLabelText("Neither"));
    await user.click(
      await within(virginia).findByRole("button", { name: "Find the voice and play it" }),
    );
    expect(
      await within(virginia).findByRole("button", { name: "Try another voice" }),
    ).toBeVisible();
    const saved = server.state.character(server.state.project("canterville"), "virginia-otis");
    expect(saved.design.gender).toMatchObject({ value: "neutral", basis: "user", evidence: [] });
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

  it("takes a change back when the server refuses it", async () => {
    const { user, server } = startApp("/books/canterville/script/1?line=c0-p2-s0");
    const speaker = await screen.findByLabelText("Who speaks");
    server.state.project("canterville").scripts.splice(0, 1);
    await user.selectOptions(speaker, "Narrator");
    expect(await screen.findByText("This line is not in the script any more.")).toBeInTheDocument();
    expect(screen.getByLabelText("Who speaks")).toHaveDisplayValue("Lord Canterville");
  });
});

describe("making and hearing the audiobook", () => {
  it("records what is missing and then offers to listen", async () => {
    const { user } = startApp("/books/canterville/make", "shelf", 1);
    await user.click(await screen.findByRole("button", { name: "Record the rest" }));
    expect(await screen.findByRole("region", { name: "Recording" })).toBeInTheDocument();
    expect(
      await screen.findByRole("link", { name: "Listen to it" }, { timeout: 4000 }),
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
