import { type PointerEvent, type ReactNode, type RefObject, useRef } from "react";
import { closeSheet, type SheetName, useApp } from "@/features/shell/app-store";
import { haptic } from "@/lib/haptics";
import { Icon } from "@/ui/Icon";
import { usePainted, usePresence } from "@/ui/motion";

const LEAVE_MS = 420;

/** Pulling the grip down closes the sheet. */
function useGrip(sheetRef: RefObject<HTMLElement | null>) {
  const drag = useRef<{ y: number; at: number; shift: number } | null>(null);
  function onEnd() {
    const d = drag.current;
    drag.current = null;
    if (!d || !sheetRef.current) return;
    sheetRef.current.classList.remove("drag");
    sheetRef.current.style.transform = "";
    if (d.shift < 110 && d.shift / (performance.now() - d.at) < 0.6) return;
    haptic();
    closeSheet();
  }
  return {
    onPointerDown(e: PointerEvent) {
      drag.current = { y: e.clientY, at: performance.now(), shift: 0 };
      e.currentTarget.setPointerCapture(e.pointerId);
      sheetRef.current?.classList.add("drag");
    },
    onPointerMove(e: PointerEvent) {
      if (!drag.current || !sheetRef.current) return;
      drag.current.shift = Math.max(0, e.clientY - drag.current.y);
      sheetRef.current.style.transform = `translateY(${String(drag.current.shift)}px)`;
    },
    onPointerUp: onEnd,
    onPointerCancel: onEnd,
  };
}

/** The panel from the bottom. It keeps its content while it leaves. */
export function Sheet({ views }: { views: Record<SheetName, [string, ReactNode]> }) {
  const name = useApp((s) => s.sheet);
  const [shown] = usePresence(name, LEAVE_MS);
  const isOn = usePainted(name !== null);
  const sheet = useRef<HTMLDivElement>(null);
  const grip = useGrip(sheet);
  const [title, content] = shown ? views[shown] : ["", null];
  return (
    <>
      <div id="shade" className={isOn ? "on" : ""} onClick={closeSheet} />
      <div
        id="sheet"
        ref={sheet}
        className={isOn ? "on" : ""}
        data-lift
        data-rise
        role="dialog"
        aria-modal="true"
        aria-label={title}
        inert={!name}
      >
        <div className="grip" {...grip} />
        <div className="step on">
          <header className="shead">
            <button className="rnd" aria-label="Close" onClick={closeSheet}>
              <Icon name="x" size={19} />
            </button>
            <h2>{title}</h2>
          </header>
          {content}
        </div>
      </div>
    </>
  );
}
