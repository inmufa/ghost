import { useEffect, useRef } from "react";
import { closePopup, type Popup as View, useApp } from "@/features/shell/app-store";
import { haptic } from "@/lib/haptics";
import { usePresence } from "@/ui/motion";

const LEAVE_MS = 220;

function Question({ view }: { view: View }) {
  const safe = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    safe.current?.focus({ preventScroll: true });
    return () => before?.focus({ preventScroll: true });
  }, []);
  function agree() {
    haptic();
    closePopup();
    view.onYes();
  }
  return (
    <>
      <h2 id="popup-title">{view.title}</h2>
      <p id="popup-text">{view.text}</p>
      <div className="popup-go">
        <button className="go in" ref={safe} onClick={closePopup}>
          {view.stay}
        </button>
        <button className={view.isBad ? "go danger" : "go"} onClick={agree}>
          {view.go}
        </button>
      </div>
    </>
  );
}

export function Popup() {
  const view = useApp((s) => s.popup);
  const [shown] = usePresence(view, LEAVE_MS);
  if (!shown) return null;
  return (
    <div className={view ? "popup" : "popup leaving"} inert={!view}>
      <div className="behind" onClick={closePopup} />
      <div
        className="ask-box"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="popup-title"
        aria-describedby="popup-text"
      >
        <Question view={shown} />
      </div>
    </div>
  );
}
