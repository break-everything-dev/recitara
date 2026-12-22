/**
 * Everything a user can change in a script, each as a small recipe: what to ask the server,
 * how the script looks until it has answered, and what the answer means.
 */

import type {
  ChapterScript,
  NewCue,
  Scene,
  SceneChange,
  Segment,
  SegmentPatch,
  SoundChange,
  SoundCue,
} from "@/api/types";

export interface ScriptChange {
  method: "POST" | "PATCH" | "DELETE";
  /** Address below that of the script. */
  path: string;
  body?: unknown;
  /** The script as it will probably be. */
  expect: (script: ChapterScript) => ChapterScript;
  /** The script with what the server made of the change. */
  settle: (script: ChapterScript, answer: unknown) => ChapterScript;
}

const swap = <T extends { id: string }>(items: readonly T[], changed: T): T[] =>
  items.map((item) => (item.id === changed.id ? changed : item));

const encode = encodeURIComponent;

export function changeLine(segment: Segment, patch: SegmentPatch): ScriptChange {
  const { speaker, delivery } = patch;
  const expected: Segment = {
    ...segment,
    ...(speaker ? { speaker, speaker_basis: "user", speaker_confidence: 1 } : {}),
    ...(delivery ? { delivery: { ...delivery, basis: "user", evidence: [] } } : {}),
  };
  const put = (script: ChapterScript, line: Segment) => ({
    ...script,
    segments: swap(script.segments, line),
  });
  return {
    method: "PATCH",
    path: `/segments/${encode(segment.id)}`,
    body: patch,
    expect: (script) => put(script, expected),
    settle: (script, answer) => put(script, answer as Segment),
  };
}

const putCue = (script: ChapterScript, cue: SoundCue): ChapterScript => ({
  ...script,
  cues: swap(script.cues, cue),
  sounds_edited: true,
});

/** What the user says about a sound needs no evidence, and gets none. */
const decided = { basis: "user", reason: "", evidence: [] } as const;

export function changeCue(cue: SoundCue, change: SoundChange): ScriptChange {
  return {
    method: "PATCH",
    path: `/cues/${encode(cue.id)}`,
    body: change,
    expect: (script) => putCue(script, { ...cue, ...change, ...decided, evidence: [] }),
    settle: (script, answer) => putCue(script, answer as SoundCue),
  };
}

export function removeCue(cue: SoundCue): ScriptChange {
  const without = (script: ChapterScript): ChapterScript => ({
    ...script,
    cues: script.cues.filter(({ id }) => id !== cue.id),
    sounds_edited: true,
  });
  return { method: "DELETE", path: `/cues/${encode(cue.id)}`, expect: without, settle: without };
}

export function addCue(cue: NewCue): ScriptChange {
  return {
    method: "POST",
    path: "/cues",
    body: cue,
    expect: (script) => script,
    settle: (script, answer) => ({
      ...script,
      cues: [...script.cues, answer as SoundCue].toSorted((a, b) => a.at - b.at),
      sounds_edited: true,
    }),
  };
}

export function changeScene(scene: Scene, change: SceneChange): ScriptChange {
  const { ambience, ...place } = change;
  const known = new Map(scene.ambience.map((bed) => [bed.sound, bed]));
  const expected: Scene = {
    ...scene,
    ...place,
    ...(ambience && {
      ambience: ambience.map(({ sound, level = null }) => {
        const bed = known.get(sound);
        const same = bed?.level === level;
        return bed && same ? bed : { sound, level, ...decided, evidence: [] };
      }),
    }),
  };
  const put = (script: ChapterScript, changed: Scene): ChapterScript => ({
    ...script,
    scenes: swap(script.scenes, changed),
    sounds_edited: true,
  });
  return {
    method: "PATCH",
    path: `/scenes/${encode(scene.id)}`,
    body: change,
    expect: (script) => put(script, expected),
    settle: (script, answer) => put(script, answer as Scene),
  };
}
