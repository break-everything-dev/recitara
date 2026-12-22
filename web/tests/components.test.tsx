import { QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { createQueryClient } from "@/api/queryClient";
import type { Job } from "@/api/types";
import { playback } from "@/audio/playback";
import { EvidenceNote, Marked } from "@/components/Basis";
import { JobStatus } from "@/components/JobStatus";
import { PlayButton } from "@/components/PlayButton";
import { PatternField } from "@/features/newbook/PatternField";
import { quoteFrom } from "@mock/data/text";

import { job } from "./builders";

describe("where something comes from", () => {
  it("is said in words, not only by the kind of underline", () => {
    render(<Marked basis="documented">about 15</Marked>);
    expect(screen.getByText("(from the book)")).toBeInTheDocument();
  });

  it("shows the quotation and its place", () => {
    const evidence = [quoteFrom(0, "a little girl of fifteen")];
    render(
      <EvidenceNote
        known={{ basis: "documented", reason: "", evidence }}
        place={(found) => `line ${found.source.line}`}
      />,
    );
    expect(screen.getByText("“a little girl of fifteen”")).toBeInTheDocument();
    expect(screen.getByText("line 154")).toBeInTheDocument();
  });

  it("gives the reason when the book does not say it outright", () => {
    render(
      <EvidenceNote
        known={{ basis: "inferred", reason: "He has a grown son.", evidence: [] }}
        place={() => ""}
      />,
    );
    expect(screen.getByText("He has a grown son.")).toBeInTheDocument();
  });
});

describe("the pattern field", () => {
  function Field({ text }: { text: string }) {
    const [value, setValue] = useState("");
    return <PatternField value={value} onChange={setValue} text={text} />;
  }

  it("shows what a pattern finds while you type, and helps with mistakes", async () => {
    const user = userEvent.setup();
    render(<Field text={"I\n\nText.\n\nII\n\nMore."} />);
    const field = screen.getByLabelText("Chapters begin with");
    await user.type(field, "^(I");
    expect(await screen.findByRole("alert")).toHaveTextContent("not complete yet");
    await user.type(field, "+)$");
    expect(await screen.findByText("Finds 2 chapters in this file")).toBeInTheDocument();
    expect(screen.getByText("line 5")).toBeInTheDocument();
  });

  it("is honest when only the server can read the file", async () => {
    const user = userEvent.setup();
    render(<Field text="" />);
    await user.type(screen.getByLabelText("Chapters begin with"), "^Letter");
    expect(await screen.findByText(/after the book has been added/)).toBeInTheDocument();
  });
});

describe("a running job", () => {
  const show = (changes: Partial<Job>) => (
    <QueryClientProvider client={createQueryClient()}>
      <JobStatus job={job(changes)} />
    </QueryClientProvider>
  );

  it("tells a screen reader every ten per cent, not every step", () => {
    const { rerender } = render(show({ done: 41 }));
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "41");
    expect(screen.getByText("Recording, 40 per cent")).toBeInTheDocument();
    rerender(show({ done: 49 }));
    expect(screen.getByText("Recording, 40 per cent")).toBeInTheDocument();
  });

  it("shows no number while it waits for its turn", () => {
    render(show({ state: "queued" }));
    expect(screen.getByRole("progressbar")).not.toHaveAttribute("aria-valuenow");
    expect(screen.getAllByText("Waiting for another job to finish")).not.toHaveLength(0);
  });

  it("explains itself when it fails", () => {
    render(show({ state: "failed", error: "The disk is full." }));
    expect(screen.getByRole("alert")).toHaveTextContent("The disk is full.");
  });
});

describe("playing", () => {
  it("lets one sound be heard at a time", async () => {
    const user = userEvent.setup();
    render(
      <>
        <PlayButton track={{ id: "a", source: "/a.wav" }} what="the first" />
        <PlayButton track={{ id: "b", source: "/b.wav" }} what="the second" />
      </>,
    );
    await user.click(screen.getByRole("button", { name: "Play the first" }));
    expect(screen.getByRole("button", { name: "Pause the first" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Play the second" }));
    expect(screen.getByRole("button", { name: "Pause the second" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Play the first" })).toBeInTheDocument();
    act(() => playback.stop());
  });

  it("says why there is nothing to hear", async () => {
    const user = userEvent.setup();
    const source = () => Promise.reject(new Error("The speech engine is not installed."));
    render(<PlayButton track={{ id: "c", source }} what="the voice" />);
    await user.click(screen.getByRole("button", { name: "Play the voice" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "The speech engine is not installed.",
    );
  });
});
