import { useEffect } from "react";
import { haptic } from "@/lib/haptics";

const OWN_BUZZ = "[data-quiet]";
const CHOICE = "[aria-pressed],[role=switch],[role=menuitemradio],[data-dock]";
const AFTER_SWIPE = 350;
let swipedAt = 0;

/** A drag ends with a click on whatever is under the finger. That click is thrown away. */
export const markSwipe = () => void (swipedAt = Date.now());

/** One place that answers every tap on a control with a short vibration. */
export function useTaps() {
  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (Date.now() - swipedAt < AFTER_SWIPE) {
        e.stopPropagation();
        e.preventDefault();
        return;
      }
      const control = (e.target as Element).closest("button,a,[role=button]");
      if (!control || control.matches(OWN_BUZZ)) return;
      haptic(control.matches(CHOICE) ? "select" : "tap");
    }
    document.addEventListener("click", onClick, true);
    return () => document.removeEventListener("click", onClick, true);
  }, []);
}
