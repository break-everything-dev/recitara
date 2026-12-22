/** The cast of The Canterville Ghost, with the kind of evidence a scan produces. */

import type {
  Attributed,
  Cast,
  Character,
  CharacterRole,
  EngineVoice,
  Evidence,
  Gender,
  Timbre,
  Trait,
  VoiceDesign,
} from "../../src/api/types";
import { quoteFrom, scripts } from "./text";

const documented = <T>(value: T, ...evidence: Evidence[]): Attributed<T> => ({
  value,
  basis: "documented",
  confidence: 0.95,
  reason: "",
  evidence,
});

const inferred = <T>(value: T, reason: string, confidence = 0.65): Attributed<T> => ({
  value,
  basis: "inferred",
  confidence,
  reason,
  evidence: [],
});

const unstated = <T>(value: T): Attributed<T> => ({
  value,
  basis: "default",
  confidence: 0.5,
  reason: "",
  evidence: [],
});

export function neutralDesign(changes: Partial<VoiceDesign> = {}): VoiceDesign {
  return {
    gender: unstated<Gender>("neutral"),
    age: unstated(35),
    pitch: unstated(0),
    pace: unstated(1),
    energy: unstated(0.5),
    timbre: unstated<Timbre[]>([]),
    accent: unstated(""),
    description: "",
    ...changes,
  };
}

export const engineVoice = (label: string): EngineVoice => ({
  engine: "kokoro",
  params: {},
  label,
  shaping: {
    pitch_semitones: 0,
    formant_semitones: 0,
    tempo: 1,
    roughness: 0,
    breathiness: 0,
    tremor: 0,
  },
});

interface Entry {
  id: string;
  name: string;
  aliases?: string[];
  role: CharacterRole;
  summary: string;
  design: VoiceDesign;
  voice: string;
  traits?: Trait[];
  changes?: Partial<Character>;
}

function character({ id, voice, changes, aliases = [], traits = [], ...rest }: Entry): Character {
  const lines = scripts.flatMap((s) => s.segments).filter((s) => s.speaker === id).length;
  return {
    id,
    aliases,
    traits,
    voices: { kokoro: engineVoice(voice) },
    phases: [],
    phases_edited: false,
    reuse_voice: true,
    voice_locked: false,
    line_count: lines,
    ...rest,
    ...changes,
  };
}

const ghostDesign = neutralDesign({
  gender: documented<Gender>("male", quoteFrom(1, "an old man of terrible aspect")),
  age: inferred(
    78,
    "He died an old man and has haunted the house for three hundred years. A voice near 80 is as old as a voice can credibly sound.",
  ),
  pitch: inferred(-0.6, "Hollow groans and churchyard laughter call for a low voice."),
  pace: inferred(0.85, "He is formal, weary and fond of his own performances."),
  energy: inferred(0.6, "Theatrical when he haunts, spent when he rests."),
  timbre: documented<Timbre[]>(["hollow", "creaky"], quoteFrom(1, "uttering hollow groans")),
  accent: inferred("en-GB", "An English nobleman of an old family.", 0.8),
  description: "An ancient English nobleman, hollow and grand, with a tremor under the grandeur.",
});

