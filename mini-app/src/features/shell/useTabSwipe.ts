import { type RefObject, useEffect } from "react";
import { goTab, patchApp, type Tab, TABS, useApp } from "@/features/shell/app-store";
import { markSwipe } from "@/features/shell/useTaps";
import { haptic } from "@/lib/haptics";
import { EASE, isCalm } from "@/ui/motion";

const START = 12;
const FAST = 0.45;

interface Swipe {
  x: number;
  y: number;
  at: number;
  startedAt: number;
  way: number;
  shift: number;
  next: Tab | null;
}
const screenOf = (tab: Tab) => document.querySelector<HTMLElement>(`.screen[data-tab=${tab}]`)!;
const slide = (el: HTMLElement, from: number, to: number) =>
  el.animate([{ transform: `translateX(${from}px)` }, { transform: `translateX(${to}px)` }], {
    duration: isCalm() ? 0 : 280,
    easing: EASE,
    fill: "forwards",
  });

function setDock(place: number, isFollowing: boolean) {
  const dock = document.querySelector<HTMLElement>(".dock");
  dock?.classList.toggle("follow", isFollowing);
  dock?.style.setProperty("--x", String(place));
}

function clearScreens() {
  document.querySelectorAll<HTMLElement>(".screen").forEach((el) => (el.style.transform = ""));
}

/** Dragging a screen sideways brings the next tab in with the finger. */
export function useTabSwipe(app: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const el = app.current;
    if (!el) return;
    let s: Swipe | null = null;
    let runs: Animation[] = [];

    /** Puts every screen back in its place, whatever the finger or a slide was doing. */
    function reset() {
      s = null;
      runs.forEach((run) => run.cancel());
      runs = [];
      clearScreens();
      const { tab, peek } = useApp.getState();
      setDock(TABS.indexOf(tab), false);
      if (peek) patchApp({ peek: null, isStill: true });
    }
    async function settle(done: Swipe, isTurned: boolean) {
      const next = done.next!;
      const to = isTurned ? -done.way * innerWidth : 0;
      setDock(done.at + (isTurned ? done.way : 0), false);
      if (isTurned) haptic();
      runs = [
        slide(screenOf(TABS[done.at]!), done.shift, to),
        slide(screenOf(next), done.shift + done.way * innerWidth, to + done.way * innerWidth),
      ];
      try {
        await Promise.all(runs.map((run) => run.finished));
      } catch {
        // Another tab was opened in the meantime, and the screens are already in place.
        return;
      }
      if (isTurned) goTab(next, true);
      else reset();
    }

    function onDown(e: PointerEvent) {
      // A second finger does not touch the drag of the first one.
      if (!e.isPrimary) return;
      if (s?.next) reset();
      s = null;
      const target = e.target as Element;
      const { tab, isTyping } = useApp.getState();
      // A mouse selects text on a computer, so only fingers drag the screens.
      if (e.pointerType === "mouse" || runs.length || isTyping) return;
      if (target.closest("input,textarea,.slide")) return;
      const at = TABS.indexOf(tab);
      const [x, y, startedAt] = [e.clientX, e.clientY, performance.now()];
      s = { x, y, at, startedAt, way: 0, shift: 0, next: null };
    }
    function begin(e: PointerEvent, dx: number, dy: number) {
      if (!s) return;
      if (Math.abs(dy) > 8 && Math.abs(dy) > Math.abs(dx)) return void (s = null);
      if (Math.abs(dx) < START) return;
      s.way = dx < 0 ? 1 : -1;
      s.next = TABS[s.at + s.way] ?? null;
      if (!s.next) return void (s = null);
      el!.setPointerCapture(e.pointerId);
      patchApp({ peek: s.next });
      haptic("select");
    }
    function onMove(e: PointerEvent) {
      if (!s || !e.isPrimary) return;
      const dx = e.clientX - s.x;
      if (!s.next) begin(e, dx, e.clientY - s.y);
      if (!s?.next) return;
      s.shift =
        s.way > 0
          ? Math.min(0, Math.max(-innerWidth, dx + START))
          : Math.max(0, Math.min(innerWidth, dx - START));
      screenOf(useApp.getState().tab).style.transform = `translateX(${s.shift}px)`;
      screenOf(s.next).style.transform = `translateX(${s.shift + s.way * innerWidth}px)`;
      setDock(s.at - s.shift / innerWidth, true);
    }
    function onEnd(e: PointerEvent) {
      if (!e.isPrimary) return;
      const done = s;
      s = null;
      if (!done?.next) return;
      markSwipe();
      const far = Math.abs(done.shift);
      const speed = far / (performance.now() - done.startedAt);
      void settle(done, e.type === "pointerup" && (far > innerWidth / 3 || speed > FAST));
    }
    // The dock works during a swipe too, and the tab it opens has to stand still.
    const stopFollowing = useApp.subscribe((now, before) => {
      if (now.tab !== before.tab) reset();
    });
    const onHide = () => document.hidden && reset();
    document.addEventListener("visibilitychange", onHide);
    el.addEventListener("pointerdown", onDown);
    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerup", onEnd);
    el.addEventListener("pointercancel", onEnd);
    return () => {
      stopFollowing();
      document.removeEventListener("visibilitychange", onHide);
      el.removeEventListener("pointerdown", onDown);
      el.removeEventListener("pointermove", onMove);
      el.removeEventListener("pointerup", onEnd);
      el.removeEventListener("pointercancel", onEnd);
    };
  }, [app]);
}
