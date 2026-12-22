import "react";

declare module "react" {
  /** Lets components hand custom properties to their style sheets. */
  // eslint-disable-next-line @typescript-eslint/no-empty-object-type -- merges into React's own
  interface CSSProperties extends Partial<Record<`--${string}`, string | number>> {}
}
