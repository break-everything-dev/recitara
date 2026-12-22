/** Words for how a line is spoken. */

import type { Delivery, Emotion, Loudness, Vocalisation } from "@/api/types";

import { list } from "./format";

export const EMOTIONS: Record<Emotion, string> = {
  neutral: "plainly",
  happy: "happily",
  sad: "sadly",
  angry: "angrily",
  afraid: "afraid",
  surprised: "surprised",
  disgusted: "disgusted",
  tender: "tenderly",
  amused: "amused",
  solemn: "solemnly",
  tense: "tensely",
  pleading: "pleading",
  sarcastic: "sarcastically",
};

export const LOUDNESS: Record<Loudness, string> = {
  whisper: "whispered",
  soft: "softly",
  normal: "normal voice",
  loud: "loudly",
  shout: "shouted",
};

export const VOCALISATIONS: Record<Vocalisation, string> = {
  panting: "out of breath",
  laughing: "laughing",
  sobbing: "sobbing",
  sighing: "sighing",
  trembling: "trembling",
  yawning: "yawning",
  coughing: "coughing",
  hoarse: "hoarse",
  muffled: "muffled",
};

export const PLAIN: Delivery = {
  emotion: "neutral",
  intensity: 0.5,
  loudness: "normal",
  pace: 1,
  vocalisations: [],
  note: "",
  basis: "default",
  evidence: [],
};

/** "whispered, afraid", or an empty string for a line without direction. */
export function describeDelivery(delivery: Delivery): string {
  const words = [
    ...(delivery.loudness === "normal" ? [] : [LOUDNESS[delivery.loudness]]),
    ...(delivery.emotion === "neutral" ? [] : [EMOTIONS[delivery.emotion]]),
    ...delivery.vocalisations.map((v) => VOCALISATIONS[v]),
    ...(delivery.pace <= 0.9 ? ["slowly"] : delivery.pace >= 1.1 ? ["quickly"] : []),
  ];
  return list(words);
}
