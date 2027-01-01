import { useId } from "react";
import type { Light } from "@/features/data/types";

const VISOR = "42,48 78,48 82,52 78,56 42,56 38,52";
const BODY = "M28 50A32 32 0 0 1 92 50L92 92L81.33 106L70.67 92L60 106L49.33 92L38.67 106L28 92Z";

/** The slit of light. Still: nothing to do. Sweeping: working. Bright: it needs the owner. */
function Slit({ clip }: { clip: string }) {
  return (
    <>
      <clipPath id={clip}>
        <polygon points={VISOR} />
      </clipPath>
      <polygon className="halo" points={VISOR} />
      <polygon className="slit" points={VISOR} />
      <g clipPath={`url(#${clip})`}>
        <rect className="beam" x="53" y="46" width="14" height="12" rx="6" />
      </g>
    </>
  );
}

interface Props {
  light: Light;
  size: number;
  /** One colour, for the dock. */
  isFlat?: boolean;
}
export function Mark({ light, size, isFlat }: Props) {
  const id = useId();
  return (
    <svg
      className={isFlat ? "ghost flat" : "ghost"}
      data-light={light}
      width={size}
      height={size}
      viewBox="14 15 92 92"
      aria-hidden="true"
    >
      <mask id={`${id}m`} maskUnits="userSpaceOnUse" x="0" y="0" width="120" height="120">
        <rect width="120" height="120" fill="#fff" />
        <polygon points={VISOR} fill="#000" />
      </mask>
      <linearGradient id={`${id}b`} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" className="bone-a" />
        <stop offset="1" className="bone-b" />
      </linearGradient>
      <path d={BODY} mask={`url(#${id}m)`} fill={isFlat ? "currentColor" : `url(#${id}b)`} />
      <Slit clip={`${id}c`} />
    </svg>
  );
}

/** The visor alone: the state of a task in a list. */
export function Visor({ light }: { light: Light }) {
  const id = useId();
  return (
    <svg className="ghost visor" data-light={light} viewBox="34 44 52 16" aria-hidden="true">
      <Slit clip={id} />
    </svg>
  );
}
