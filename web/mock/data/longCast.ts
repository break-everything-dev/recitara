/** A cast of more than forty, to see whether the interface copes. Names from Middlemarch. */

import type { Cast, Character, CharacterRole } from "../../src/api/types";
import { neutralDesign } from "./cast";

const NAMES: [string, CharacterRole, "female" | "male", number, number][] = [
  ["Dorothea Brooke", "main", "female", 19, 812],
  ["Tertius Lydgate", "main", "male", 27, 764],
  ["Rosamond Vincy", "main", "female", 22, 455],
  ["Will Ladislaw", "main", "male", 25, 431],
  ["Fred Vincy", "main", "male", 23, 402],
  ["Mary Garth", "main", "female", 22, 318],
  ["Nicholas Bulstrode, banker, of The Shrubs near Middlemarch", "main", "male", 60, 296],
  ["Mr. Brooke", "supporting", "male", 60, 280],
  ["Celia Brooke", "supporting", "female", 18, 241],
  ["Caleb Garth", "supporting", "male", 55, 230],
  ["The Reverend Edward Casaubon", "supporting", "male", 48, 204],
  ["Mrs. Cadwallader", "supporting", "female", 50, 188],
  ["Sir James Chettam", "supporting", "male", 30, 175],
  ["Camden Farebrother", "supporting", "male", 40, 171],
  ["Mrs. Vincy", "supporting", "female", 45, 150],
  ["Mr. Vincy", "supporting", "male", 52, 142],
  ["Peter Featherstone", "supporting", "male", 74, 131],
  ["Susan Garth", "supporting", "female", 46, 122],
  ["John Raffles", "supporting", "male", 60, 118],
  ["Harriet Bulstrode", "supporting", "female", 50, 86],
  ["Mr. Hawley", "minor", "male", 50, 64],
  ["Humphrey Cadwallader", "minor", "male", 55, 58],
  ["Mrs. Plymdale", "minor", "female", 48, 41],
  ["Mr. Trumbull", "minor", "male", 45, 40],
  ["Mrs. Dollop", "minor", "female", 55, 33],
  ["Mr. Mawmsey", "minor", "male", 50, 30],
  ["Joshua Rigg", "minor", "male", 32, 24],
  ["Mr. Standish", "minor", "male", 60, 22],
  ["Mrs. Farebrother", "minor", "female", 70, 21],
  ["Miss Noble", "minor", "female", 72, 18],
  ["Miss Winifred Farebrother", "minor", "female", 45, 16],
  ["Naumann", "minor", "male", 30, 15],
  ["Mr. Bambridge", "minor", "male", 40, 15],
  ["Mr. Horrock", "minor", "male", 42, 9],
  ["Dr. Sprague", "minor", "male", 58, 9],
  ["Dr. Minchin", "minor", "male", 52, 8],
  ["Mr. Wrench", "minor", "male", 47, 8],
  ["Mr. Toller", "minor", "male", 49, 7],
  ["Tantripp", "minor", "female", 40, 7],
  ["Ben Garth", "minor", "male", 9, 7],
  ["Letty Garth", "minor", "female", 8, 6],
  ["Mrs. Waule", "minor", "female", 62, 6],
  ["Solomon Featherstone", "minor", "male", 64, 5],
  ["Madame Laure", "minor", "female", 28, 5],
  ["Dagley", "minor", "male", 45, 5],
  ["Mr. Limp", "minor", "male", 60, 3],
];

function entry([name, role, gender, age, lines]: (typeof NAMES)[number]): Character {
  const design = neutralDesign();
  return {
    id: name
      .toLowerCase()
      .replaceAll(/[^a-z]+/g, "-")
      .replace(/-$/, ""),
    name,
    aliases: [],
    role,
    summary: "",
    traits: [],
    design: {
      ...design,
      gender: { ...design.gender, value: gender, basis: "inferred", reason: "From the name." },
      age: {
        ...design.age,
        value: age,
        basis: "inferred",
        reason: "From how others speak of them.",
      },
    },
    voices: {},
    phases: [],
    phases_edited: false,
    reuse_voice: true,
    voice_locked: false,
    line_count: lines,
  };
}

const narrator: Character = {
  ...entry(["Narrator", "main", "female", 45, 9120]),
  id: "narrator",
  role: "narrator",
};

export const longCast: Cast = {
  schema_version: 1,
  title: "Middlemarch",
  series: "",
  characters: [narrator, ...NAMES.map(entry)],
  narrator_is: null,
};
