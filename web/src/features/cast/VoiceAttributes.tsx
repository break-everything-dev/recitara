import { ChevronDown } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "wouter";

import type { VoiceDesign } from "@/api/types";
import { BasisLabel, EvidenceNote } from "@/components/Basis";
import { capitalise } from "@/model/format";
import { attributeWord, type VoiceAttribute } from "@/model/voiceWords";

import { AttributeControl } from "./AttributeControl";
import { Place } from "./Place";
import styles from "./VoiceAttributes.module.css";

const LABELS: [VoiceAttribute, string][] = [
  ["gender", "Voice"],
  ["age", "Age"],
  ["pitch", "Pitch"],
  ["timbre", "Timbre"],
  ["pace", "Pace"],
  ["energy", "Energy"],
  ["accent", "Accent"],
];

interface VoiceAttributesProps {
  design: VoiceDesign;
  onChange: (design: VoiceDesign) => void;
}

/** The voice, attribute by attribute. Opening one shows why it is so and lets you change it. */
export function VoiceAttributes({ design, onChange }: VoiceAttributesProps) {
  const [params] = useSearchParams();
  const asked = params.get("why");
  const [open, setOpen] = useState<string | null>(asked);
  // Clicking another phrase in the cast list asks about another attribute.
  const [answered, setAnswered] = useState(asked);
  if (asked !== answered) {
    setAnswered(asked);
    setOpen(asked);
  }

  return (
    <section aria-label="How the voice sounds" className={styles.attributes}>
      <h3>How the voice sounds</h3>
      <ul>
        {LABELS.map(([attribute, label]) => {
          const known = design[attribute];
          const expanded = open === attribute;
          const words = known.basis === "default" ? "" : attributeWord[attribute](design);
          return (
            <li key={attribute} data-open={expanded || undefined}>
              <button
                type="button"
                aria-expanded={expanded}
                className={styles.summary}
                onClick={() => setOpen(expanded ? null : attribute)}
              >
                <span className={styles.label}>{label}</span>
                <span className={styles.value}>{capitalise(words)}</span>
                <BasisLabel basis={known.basis} />
                <ChevronDown aria-hidden className={styles.chevron} />
              </button>
              {expanded && (
                <div className={styles.body}>
                  <EvidenceNote known={known} place={(evidence) => <Place evidence={evidence} />} />
                  <AttributeControl attribute={attribute} design={design} onChange={onChange} />
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
