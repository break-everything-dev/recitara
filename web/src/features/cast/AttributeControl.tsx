import { useState } from "react";

import type { Gender, Timbre, VoiceDesign } from "@/api/types";
import { Choice, Select, Slider } from "@/components/Fields";
import { chosen } from "@/model/basis";
import {
  accentWord,
  energyWord,
  paceWord,
  pitchWord,
  type VoiceAttribute,
} from "@/model/voiceWords";

import styles from "./AttributeControl.module.css";

interface AttributeControlProps {
  attribute: VoiceAttribute;
  design: VoiceDesign;
  onChange: (design: VoiceDesign) => void;
}

/** The control that fits an attribute. Whatever it sets becomes the user's choice. */
export function AttributeControl({ attribute, design, onChange }: AttributeControlProps) {
  switch (attribute) {
    case "gender":
      return (
        <Choice<Gender>
          legend="Change it to"
          value={design.gender.value}
          options={[
            { value: "female", label: "Woman or girl" },
            { value: "male", label: "Man or boy" },
            { value: "neutral", label: "Neither" },
          ]}
          onChange={(value) => onChange({ ...design, gender: chosen(value) })}
        />
      );
    case "timbre":
      return (
        <TimbreChoice
          value={design.timbre.value}
          onChange={(value) => onChange({ ...design, timbre: chosen(value) })}
        />
      );
    case "accent":
      return (
        <Select
          label="Change it to"
          value={design.accent.value}
          options={accentOptions(design.accent.value)}
          onChange={(value) => onChange({ ...design, accent: chosen(value) })}
        />
      );
    default:
      return (
        <NumberSlider
          {...RANGES[attribute]}
          value={design[attribute].value}
          onChange={(value) => onChange({ ...design, [attribute]: chosen(value) })}
        />
      );
  }
}

interface Range {
  min: number;
  max: number;
  step: number;
  words: (value: number) => string;
  ends: [string, string];
}

const RANGES: Record<"age" | "pitch" | "pace" | "energy", Range> = {
  age: { min: 4, max: 95, step: 1, words: (v) => `${v} years`, ends: ["Child", "Very old"] },
  pitch: { min: -1, max: 1, step: 0.1, words: pitchWord, ends: ["Low", "High"] },
  pace: { min: 0.7, max: 1.4, step: 0.05, words: paceWord, ends: ["Slow", "Quick"] },
  energy: { min: 0, max: 1, step: 0.05, words: energyWord, ends: ["Listless", "Bursting"] },
};

/** Follows the thumb at once, but only reports where it was let go. */
function NumberSlider({
  value,
  onChange,
  words,
  ...range
}: Range & { value: number; onChange: (value: number) => void }) {
  const [draft, setDraft] = useState<number | null>(null);
  const shown = draft ?? value;
  return (
    <Slider
      label="Change it to"
      {...range}
      value={shown}
      words={words(shown)}
      onChange={setDraft}
      onSettled={() => {
        if (draft !== null && draft !== value) onChange(draft);
      }}
    />
  );
}

const TIMBRES: Timbre[] = [
  "warm",
  "bright",
  "dark",
  "soft",
  "smooth",
  "crisp",
  "thin",
  "breathy",
  "nasal",
  "hollow",
  "creaky",
  "gravelly",
  "booming",
  "shrill",
];

/** More than three words describe no voice at all. */
const MAX_TIMBRES = 3;

function TimbreChoice({
  value,
  onChange,
}: {
  value: Timbre[];
  onChange: (value: Timbre[]) => void;
}) {
  return (
    <fieldset className={styles.timbres}>
      <legend>Choose up to three</legend>
      {TIMBRES.map((timbre) => {
        const active = value.includes(timbre);
        return (
          <label key={timbre} data-chosen={active || undefined}>
            <input
              type="checkbox"
              checked={active}
              disabled={!active && value.length >= MAX_TIMBRES}
              onChange={() =>
                onChange(active ? value.filter((t) => t !== timbre) : [...value, timbre])
              }
            />
            {timbre}
          </label>
        );
      })}
    </fieldset>
  );
}

const ACCENTS = [
  "en-GB",
  "en-GB (Scottish)",
  "en-GB (Welsh)",
  "en-GB (northern)",
  "en-GB (rural)",
  "en-IE",
  "en-US",
  "en-US (southern)",
  "en-CA",
  "en-AU",
  "en-NZ",
  "en-ZA",
  "en-IN",
];

/** The usual accents, plus the one the character has now if it is not among them. */
function accentOptions(current: string): [string, string][] {
  const tags = ACCENTS.includes(current) || !current ? ACCENTS : [current, ...ACCENTS];
  return [
    ["", "No particular accent"],
    ...tags.map((tag): [string, string] => [tag, accentWord(tag)]),
  ];
}
