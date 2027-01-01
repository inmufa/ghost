import { useLayoutEffect, useRef } from "react";

const TALLEST = 150;

/** The field grows with its text, and the list above keeps the same room free. */
export function useGrow(text: string) {
  const field = useRef<HTMLTextAreaElement>(null);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = field.current;
    if (!el) return;
    el.style.height = "0";
    el.style.height = `${String(Math.min(TALLEST, el.scrollHeight))}px`;
  }, [text]);
  useLayoutEffect(() => {
    const el = box.current;
    const room = el?.closest<HTMLElement>(".room");
    if (!el || !room) return;
    const sizes = new ResizeObserver(() =>
      room.style.setProperty("--say", `${String(el.offsetHeight)}px`),
    );
    sizes.observe(el);
    return () => sizes.disconnect();
  }, []);
  return { field, box };
}