const characters: Character[] = [
  character({
    id: "narrator",
    name: "Narrator",
    role: "narrator",
    summary: "Tells the story from outside it, amused by everyone and fond of most of them.",
    voice: "George 80 % + Fable 20 %",
    design: neutralDesign({
      gender: inferred<Gender>(
        "male",
        "The narrator is not named. A man's voice was chosen to suit the author.",
        0.4,
      ),
      age: inferred(48, "Dry, worldly asides suggest someone of experience."),
      pitch: inferred(-0.2, "A calm, slightly low voice is easy to follow for hours."),
      pace: inferred(0.97, "Long, balanced sentences need a little room."),
      energy: inferred(0.45, "Irony works best when it is underplayed."),
      timbre: inferred<Timbre[]>(["warm", "smooth"], "Comfortable for a long listen."),
      accent: inferred("en-GB", "British spelling and an English setting.", 0.75),
      description: "A dry, warm Englishman who finds all of this quietly funny.",
    }),
    traits: [
      {
        attribute: "manner",
        detail: documented("ironic asides", quoteFrom(0, "except, of course, language")),
      },
    ],
  }),
  character({
    id: "sir-simon",
    name: "Sir Simon de Canterville",
    aliases: ["The Canterville Ghost", "the Ghost"],
    role: "main",
    summary:
      "Has haunted the Chase since 1584. Proud of his craft, insulted by the Otis family, and very tired.",
    voice: "Lewis 65 % + Daniel 35 %, lowered",
    design: ghostDesign,
    traits: [
      {
        attribute: "way of speaking",
        detail: documented("low and dreamy when he is sad", quoteFrom(4, "in a low, dreamy voice")),
      },
      {
        attribute: "way of speaking",
        detail: documented(
          "like wind",
          quoteFrom(4, "his voice sounded like the sighing of the wind"),
        ),
      },
      {
        attribute: "temper",
        detail: inferred(
          "theatrical and easily offended",
          "He thinks of his hauntings as performances.",
        ),
      },
    ],
    changes: {
      phases: [
        {
          label: "Terrible",
          chapter: 0,
          paragraph: 0,
          glide: false,
          design: ghostDesign,
          voices: {},
        },
        {
          label: "Weary",
          chapter: 4,
          paragraph: 1,
          glide: true,
          design: {
            ...ghostDesign,
            pace: documented(0.75, quoteFrom(4, "I am so tired")),
            energy: documented(
              0.2,
              quoteFrom(4, "his whole attitude was one of extreme depression"),
            ),
            timbre: documented<Timbre[]>(
              ["hollow", "breathy"],
              quoteFrom(4, "in a low, dreamy voice"),
            ),
          },
          voices: {},
        },
      ],
    },
  }),
  character({
    id: "virginia-otis",
    name: "Virginia Otis",
    aliases: ["Miss Virginia E. Otis", "the Duchess of Cheshire"],
    role: "main",
    summary: "The Otis daughter: brave, direct, and the only one who is sorry for the ghost.",
    voice: "Emma 60 % + Lily 40 %, raised",
    design: neutralDesign({
      gender: documented<Gender>("female", quoteFrom(0, "a little girl of fifteen")),
      age: documented(15, quoteFrom(0, "a little girl of fifteen")),
      pitch: inferred(0.3, "Fifteen, and lively."),
      pace: inferred(1.05, "Speaks her mind without hesitating."),
      energy: inferred(0.65, "Rides, races and stamps her foot."),
      timbre: inferred<Timbre[]>(["bright", "soft"], "Gentle, but clear enough to scold a ghost."),
      accent: documented("en-US", quoteFrom(0, "Many American ladies")),
      description: "A bright, frank American girl of fifteen with a streak of gravity.",
    }),
    traits: [
      {
        attribute: "manner",
        detail: documented("grave at times", quoteFrom(4, "a sweet puritan gravity")),
      },
    ],
  }),
  character({
    id: "hiram-otis",
    name: "Mr. Hiram B. Otis",
    aliases: ["the American Minister", "the United States Minister"],
    role: "main",
    summary: "Practical, unshakeable, and sure that anything can be fixed with the right product.",
    voice: "Michael 100 %",
    design: neutralDesign({
      gender: documented<Gender>("male", quoteFrom(0, "Mr. Hiram B. Otis, the American Minister")),
      age: inferred(52, "A minister with a grown son."),
      pitch: inferred(-0.25, "Authority without drama."),
      pace: inferred(0.95, "Calm even in a thunderstorm."),
      energy: inferred(0.5, "Never raises his voice at the ghost."),
      timbre: inferred<Timbre[]>(["warm", "crisp"], "A practised public speaker."),
      accent: documented("en-US", quoteFrom(0, "the American Minister")),
      description: "A level-headed American diplomat in his fifties, genial and literal.",
    }),
  }),
  character({
    id: "lucretia-otis",
    name: "Mrs. Lucretia Otis",
    aliases: ["Miss Lucretia R. Tappan"],
    role: "supporting",
    summary: "A celebrated New York beauty who treats the ghost's groans as indigestion.",
    voice: "Sarah 70 % + Bella 30 %",
    design: neutralDesign({
      gender: documented<Gender>("female", quoteFrom(0, "a very handsome, middle-aged woman")),
      age: documented(45, quoteFrom(0, "a very handsome, middle-aged woman")),
      energy: documented(0.75, quoteFrom(0, "a really wonderful amount of animal spirits")),
      timbre: inferred<Timbre[]>(["bright", "warm"], "Sociable and self-assured."),
      accent: documented("en-US", quoteFrom(0, "a celebrated New York belle")),
    }),
  }),
  character({
    id: "mrs-umney",
    name: "Mrs. Umney",
    aliases: ["the old housekeeper"],
    role: "supporting",
    summary: "The housekeeper, who has been frightened by the ghost for more than fifty years.",
    voice: "Alice 100 %, aged",
    design: neutralDesign({
      gender: documented<Gender>(
        "female",
        quoteFrom(0, "an old woman, neatly dressed in black silk"),
      ),
      age: documented(72, quoteFrom(0, "an old woman, neatly dressed in black silk")),
      pitch: documented(-0.3, quoteFrom(0, "the same low, mysterious voice")),
      pace: inferred(0.85, "Lingers over the story of the murder."),
      timbre: documented<Timbre[]>(["dark", "creaky"], quoteFrom(0, "low, mysterious voice")),
      accent: inferred("en-GB (rural)", "In service in the country all her life."),
    }),
    traits: [
      {
        attribute: "way of speaking",
        detail: documented("old-fashioned", quoteFrom(0, "in a quaint, old-fashioned manner")),
      },
    ],
  }),
  character({
    id: "lord-canterville",
    name: "Lord Canterville",
    role: "supporting",
    summary: "Sells the house, and says plainly what comes with it.",
    voice: "Daniel 100 %",
    design: neutralDesign({
      gender: documented<Gender>("male", quoteFrom(0, "a man of the most punctilious honour")),
      age: inferred(62, "Pulls at a grey moustache, and speaks of his grandaunt."),
      pace: inferred(0.92, "Courteous and unhurried."),
      timbre: inferred<Timbre[]>(["smooth", "dark"], "Old family, good manners."),
      accent: inferred("en-GB", "An English peer.", 0.9),
    }),
    changes: { voice_locked: true },
  }),
  character({
    id: "washington-otis",
    name: "Washington Otis",
    role: "supporting",
    summary: "The eldest son, armed with Pinkerton's Champion Stain Remover.",
    voice: "Adam 60 % + Puck 40 %",
    design: neutralDesign({
      gender: documented<Gender>(
        "male",
        quoteFrom(0, "fair-haired, rather good-looking young man"),
      ),
      age: inferred(24, "Has led the dancing at Newport for three seasons."),
      pitch: inferred(0.15, "A young man's voice."),
      pace: inferred(1.1, "Quick and sure of himself."),
      energy: { ...unstated(0.8), basis: "user" },
      timbre: inferred<Timbre[]>(["bright"], "Cheerful in every line."),
      accent: documented("en-US", quoteFrom(0, "for American diplomacy")),
    }),
  }),
  character({
    id: "duke-of-cheshire",
    name: "Cecil, Duke of Cheshire",
    aliases: ["the little Duke"],
    role: "supporting",
    summary: "In love with Virginia, first at Eton and then for good.",
    voice: "Fable 100 %, raised",
    design: neutralDesign({
      gender: documented<Gender>("male", quoteFrom(5, "the young Duke")),
      age: inferred(17, "Was sent back to Eton after proposing."),
      pitch: inferred(0.25, "Barely grown up."),
      energy: inferred(0.7, "Impulsive."),
      accent: inferred("en-GB", "An English duke at Eton.", 0.9),
    }),
  }),
  character({
    id: "the-twins",
    name: "The twins",
    aliases: ["The Star and Stripes"],
    role: "group",
    summary: "Two boys with pea-shooters. They speak together.",
    voice: "Two voices together",
    design: neutralDesign({
      gender: documented<Gender>("male", quoteFrom(0, "They were delightful boys")),
      age: inferred(11, "Younger than Virginia, old enough for Eton."),
      pitch: inferred(0.5, "Children."),
      pace: inferred(1.15, "They shriek and caper."),
      energy: inferred(0.9, "They shriek and caper."),
      timbre: inferred<Timbre[]>(["shrill"], "They shriek and caper."),
      accent: inferred("en-US", "Raised in New York.", 0.8),
    }),
  }),
  character({
    id: "tapestry-huntsmen",
    name: "The embroidered huntsmen",
    role: "group",
    summary: "Little figures on the tapestry who warn Virginia.",
    voice: "Three voices together, small",
    design: neutralDesign({ timbre: inferred<Timbre[]>(["thin"], "They are a few inches high.") }),
    changes: { reuse_voice: false },
  }),
  character({
    id: "carved-animals",
    name: "The carved animals",
    role: "group",
    summary: "Goggle-eyed creatures on the chimneypiece.",
    voice: "Two voices together, rough",
    design: neutralDesign({
      timbre: inferred<Timbre[]>(["gravelly"], "Horrible animals with lizard tails."),
    }),
    changes: { reuse_voice: false },
  }),
];

export const cantervilleCast: Cast = {
  schema_version: 1,
  title: "The Canterville Ghost",
  series: "",
  characters,
  narrator_is: null,
};
