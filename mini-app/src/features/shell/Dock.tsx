import {
  type CSSProperties,
  type PointerEvent,
  type RefObject,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { goTab, type Tab, TABS, useApp } from "@/features/shell/app-store";
import { markSwipe } from "@/features/shell/useTaps";
import { Mark } from "@/features/brand/Mark";
import { useData, useLight } from "@/features/data/store";
import { haptic } from "@/lib/haptics";
import { Icon } from "@/ui/Icon";
import type { IconName } from "@/ui/icon-paths";
import { usePresence } from "@/ui/motion";

const LOOK: Record<Tab, [string, IconName | null]> = {
  ghost: ["Ghost", null],
  tasks: ["Tasks", "list"],
  needs: ["Needs you", "bell"],
  you: ["You", "user"],
};
const EDGE = 3;

/** The part of the way to the finger that the highlight covers in one frame at 60 fps. */
const PULL = 0.38;

interface Drag {
  startX: number;
  left: number;
  /** Width of one tab, px. */
  step: number;
  goal: number;
  at: number;
  time: number;
  frame: number;
  isMoved: boolean;
}

/** The highlight can be dragged along the dock; letting go opens the tab under it. */
function useDrag(dock: RefObject<HTMLElement | null>, tab: Tab) {
  const thumb = useRef<HTMLElement>(null);
  const glow = useRef<HTMLElement>(null);
  const drag = useRef<Drag | null>(null);
  const [over, setOver] = useState<number | null>(null);
  useEffect(() => () => cancelAnimationFrame(drag.current?.frame ?? 0), []);

  function shine(e: PointerEvent, d: Drag) {
    glow.current!.style.transform = `translateX(${e.clientX - d.left + EDGE}px)`;
  }
  function follow(time: number) {
    const d = drag.current;
    if (!d) return;
    const frames = Math.min(4, (time - d.time) / (1000 / 60));
    d.time = time;
    d.at += (d.goal - d.at) * (1 - (1 - PULL) ** frames);
    thumb.current!.style.translate = `${d.at * d.step}px`;
    d.frame = requestAnimationFrame(follow);
  }
  function onPointerDown(e: PointerEvent) {
    if (!e.isPrimary) return;
    // Measured once: measuring during the drag makes the browser lay the page out again.
    const box = dock.current!.getBoundingClientRect();
    const at = TABS.indexOf(tab);
    drag.current = {
      startX: e.clientX,
      left: box.left + EDGE,
      step: (box.width - 2 * EDGE) / TABS.length,
      goal: at,
      at,
      time: 0,
      frame: 0,
      isMoved: false,
    };
    shine(e, drag.current);
    dock.current!.classList.add("press");
  }
  function onPointerMove(e: PointerEvent) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    if (!d.isMoved) {
      if (Math.abs(e.clientX - d.startX) <= 6) return;
      d.isMoved = true;
      dock.current!.setPointerCapture(e.pointerId);
      dock.current!.classList.add("lift");
      d.time = performance.now();
      d.frame = requestAnimationFrame(follow);
    }
    shine(e, d);
    const before = Math.round(d.goal);
    d.goal = Math.max(0, Math.min(TABS.length - 1, (e.clientX - d.left) / d.step - 0.5));
    if (Math.round(d.goal) !== before) haptic("select");
    setOver(Math.round(d.goal));
  }
  function onEnd(e: PointerEvent) {
    const d = drag.current;
    if (!d || !e.isPrimary) return;
    drag.current = null;
    cancelAnimationFrame(d.frame);
    dock.current!.classList.remove("press", "lift");
    if (!d.isMoved) return;
    markSwipe();
    setOver(null);
    const next = e.type === "pointerup" ? TABS[Math.round(d.goal)]! : tab;
    dock.current!.style.setProperty("--x", String(TABS.indexOf(next)));
    thumb.current!.style.translate = "";
    if (next !== tab) goTab(next);
  }
  return {
    over,
    thumb,
    glow,
    handlers: { onPointerDown, onPointerMove, onPointerUp: onEnd, onPointerCancel: onEnd },
  };
}

export function Dock({ isAway }: { isAway: boolean }) {
  const tab = useApp((s) => s.tab);
  const light = useLight("ghost");
  const count = useData((s) => s.needs.length);
  const [shownCount] = usePresence(count || null, 200);
  const ref = useRef<HTMLElement>(null);
  const { over, thumb, glow, handlers } = useDrag(ref, tab);
  const at = over ?? TABS.indexOf(tab);
  useLayoutEffect(() => {
    ref.current?.style.setProperty("--x", String(TABS.indexOf(tab)));
  }, [tab]);
  return (
    <nav
      className="dock"
      ref={ref}
      style={{ "--n": TABS.length } as CSSProperties}
      aria-label="Main menu"
      inert={isAway}
      {...handlers}
    >
      <div className="glass" />
      <div className="shine">
        <i ref={glow} />
      </div>
      <i className="thumb" ref={thumb} />
      {TABS.map((key) => (
        <button
          key={key}
          data-dock={key}
          className={TABS[at] === key ? "on" : ""}
          aria-current={key === tab ? "page" : undefined}
          onClick={() => goTab(key)}
        >
          <span>
            {LOOK[key][1] ? (
              <Icon name={LOOK[key][1]} size={25} />
            ) : (
              <Mark light={light} size={25} isFlat />
            )}
            {key === "needs" && shownCount && <b className={count ? "" : "out"}>{shownCount}</b>}
          </span>
          {LOOK[key][0]}
        </button>
      ))}
    </nav>
  );
}
