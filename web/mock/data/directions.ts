/** Who speaks each quotation of the excerpts, in order, and what is heard around them. */

import type { Basis, Delivery, Scene } from "../../src/api/types";

export interface Line {
  speaker: string;
  basis?: Basis;
  confidence?: number;
  delivery?: Partial<Delivery>;
  /** Words in the text that justify the delivery. */
  said?: string[];
}

interface CueDirection {
  mention: string;
  sound: string;
  reason: string;
}

export interface ChapterDirections {
  lines: (Line | null)[];
  scenes: Scene[];
  cues: CueDirection[];
}

const by =
  (speaker: string) =>
  (delivery?: Partial<Delivery>, said?: string[]): Line => ({
    speaker,
    ...(delivery ? { delivery: { basis: said ? "documented" : "inferred", ...delivery } } : {}),
    ...(said ? { said } : {}),
  });

/** A line whose speaker the scan was not sure about. */
const unsure = (line: Line, confidence: number): Line => ({
  ...line,
  basis: "inferred",
  confidence,
});

const lordC = by("lord-canterville");
const otis = by("hiram-otis");
const mrsOtis = by("lucretia-otis");
const umney = by("mrs-umney");
const washington = by("washington-otis");
const ghost = by("sir-simon");
const virginia = by("virginia-otis");
const duke = by("duke-of-cheshire");
const twins = by("the-twins");
const huntsmen = by("tapestry-huntsmen");
const carvings = by("carved-animals");
/** Quotation marks around a title or an expression: nobody is speaking. */
const title = null;

const inferredFrom = (reason: string) => ({ basis: "inferred" as const, reason, evidence: [] });

