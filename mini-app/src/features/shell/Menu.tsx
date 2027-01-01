import { type CSSProperties, useEffect } from "react";
import { createPortal } from "react-dom";
import { patchApp } from "@/features/shell/app-store";
import { Icon } from "@/ui/Icon";
import type { IconName } from "@/ui/icon-paths";
import { usePresence } from "@/ui/motion";

const ROW = 48;
const PAD = 12;
const SPILL = 6;
const SIDE = 12;
const EDGE = 98;

interface Option<T extends string> {
  value: T;
  label: string;
  icon?: IconName;
  /** A red row under a line, for what deletes. */
  isBad?: boolean;
}
interface Props<T extends string> {
  /** The place of the button that opened the menu, or null while it is closed. */
  anchor: DOMRect | null;
  options: Option<T>[];
  /** The chosen option, in a menu where one is chosen. */
  value?: T;
  onPick: (value: T) => void;
  onClose: () => void;
}

/** Lays the menu over its button, and lets it grow from the middle of that button. */
function placeOver(box: DOMRect, rows: number): CSSProperties {
  const height = rows * ROW + PAD;
  const top = Math.max(SIDE, Math.min(box.top - SPILL, innerHeight - height - EDGE));
  const fromTop = box.top + box.height / 2 - top;
  const middle = box.left + box.width / 2;
  // A button in the left half keeps the menu on its left edge, so the menu stays on the screen.
  if (middle < innerWidth / 2) {
    const left = Math.max(SIDE, box.left - SPILL);
    return { top, left, transformOrigin: `${middle - left}px ${fromTop}px` };
  }
  const right = Math.max(SIDE, innerWidth - box.right - SPILL);
  const fromRight = innerWidth - right - middle;
  return { top, right, transformOrigin: `calc(100% - ${fromRight}px) ${fromTop}px` };
}

/** The small glass menu that a button grows into. */
export function Menu<T extends string>(props: Props<T>) {
  const { anchor, options, value, onPick, onClose } = props;
  const [box, isLeaving] = usePresence(anchor, 200);
  const isOpen = anchor !== null;
  useEffect(() => {
    if (!isOpen) return;
    patchApp({ stepBack: onClose });
    return () => patchApp({ stepBack: null });
  }, [isOpen, onClose]);
  if (!box) return null;
  return createPortal(
    <div id="sorts" className={isLeaving ? "out" : ""} onClick={onClose}>
      <div role="menu" style={placeOver(box, options.length)}>
        {options.map((o) => (
          <button
            key={o.value}
            className={o.isBad ? "bad" : undefined}
            role={value === undefined ? "menuitem" : "menuitemradio"}
            aria-checked={value === undefined ? undefined : o.value === value}
            onClick={() => onPick(o.value)}
          >
            {o.icon && <Icon name={o.icon} size={20} />}
            <span>{o.label}</span>
            {value !== undefined && <Icon name="check" size={20} />}
          </button>
        ))}
      </div>
    </div>,
    document.body,
  );
}
