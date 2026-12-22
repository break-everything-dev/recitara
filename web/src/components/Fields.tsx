import {
  type InputHTMLAttributes,
  type ReactNode,
  type TextareaHTMLAttributes,
  useId,
} from "react";

import styles from "./Fields.module.css";

interface FieldProps {
  label: string;
  /** One sentence of help below the field. */
  hint?: ReactNode;
  error?: string;
}

interface TextFieldProps extends FieldProps, InputHTMLAttributes<HTMLInputElement> {
  icon?: ReactNode;
}

export function TextField({ label, hint, error, icon, className = "", ...rest }: TextFieldProps) {
  const id = useId();
  return (
    <div className={`${styles.field} ${className}`}>
      <label htmlFor={id}>{label}</label>
      <span className={styles.box}>
        {icon}
        <input
          {...rest}
          id={id}
          aria-describedby={hint ? `${id}-hint` : undefined}
          aria-errormessage={error ? `${id}-error` : undefined}
          aria-invalid={error ? true : undefined}
        />
      </span>
      {hint && (
        <p id={`${id}-hint`} className={styles.hint}>
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} role="alert" className={styles.error}>
          {error}
        </p>
      )}
    </div>
  );
}

type TextAreaProps = FieldProps & TextareaHTMLAttributes<HTMLTextAreaElement>;

export function TextArea({ label, hint, className = "", ...rest }: TextAreaProps) {
  const id = useId();
  return (
    <div className={`${styles.field} ${className}`}>
      <label htmlFor={id}>{label}</label>
      <span className={styles.box}>
        <textarea {...rest} id={id} aria-describedby={hint ? `${id}-hint` : undefined} />
      </span>
      {hint && (
        <p id={`${id}-hint`} className={styles.hint}>
          {hint}
        </p>
      )}
    </div>
  );
}

interface SelectProps<T extends string> extends FieldProps {
  value: T;
  options: readonly (readonly [T, string])[];
  onChange: (value: T) => void;
  disabled?: boolean;
  className?: string;
}

export function Select<T extends string>({
  label,
  hint,
  value,
  options,
  onChange,
  disabled,
  className = "",
}: SelectProps<T>) {
  const id = useId();
  return (
    <div className={`${styles.field} ${className}`}>
      <label htmlFor={id}>{label}</label>
      <span className={styles.box}>
        <select
          id={id}
          value={value}
          disabled={disabled}
          aria-describedby={hint ? `${id}-hint` : undefined}
          onChange={(event) => onChange(event.target.value as T)}
        >
          {options.map(([key, text]) => (
            <option key={key} value={key}>
              {text}
            </option>
          ))}
        </select>
      </span>
      {hint && (
        <p id={`${id}-hint`} className={styles.hint}>
          {hint}
        </p>
      )}
    </div>
  );
}

interface SliderProps {
  label: string;
  /** The value in words; also what a screen reader says. */
  words: string;
  value: number;
  min: number;
  max: number;
  step: number;
  onChange: (value: number) => void;
  /** Called once the user lets go. */
  onSettled?: () => void;
  disabled?: boolean;
  /** Names for the two ends. */
  ends?: [string, string];
}

export function Slider({ label, words, onChange, onSettled, ends, ...range }: SliderProps) {
  const id = useId();
  const share = ((range.value - range.min) / (range.max - range.min)) * 100;
  return (
    <div className={styles.slider}>
      <div className={styles.sliderHead}>
        <label htmlFor={id}>{label}</label>
        <output htmlFor={id}>{words}</output>
      </div>
      <input
        id={id}
        type="range"
        {...range}
        style={{ "--share": `${share}%` }}
        aria-valuetext={words}
        onChange={(event) => onChange(Number(event.target.value))}
        onPointerUp={onSettled}
        onKeyUp={onSettled}
      />
      {ends && (
        <div className={styles.ends} aria-hidden>
          <span>{ends[0]}</span>
          <span>{ends[1]}</span>
        </div>
      )}
    </div>
  );
}

interface SwitchProps {
  label: string;
  hint?: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
}

export function Switch({ label, hint, checked, onChange, disabled }: SwitchProps) {
  const id = useId();
  return (
    <div className={styles.switch}>
      <input
        id={id}
        type="checkbox"
        role="switch"
        checked={checked}
        disabled={disabled}
        aria-describedby={hint ? `${id}-hint` : undefined}
        onChange={(event) => onChange(event.target.checked)}
      />
      <label htmlFor={id}>{label}</label>
      {hint && (
        <p id={`${id}-hint`} className={styles.hint}>
          {hint}
        </p>
      )}
    </div>
  );
}

interface ChoiceProps<T extends string> {
  legend: string;
  hideLegend?: boolean;
  value: T;
  options: readonly { value: T; label: string; hint?: string; disabled?: boolean }[];
  onChange: (value: T) => void;
  /** `row` for short words side by side, `stack` for options that need a sentence each. */
  layout?: "row" | "stack";
}

/** One of a few. Real radio buttons, so arrow keys work as everywhere else. */
export function Choice<T extends string>({
  legend,
  hideLegend = false,
  value,
  options,
  onChange,
  layout = "row",
}: ChoiceProps<T>) {
  const name = useId();
  return (
    <fieldset className={styles.choice} data-layout={layout}>
      <legend className={hideLegend ? "visually-hidden" : undefined}>{legend}</legend>
      <div className={styles.options}>
        {options.map((option) => (
          <label key={option.value} data-chosen={option.value === value || undefined}>
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={option.value === value}
              disabled={option.disabled}
              onChange={() => onChange(option.value)}
            />
            <span className={styles.optionLabel}>{option.label}</span>
            {option.hint && <span className={styles.hint}>{option.hint}</span>}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
