import { type ReactNode, type RefObject, useLayoutEffect, useRef } from "react";
import { useApp } from "@/features/shell/app-store";
import { setPageShift } from "@/features/shell/follow-finger";
import { useBackSwipe } from "@/features/shell/useBackSwipe";
import { afterPaint, usePresence } from "@/ui/motion";

const SLIDE_MS = 380;

interface Props {
  appRef: RefObject<HTMLElement | null>;
  render: (task: string) => ReactNode;
}
/** The chat of a task. It slides in from the right over the tabs. */
export function InnerPage({ appRef, render }: Props) {
  const task = useApp((s) => s.task);
  const [shown] = usePresence(task, SLIDE_MS);
  const box = useRef<HTMLDivElement>(null);
  useBackSwipe(box, appRef);

  useLayoutEffect(() => {
    const el = box.current;
    if (!el) return;
    function slide() {
      document.body.classList.toggle("pushed", task !== null);
      setPageShift(el!, null);
      if (appRef.current) appRef.current.style.transform = "";
    }
    // The page is drawn off screen first, so the slide does not wait for its content.
    if (task) return afterPaint(slide);
    slide();
  }, [task, appRef]);
  useLayoutEffect(() => () => document.body.classList.remove("pushed"), []);

  return (
    <div id="page" ref={box} hidden={!shown} inert={!task}>
      {shown && render(shown)}
    </div>
  );
}
