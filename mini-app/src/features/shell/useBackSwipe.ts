import { type RefObject, useEffect } from "react";
import { closePage, useApp } from "@/features/shell/app-store";
import { setPageShift } from "@/features/shell/follow-finger";
import { haptic } from "@/lib/haptics";

const FAST = 0.5;
/** How far the screen underneath stands to the left while the page covers it, in percent. */
const BEHIND = 24;

/** Dragging an inner page right brings the previous screen back with the finger. */
export function useBackSwipe(
  page: RefObject<HTMLElement | null>,
  appRef: RefObject<HTMLElement | null>,
) {
  useEffect(() => {
    const el = page.current;
    if (!el) return;
    let s: { x: number; y: number; at: number; shift: number; isOn: boolean } | null = null;

    function onStart(e: TouchEvent) {
      if (s?.isOn) return;
      const touch = e.touches[0]!;
      const isInput = (e.target as Element).closest("input,textarea,.slide") !== null;
      s = null;
      if (e.touches.length > 1 || isInput) return;
      s = { x: touch.clientX, y: touch.clientY, at: performance.now(), shift: 0, isOn: false };
    }
    function onMove(e: TouchEvent) {
      if (!s) return;
      const [dx, dy] = [e.touches[0]!.clientX - s.x, e.touches[0]!.clientY - s.y];
      if (!s.isOn) {
        if (dx < -8 || (Math.abs(dy) > 8 && Math.abs(dy) > dx)) return void (s = null);
        if (dx < 12) return;
        s.isOn = true;
        document.body.classList.add("held");
        haptic("select");
      }
      e.preventDefault();
      s.shift = Math.max(0, dx);
      setPageShift(el!, s.shift);
      const part = 1 - s.shift / innerWidth;
      if (appRef.current) appRef.current.style.transform = `translateX(${-BEHIND * part}%)`;
    }
    function onEnd() {
      const done = s;
      s = null;
      if (!done?.isOn) return;
      document.body.classList.remove("held");
      // The browser has to see the end of the drag before the page starts to move by itself.
      void el!.offsetWidth;
      const speed = done.shift / (performance.now() - done.at);
      const isOpen = useApp.getState().task !== null;
      if (isOpen && (done.shift > innerWidth / 3 || speed > FAST)) {
        haptic();
        return closePage();
      }
      setPageShift(el!, null);
      if (appRef.current) appRef.current.style.transform = "";
    }
    el.addEventListener("touchstart", onStart, { passive: true });
    el.addEventListener("touchmove", onMove, { passive: false });
    el.addEventListener("touchend", onEnd);
    el.addEventListener("touchcancel", onEnd);
    return () => {
      el.removeEventListener("touchstart", onStart);
      el.removeEventListener("touchmove", onMove);
      el.removeEventListener("touchend", onEnd);
      el.removeEventListener("touchcancel", onEnd);
    };
  }, [page, appRef]);
}
