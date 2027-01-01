import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { EASE, isCalm } from "@/ui/motion";

interface Shown<T> {
  item: T;
  isLeaving: boolean;
}
const LEAVE_MS = 320;

/** Keeps removed items in their old place while they fold away. */
export function useLeaving<T extends { id: string }>(items: T[]): Shown<T>[] {
  const [shown, setShown] = useState<Shown<T>[]>(() =>
    items.map((item) => ({ item, isLeaving: false })),
  );
  const [last, setLast] = useState(items);
  if (items !== last) {
    setLast(items);
    const ids = new Set(items.map((i) => i.id));
    const merged: Shown<T>[] = items.map((item) => ({ item, isLeaving: false }));
    shown.forEach((old, at) => {
      if (!ids.has(old.item.id)) merged.splice(at, 0, { item: old.item, isLeaving: true });
    });
    setShown(merged);
  }
  const isBusy = shown.some((s) => s.isLeaving);
  useEffect(() => {
    if (!isBusy) return;
    const clean = () => setShown((now) => now.filter((s) => !s.isLeaving));
    const timer = setTimeout(clean, isCalm() ? 0 : LEAVE_MS);
    return () => clearTimeout(timer);
  }, [isBusy, shown]);
  return shown;
}

/** Lets the children of a list glide to their new places when the order changes. */
export function useGlide<E extends HTMLElement>(order: string) {
  const list = useRef<E>(null);
  const places = useRef(new Map<Element, number>());
  useLayoutEffect(() => {
    const old = places.current;
    places.current = new Map();
    for (const el of list.current?.children ?? []) {
      const top = (el as HTMLElement).offsetTop;
      const way = (old.get(el) ?? top) - top;
      places.current.set(el, top);
      if (way && !isCalm()) {
        el.animate([{ transform: `translateY(${String(way)}px)` }, { transform: "none" }], {
          duration: 380,
          easing: EASE,
        });
      }
    }
  }, [order]);
  return list;
}
