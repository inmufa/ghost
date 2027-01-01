import { useEffect, useRef } from "react";
import { Room } from "@/features/chat/Room";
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
import { setBackButton, startTelegram } from "@/lib/telegram";
import { followSystem } from "@/lib/theme";
import { usePresence } from "@/ui/motion";
import { useWide } from "@/ui/useWide";

const SPLASH_MS = 1150;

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
    void startTelegram();
    const stops = [followKeyboard(), followSystem(), followHistory()];
    const splash = document.getElementById("splash");
    const timer = setTimeout(() => splash?.classList.add("out"), SPLASH_MS);
    const gone = setTimeout(() => splash?.remove(), SPLASH_MS + 600);
    return () => {
      stops.forEach((stop) => stop());
      clearTimeout(timer);
      clearTimeout(gone);
    };
  }, []);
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
  const isIn = useData((s) => s.isIn);
  const [door, isLeaving] = usePresence(isIn ? null : "door", 520);
  useStart();
  useBack();
  useTaps();
  useNoPageZoom();
  return (
    <>
      <LensFilter />
      {isIn && <Inside />}
      {door && <Door isLeaving={isLeaving} />}
    </>
  );
}
