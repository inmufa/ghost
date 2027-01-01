import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

export const EASE = "cubic-bezier(.23,1,.32,1)";
export const isCalm = () => matchMedia("(prefers-reduced-motion:reduce)").matches;

export function move(el: Element | null | undefined, frames: Keyframe[], ms = 220) {
  return el && !isCalm() ? el.animate(frames, { duration: ms, easing: EASE }) : null;
}

export function fadeIn(el: Element | null | undefined, from = "translateY(6px)", ms = 220) {
  return move(
    el,
    [
      { opacity: 0, transform: from },
      { opacity: 1, transform: "none" },
    ],
    ms,
  );
}

/** Runs once everything on the page has been drawn, about two frames later. Returns a stop. */
export function afterPaint(run: () => void) {
  let frame = requestAnimationFrame(() => (frame = requestAnimationFrame(run)));
  return () => cancelAnimationFrame(frame);
}

/** Turns on only after the new content has been drawn, and off at once. */
export function usePainted(isOpen: boolean) {
  const [isDrawn, setDrawn] = useState(false);
  useLayoutEffect(() => {
    if (isOpen) return afterPaint(() => setDrawn(true));
    return () => setDrawn(false);
  }, [isOpen]);
  return isOpen && isDrawn;
}

/** A ref that fades its element in when it appears. */
export function useAppear(from?: string, ms?: number) {
  return useCallback((el: Element | null) => void fadeIn(el, from, ms), [from, ms]);
}

/** Fades the element in again each time `key` changes, but not on the first draw. */
export function useFadeOn<E extends Element>(key: unknown, from?: string, ms?: number) {
  const ref = useRef<E>(null);
  const last = useRef(key);
  useLayoutEffect(() => {
    if (last.current !== key) fadeIn(ref.current, from, ms);
    last.current = key;
  }, [key, from, ms]);
  return ref;
}

/** Animates the element's height each time `key` changes. */
export function useMorph<E extends HTMLElement>(key: unknown) {
  const ref = useRef<E>(null);
  const last = useRef({ key, height: 0 });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (last.current.key !== key) {
      move(el, [{ height: `${last.current.height}px` }, { height: `${el.offsetHeight}px` }], 280);
      fadeIn(el.firstElementChild, "scale(.96)", 280);
    }
    last.current.key = key;
    const sizes = new ResizeObserver(() => {
      if (!el.getAnimations().length) last.current.height = el.offsetHeight;
    });
    last.current.height = el.offsetHeight;
    sizes.observe(el);
    return () => sizes.disconnect();
  }, [key]);
  return ref;
}

/** Keeps the last value while it leaves the screen. */
export function usePresence<T>(value: T | null, ms: number): [T | null, boolean] {
  const [kept, setKept] = useState(value);
  if (value !== null && value !== kept) setKept(value);
  useEffect(() => {
    if (value !== null || kept === null) return;
    const timer = setTimeout(() => setKept(null), isCalm() ? 0 : ms);
    return () => clearTimeout(timer);
  }, [value, kept, ms]);
  return [value ?? kept, value === null];
}
