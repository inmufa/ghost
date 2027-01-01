import type { CSSProperties, Ref } from "react";
import { ICONS, type IconName } from "@/ui/icon-paths";

const LINE = 1.9;

interface Props {
  name: IconName;
  size?: number;
  ref?: Ref<SVGSVGElement>;
}
/** Every line icon gets the same line width in px, whatever its size. */
export function Icon({ name, size = 20, ref }: Props) {
  const width = (LINE * 256) / size;
  const style = { "--w": `${width}px`, "--add": `${Math.max(0, width - 24)}px` } as CSSProperties;
  return (
    <svg
      ref={ref}
      className="ic"
      style={style}
      width={size}
      height={size}
      viewBox="0 0 256 256"
      fill="currentColor"
      stroke="currentColor"
      strokeLinejoin="round"
      strokeLinecap="round"
      aria-hidden="true"
    >
      {ICONS[name]}
    </svg>
  );
}
