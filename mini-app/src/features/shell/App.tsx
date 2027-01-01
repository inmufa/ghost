import { useEffect, useRef, useState } from "react";
import { Room } from "@/features/chat/Room";
import { start } from "@/features/data/live";
import { useData } from "@/features/data/store";
import { Desk } from "@/features/desk/Desk";
import { Door } from "@/features/door/Door";
import { NeedsPage } from "@/features/needs/NeedsPage";
import {
  closePage,
  closePopup,
  closeSheet,
  followHistory,
  patchApp,
  useApp,
} from "@/features/shell/app-store";
import { Dock } from "@/features/shell/Dock";
import { InnerPage } from "@/features/shell/InnerPage";
import { LensFilter } from "@/features/shell/LensFilter";
import { OfflinePill } from "@/features/shell/OfflinePill";
import { Popup } from "@/features/shell/Popup";
import { Screen } from "@/features/shell/Screen";
import { Sheet } from "@/features/shell/Sheet";
import { ToastBar } from "@/features/shell/ToastBar";
import { useNoPageZoom } from "@/features/shell/useNoPageZoom";
import { useTabSwipe } from "@/features/shell/useTabSwipe";
import { useTaps } from "@/features/shell/useTaps";
import { NewTask, Rename } from "@/features/tasks/TaskSheets";
import { TasksPage } from "@/features/tasks/TasksPage";
import { You } from "@/features/you/You";
import { followKeyboard } from "@/lib/keyboard";
import { setBackButton } from "@/lib/telegram";
import { followSystem } from "@/lib/theme";
import { usePresence } from "@/ui/motion";
import { useWide } from "@/ui/useWide";

const SPLASH_MS = 1150;
const SPLASH_OUT_MS = 600;

/** One step back: closes what is on top. */
function stepBack() {
  const { popup, stepBack: first, sheet, isYouOpen } = useApp.getState();
  if (popup) closePopup();
  else if (first) first();
  else if (sheet) closeSheet();
  else if (isYouOpen) patchApp({ isYouOpen: false });
  else return false;
  return true;
}

function useBack() {
  const hasBack = useApp((s) => Boolean(s.popup ?? s.stepBack ?? s.sheet ?? s.task));
  useEffect(() => {
    setBackButton(hasBack ? () => stepBack() || closePage() : null);
  }, [hasBack]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && stepBack();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);
}

function useStart() {
  useEffect(() => {
    void start();
    const stops = [followKeyboard(), followSystem(), followHistory()];
    return () => stops.forEach((stop) => stop());
  }, []);
}

/** The logo stays until its entrance is over and there is something to show behind it. */
function useSplash(isReady: boolean) {
  const [isOver, setOver] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setOver(true), SPLASH_MS);
    return () => clearTimeout(timer);
  }, []);
  useEffect(() => {
    if (!isOver || !isReady) return;
    const splash = document.getElementById("splash");
    splash?.classList.add("out");
    setTimeout(() => splash?.remove(), SPLASH_OUT_MS);
  }, [isOver, isReady]);
}

function Phone() {
  const app = useRef<HTMLDivElement>(null);
  const isAway = useApp((s) => s.task !== null || s.isTyping);
  useTabSwipe(app);
  return (
    <>
      <div id="app" ref={app}>
        <Screen name="ghost">
          <Room id="ghost" />
        </Screen>
        <Screen name="tasks">
          <TasksPage />
        </Screen>
        <Screen name="needs">
          <NeedsPage />
        </Screen>
        <Screen name="you">
          <div className="sheetless">
            <h1 className="title">You</h1>
            <You />
          </div>
        </Screen>
      </div>
      <Dock isAway={isAway} />
      <InnerPage appRef={app} render={(id) => <Room key={id} id={id} isPage />} />
    </>
  );
}

function Inside() {
  const isWide = useWide();
  const isTyping = useApp((s) => s.isTyping);
  useEffect(() => void document.body.classList.toggle("typing", isTyping), [isTyping]);
  return (
    <>
      {isWide ? <Desk /> : <Phone />}
      <Sheet views={{ newTask: ["New task", <NewTask />], rename: ["Rename", <Rename />] }} />
      <Popup />
      <ToastBar />
      <OfflinePill />
    </>
  );
}

export function App() {
  const phase = useData((s) => s.phase);
  const isOutside = phase === "out" || phase === "away";
  const [door, isLeaving] = usePresence(isOutside ? phase : null, 520);
  useStart();
  useSplash(phase !== "starting");
  useBack();
  useTaps();
  useNoPageZoom();
  return (
    <>
      <LensFilter />
      {phase === "in" && <Inside />}
      {door && <Door isAway={door === "away"} isLeaving={isLeaving} />}
    </>
  );
}
