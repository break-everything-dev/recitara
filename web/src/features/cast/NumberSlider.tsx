import { useEffect, useRef, useState } from "react";

import { Slider } from "@/components/Fields";

export interface NumberRange {
  min: number;
  max: number;
  step: number;
  words: (value: number) => string;
  ends: [string, string];
}

/** Somebody who steps with the arrow keys means the last step, not each of them. */
const KEYS_SETTLE_MS = 600;

interface NumberSliderProps extends NumberRange {
  value: number;
  onChange: (value: number) => void;
}

/** Follows the thumb at once, and reports where it comes to rest, even if the page is left. */
export function NumberSlider({ value, onChange, words, ...range }: NumberSliderProps) {
  const [draft, setDraft] = useState<number | null>(null);
  const pending = useRef<{ timer?: ReturnType<typeof setTimeout>; report: () => void }>(null);
  const shown = draft ?? value;

  const report = () => {
    clearTimeout(pending.current?.timer);
    pending.current?.report();
    pending.current = null;
  };
  // The slider can disappear before the pause after the last key is over.
  useEffect(() => report, []);

  const move = (next: number) => {
    clearTimeout(pending.current?.timer);
    setDraft(next);
    pending.current = {
      timer: setTimeout(report, KEYS_SETTLE_MS),
      report: () => {
        setDraft(null);
        if (next !== value) onChange(next);
      },
    };
  };

  return (
    <div onPointerUp={report}>
      <Slider label="Change it to" {...range} value={shown} words={words(shown)} onChange={move} />
    </div>
  );
}
