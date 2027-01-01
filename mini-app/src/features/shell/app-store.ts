import { flushSync } from "react-dom";
import { create } from "zustand";
import { haptic } from "@/lib/haptics";
import { isCalm } from "@/ui/motion";

export type Tab = "ghost" | "tasks" | "needs" | "you";
export const TABS: Tab[] = ["ghost", "tasks", "needs", "you"];
export type SheetName = "newTask" | "rename";

interface Toast {
  id: number;
  text: string;
  action?: Action;
}
/** A button inside a toast. */
interface Action {
  label: string;
  run: () => void;
}
/** A question in the middle of the screen, before something that is hard to take back. */
export interface Popup {
  title: string;
  text: string;
  stay: string;
  go: string;
  /** Red, for what cannot be undone. */
  isBad?: boolean;
  onYes: () => void;
}
interface App {
  tab: Tab;
  /** The next tab while a finger drags it in. */
  peek: Tab | null;
  /** A tab that arrived with the finger must not play its entrance again. */
  isStill: boolean;
  isTyping: boolean;
  /** A recording that a reload would lose. */
  isHolding: boolean;
  sheet: SheetName | null;
  popup: Popup | null;
  /** What "back" does first: closes a menu. */
  stepBack: (() => void) | null;
  /** The task whose chat is open. Null is the chat with Ghost itself. */
  task: string | null;
  /** The settings window on a computer. */
  isYouOpen: boolean;
  toast: Toast | null;
}
export const useApp = create<App>(() => ({
  tab: "ghost",
  peek: null,
  isStill: false,
  isTyping: false,
  isHolding: false,
  sheet: null,
  popup: null,
  stepBack: null,
  task: null,
  isYouOpen: false,
  toast: null,
}));
export const patchApp = useApp.setState;

export const openSheet = (sheet: SheetName) => patchApp({ sheet });
export const closeSheet = () => patchApp({ sheet: null });
export const openPopup = (popup: Popup) => patchApp({ popup });
export const closePopup = () => patchApp({ popup: null });

const SHORTEST_MS = 1900;
const LETTER_MS = 65;
const ACTION_MS = 9000;
let toastTimer: ReturnType<typeof setTimeout> | undefined;
export function toast(text: string, action?: Action) {
  clearTimeout(toastTimer);
  patchApp({ toast: { id: Date.now(), text, action } });
  const wait = action ? ACTION_MS : Math.max(SHORTEST_MS, text.length * LETTER_MS);
  toastTimer = setTimeout(() => patchApp({ toast: null }), wait);
}

export function copyText(text: string) {
  navigator.clipboard.writeText(text).then(
    () => {
      haptic("success");
      toast("Copied");
    },
    () => {
      haptic("error");
      toast("Copying is blocked here");
    },
  );
}

const screenOf = (tab: Tab) => document.querySelector<HTMLElement>(`.screen[data-tab=${tab}]`);

export function goTab(tab: Tab, isStill = false) {
  const { tab: now } = useApp.getState();
  if (tab === now) {
    const list = tab === "ghost" ? null : screenOf(tab);
    list?.scrollTo({ top: 0, behavior: isCalm() ? "auto" : "smooth" });
    return;
  }
  const way = TABS.indexOf(tab) > TABS.indexOf(now) ? "36px" : "-36px";
  document.body.style.setProperty("--tx", way);
  flushSync(() => patchApp({ tab, isStill, peek: null }));
}

const WIDE = "(min-width: 1000px)";
export const isWide = () => matchMedia(WIDE).matches;
export function watchWide(run: () => void) {
  const media = matchMedia(WIDE);
  media.addEventListener("change", run);
  return () => media.removeEventListener("change", run);
}

/** On a phone an open task is a real step in the browser's history, so every back gesture closes it. */
export function openTask(task: string | null) {
  const { task: now } = useApp.getState();
  if (task === now) return;
  if (!isWide() && task && !now) history.pushState({ isPage: true }, "");
  patchApp({ task });
}
export function closePage() {
  if (!useApp.getState().task) return;
  if (!isWide() && (history.state as { isPage?: boolean } | null)?.isPage) history.back();
  else patchApp({ task: null });
}
export function followHistory() {
  const close = () => patchApp({ task: null });
  window.addEventListener("popstate", close);
  return () => window.removeEventListener("popstate", close);
}