export const DIRECTIONS: ChapterDirections[] = [
  {
    lines: [
      lordC({ emotion: "solemn" }),
      lordC({ emotion: "solemn" }),
      otis({ emotion: "amused" }),
      otis({ emotion: "amused" }),
      lordC({ emotion: "amused" }, ["said Lord Canterville, smiling"]),
      lordC({ emotion: "amused" }),
      unsure(otis({ emotion: "sarcastic" }), 0.55),
      lordC(),
      lordC({ emotion: "solemn" }),
      title,
      umney({ loudness: "soft" }, ["said in a quaint, old-fashioned manner"]),
      mrsOtis(),
      umney({ loudness: "soft", emotion: "solemn" }, [
        "replied the old housekeeper in a low voice",
      ]),
      umney({ loudness: "soft", emotion: "solemn", pace: 0.85 }),
      mrsOtis({ emotion: "disgusted", loudness: "loud" }, ['"How horrid!" cried Mrs. Otis']),
      mrsOtis({ emotion: "disgusted" }),
      umney({ loudness: "soft", emotion: "solemn", pace: 0.85 }, [
        "answered in the same low, mysterious voice",
      ]),
      washington({ emotion: "amused", loudness: "loud" }, ["cried Washington Otis"]),
      washington(),
      washington({ emotion: "happy", intensity: 0.8 }, ["he exclaimed, triumphantly"]),
      otis({ emotion: "neutral" }, ["said the American Minister, calmly"]),
      otis(),
      mrsOtis({ emotion: "surprised", loudness: "loud" }, ['"My dear Hiram," cried Mrs. Otis']),
      mrsOtis(),
      otis({ emotion: "sarcastic" }),
      otis({ emotion: "sarcastic" }),
      umney({ emotion: "afraid", vocalisations: ["trembling"] }, ["she was extremely upset"]),
      umney({ emotion: "afraid", vocalisations: ["trembling"] }),
    ],
    scenes: [
      {
        id: "c0-scene0",
        first_paragraph: 1,
        last_paragraph: 7,
        setting: "A conversation about buying Canterville Chase",
        mood: "polite, dry",
        room: "large_room",
        ambience: [
          {
            sound: "quiet study, mantel clock",
            level: null,
            ...inferredFrom("Two gentlemen discussing terms, most likely in a study or an office."),
          },
        ],
      },
      {
        id: "c0-scene1",
        first_paragraph: 8,
        last_paragraph: 8,
        setting: "The drive from Ascot through the pinewoods",
        mood: "carefree, then uneasy",
        room: "outdoors",
        ambience: [
          {
            sound: "summer pinewood, carriage wheels",
            level: null,
            basis: "documented",
            reason: "A July evening drive by waggonette, with pinewoods and birds.",
            evidence: [],
          },
        ],
      },
      {
        id: "c0-scene2",
        first_paragraph: 9,
        last_paragraph: 19,
        setting: "The library of Canterville Chase",
        mood: "sombre, comic",
        room: "large_room",
        ambience: [
          {
            sound: "rain on tall windows, low fire",
            level: null,
            ...inferredFrom("Rain began as they arrived, and they sit by the fireplace."),
          },
        ],
      },
    ],
    cues: [
      {
        mention: "wood-pigeon brooding over its own sweet voice",
        sound: "wood pigeon cooing",
        reason: "The travellers hear it from the carriage.",
      },
      {
        mention: "a great flight of rooks",
        sound: "rooks passing overhead, wings only",
        reason: "The rooks pass silently, so only wings are heard.",
      },
      {
        mention: "a fearful peal of thunder",
        sound: "close thunderclap",
        reason: "The thunder makes them all start to their feet.",
      },
    ],
  },
  {
    lines: [
      washington(),
      washington({ emotion: "amused" }),
      otis({ emotion: "neutral" }),
      otis({ pace: 0.95 }),
      title,
      title,
    ],
    scenes: [
      {
        id: "c1-scene0",
        first_paragraph: 1,
        last_paragraph: 2,
        setting: "Canterville Chase after the storm",
        mood: "curious",
        room: "large_room",
        ambience: [],
      },
      {
        id: "c1-scene1",
        first_paragraph: 3,
        last_paragraph: 5,
        setting: "The corridor at one in the morning",
        mood: "eerie",
        room: "hall",
        ambience: [
          {
            sound: "old house at night, faint draught",
            level: null,
            ...inferredFrom("An unlit corridor in a Tudor house, long after midnight."),
          },
        ],
      },
    ],
    cues: [
      {
        mention: "It sounded like the clank of metal",
        sound: "heavy chains dragged on wood",
        reason: "Mr. Otis is woken by it.",
      },
      {
        mention: "the sound of footsteps",
        sound: "slow footsteps in a corridor",
        reason: "Heard together with the chains.",
      },
      {
        mention: "dashing the bottle violently upon the polished floor",
        sound: "glass bottle shattering",
        reason: "The ghost throws the lubricator down.",
      },
    ],
  },
  {
    lines: [
      otis({ emotion: "solemn" }),
      otis({ emotion: "solemn" }),
      otis(),
      otis(),
      mrsOtis({ emotion: "tender" }),
      mrsOtis({ emotion: "tender" }),
    ],
    scenes: [
      {
        id: "c2-scene0",
        first_paragraph: 1,
        last_paragraph: 2,
        setting: "Breakfast",
        mood: "good-humoured",
        room: "large_room",
        ambience: [
          {
            sound: "breakfast table, china",
            level: null,
            ...inferredFrom("The family meets at breakfast."),
          },
        ],
      },
      {
        id: "c2-scene1",
        first_paragraph: 3,
        last_paragraph: 3,
        setting: "The great hall, Sunday night",
        mood: "farcical",
        room: "hall",
        ambience: [],
      },
    ],
    cues: [
      {
        mention: "a fearful crash in the hall",
        sound: "suit of armour falling on stone",
        reason: "The crash wakes the family.",
      },
    ],
  },
  { lines: [title, title], scenes: [], cues: [] },
  {
    lines: [
      virginia({ emotion: "tender" }),
      virginia({ emotion: "tender" }),
      ghost({ emotion: "surprised" }, ["looking round in astonishment"]),
      ghost(),
      unsure(virginia({ emotion: "solemn" }), 0.58),
      ghost({ emotion: "disgusted" }, ["said the Ghost, petulantly"]),
      ghost({ emotion: "disgusted" }),
      virginia({ emotion: "solemn" }, ["a sweet puritan gravity"]),
      unsure(ghost({ emotion: "sarcastic" }), 0.57),
      unsure(virginia({ emotion: "surprised" }), 0.52),
      unsure(ghost({ emotion: "sad" }), 0.56),
      virginia({ emotion: "angry", loudness: "loud", intensity: 0.8 }, [
        "cried Virginia, stamping her foot",
      ]),
      virginia({ emotion: "angry", intensity: 0.7 }),
      ghost({ loudness: "soft" }, ["said the Ghost, rather meekly"]),
      ghost(),
      unsure(virginia({ emotion: "sarcastic" }), 0.54),
      unsure(ghost({ emotion: "sad" }), 0.48),
      virginia({ emotion: "sarcastic" }, ["said Virginia, satirically"]),
      ghost({ emotion: "angry" }),
      ghost({ emotion: "sarcastic" }),
      unsure(virginia({ emotion: "angry" }), 0.51),
      ghost({ emotion: "pleading", intensity: 0.8 }, ["I am so lonely and so unhappy"]),
      ghost({ emotion: "pleading", vocalisations: ["trembling"] }),
      unsure(virginia({ emotion: "amused" }), 0.57),
      ghost({ emotion: "sad", pace: 0.85 }, ["he said sadly"]),
      ghost({ emotion: "sad", pace: 0.8 }),
      virginia({ emotion: "tender", loudness: "soft" }, ["she murmured"]),
      virginia({ emotion: "tender", loudness: "soft" }),
      ghost({ loudness: "soft", emotion: "tender", pace: 0.8 }, ["in a low, dreamy voice"]),
      ghost({ loudness: "soft", emotion: "tender", pace: 0.8 }),
      virginia({ loudness: "whisper", emotion: "afraid" }, ["she whispered"]),
      unsure(ghost({ emotion: "solemn", pace: 0.8 }), 0.59),
      ghost({ emotion: "solemn", loudness: "soft", vocalisations: ["sighing"] }, [
        "his voice sounded like the sighing of the wind",
      ]),
      virginia({ emotion: "surprised" }, ["cried the little girl, looking up"]),
      virginia(),
      virginia({ emotion: "solemn", pace: 0.9 }),
      virginia(),
      ghost({ emotion: "sad" }, ["he said, sadly"]),
      ghost({ emotion: "pleading", pace: 0.85 }),
      virginia({ emotion: "solemn" }, ["she said firmly"]),
      virginia({ emotion: "solemn" }),
      huntsmen({ loudness: "soft", emotion: "afraid" }),
      huntsmen({ loudness: "soft", emotion: "afraid" }),
      unsure(carvings({ loudness: "whisper", emotion: "tense" }), 0.5),
      ghost({ emotion: "tense", pace: 1.2, loudness: "loud" }, ['"Quick, quick," cried the Ghost']),
      ghost({ emotion: "tense", pace: 1.2 }),
    ],
    scenes: [
      {
        id: "c4-scene0",
        first_paragraph: 1,
        last_paragraph: 25,
        setting: "The Tapestry Chamber, late autumn",
        mood: "melancholy, tender",
        room: "large_room",
        ambience: [
          {
            sound: "autumn wind in an avenue of trees, heard from indoors",
            level: null,
            basis: "documented",
            reason: "He watches the leaves from the window.",
            evidence: [],
          },
        ],
      },
      {
        id: "c4-scene1",
        first_paragraph: 26,
        last_paragraph: 34,
        setting: "The Tapestry Chamber, the prophecy",
        mood: "eerie, solemn",
        room: "hall",
        ambience: [
          {
            sound: "low, hollow wind",
            level: 0.08,
            ...inferredFrom(
              "The mood turns uncanny; the text later says a bitter cold wind swept round them.",
            ),
          },
        ],
      },
    ],
    cues: [
      {
        mention: "the red leaves dancing madly down the long avenue",
        sound: "dry leaves swept by wind",
        reason: "The bed of autumn wind swells here, then settles.",
      },
      {
        mention: "They blew their tasselled horns",
        sound: "tiny hunting horns, far away",
        reason: "The embroidered huntsmen come to life.",
      },
      {
        mention: "A bitter cold wind swept round them",
        sound: "gust of icy wind",
        reason: "The wall opens on a cavern.",
      },
    ],
  },
  {
    lines: [
      otis({ emotion: "angry", loudness: "loud" }, ["said Mr. Otis, rather angrily"]),
      otis({ emotion: "angry" }),
      twins({ emotion: "happy", loudness: "shout" }, ["shrieked the twins"]),
      mrsOtis({ emotion: "tender", loudness: "soft" }, ["murmured Mrs. Otis"]),
      virginia({ loudness: "soft" }, ['"Papa," said Virginia, quietly']),
      virginia({ emotion: "solemn" }),
      twins({ emotion: "surprised", loudness: "loud" }, ["suddenly exclaimed one of the twins"]),
      twins({ emotion: "surprised" }),
      virginia({ emotion: "solemn" }, ["said Virginia, gravely"]),
      duke({ emotion: "tender", loudness: "loud" }, ["cried the young Duke"]),
    ],
    scenes: [],
    cues: [],
  },
  {
    lines: [
      duke({ emotion: "tender" }),
      unsure(virginia({ emotion: "tender" }), 0.58),
      duke({ emotion: "amused" }, ["he answered, smiling"]),
      duke(),
      virginia({ emotion: "solemn" }, ["said Virginia, gravely"]),
      duke(),
      virginia({ emotion: "pleading" }),
      unsure(duke({ emotion: "tender" }), 0.56),
      virginia({ emotion: "tender" }),
      unsure(duke({ emotion: "amused" }), 0.55),
    ],
    scenes: [
      {
        id: "c6-scene0",
        first_paragraph: 1,
        last_paragraph: 1,
        setting: "The funeral, eleven at night",
        mood: "stately",
        room: "outdoors",
        ambience: [
          {
            sound: "slow horses on gravel, torches",
            level: null,
            basis: "documented",
            reason: "Eight black horses and servants with lighted torches.",
            evidence: [],
          },
        ],
      },
      {
        id: "c6-scene1",
        first_paragraph: 2,
        last_paragraph: 13,
        setting: "The ruined chancel of the old abbey",
        mood: "tender",
        room: "outdoors",
        ambience: [],
      },
    ],
    cues: [
      {
        mention: "a nightingale began to sing",
        sound: "nightingale",
        reason: "It answers the ghost's description of the Garden of Death.",
      },
    ],
  },
];
