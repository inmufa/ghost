import { useEffect } from "react";

/** Two fingers never zoom the whole page. Phones ignore the viewport tag for this. */
export function useNoPageZoom() {
  useEffect(() => {
    const block = (e: Event) => e.preventDefault();
    const blockPinch = (e: TouchEvent) => {
      if (e.touches.length > 1 && e.cancelable) e.preventDefault();
    };
    document.addEventListener("touchmove", blockPinch, { passive: false });
    document.addEventListener("gesturestart", block, { passive: false });
    return () => {
      document.removeEventListener("touchmove", blockPinch);
      document.removeEventListener("gesturestart", block);
    };
  }, []);
}
