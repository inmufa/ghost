import { ApiError, CODE, get } from "@/features/data/api";
import { hasDrafts } from "@/features/data/drafts";
import {
  addMessages,
  dropTask,
  findTask,
  showAll,
  showSignedOut,
  showTask,
  useData,
} from "@/features/data/store";
import type { Card, Message, Snapshot } from "@/features/data/types";
import { closePage, openTask, patchApp, useApp } from "@/features/shell/app-store";
import { startTelegram } from "@/lib/telegram";

const START_WAIT_MS = 10_000;
/** A connection that ends sooner is not worth an instant new one. */
const STABLE_MS = 5000;
/** Hidden for longer than this, a phone has cut the connection without telling the page. */
const HIDDEN_MS = 10_000;
const RETRY_MS = [1000, 2000, 5000, 10_000];

/** What the live connection sends, each only when it changed. */
interface LiveEvents extends Pick<Snapshot, "needs" | "devices" | "projects" | "limits"> {
  state: Snapshot;
  said: { task: string; messages: Message[] };
  task: Card;
  gone: string;
  out: null;
}

let source: EventSource | null = null;
let retry: ReturnType<typeof setTimeout> | undefined;
let fails = 0;
/** The build this page came from. */
let page = "";
/** Only the newest try may change anything. */
let turn = 0;

function hangUp() {
  clearTimeout(retry);
  source?.close();
  source = null;
}

export function leave() {
  turn += 1;
  hangUp();
  patchApp({ task: null, tab: "ghost", isYouOpen: false, sheet: null, popup: null });
  showSignedOut();
}

/** Takes a task that is over off the screen. Safe to call twice. */
export function endTask(id: string) {
  if (!findTask(id)) return;
  if (useApp.getState().task === id) closePage();
  dropTask(id);
}

/** A new build is taken over as soon as nothing typed would be lost. */
function followBuild(now: string) {
  page ||= now;
  const { sheet, popup, isTyping, isHolding } = useApp.getState();
  const isBusy = sheet !== null || popup !== null || isTyping || isHolding || hasDrafts();
  if (now && now !== page && !isBusy) location.reload();
}

function listen() {
  const live = new EventSource("/api/live");
  const on = <K extends keyof LiveEvents>(name: K, run: (data: LiveEvents[K]) => void) =>
    live.addEventListener(name, (e: MessageEvent<string>) =>
      run(JSON.parse(e.data) as LiveEvents[K]),
    );
  on("state", (state) => {
    fails = 0;
    showAll(state);
    useData.setState({ isLive: true });
  });
  on("said", (s) => addMessages(s.task, s.messages));
  on("task", showTask);
  on("gone", endTask);
  on("needs", (needs) => useData.setState({ needs }));
  on("devices", (devices) => useData.setState({ devices }));
  on("projects", (projects) => useData.setState({ projects }));
  on("limits", (limits) => useData.setState({ limits }));
  on("out", leave);
  const startedAt = Date.now();
  live.onerror = () => (Date.now() - startedAt < STABLE_MS ? tryLater() : void connect());
  source = live;
}

function tryLater() {
  hangUp();
  useData.setState(({ phase }) => ({ isLive: false, phase: phase === "in" ? "in" : "away" }));
  retry = setTimeout(() => void connect(), RETRY_MS[Math.min(fails, RETRY_MS.length - 1)]);
  fails += 1;
}

/** The task an Open button in Telegram asks for. */
function openAsked() {
  const url = new URL(location.href);
  const asked = url.searchParams.get("task");
  if (!asked) return;
  url.searchParams.delete("task");
  history.replaceState(history.state, "", url);
  if (asked !== "ghost" && findTask(asked)) openTask(asked);
}

/** Gets everything once, then listens to what changes. Heals a dropped connection too. */
export async function connect() {
  const mine = ++turn;
  hangUp();
  try {
    const state = await get<Snapshot>("/api/state", START_WAIT_MS);
    if (mine !== turn) return;
    showAll(state);
    followBuild(state.page);
    openAsked();
    listen();
  } catch (error) {
    if (mine !== turn) return;
    if (error instanceof ApiError && error.code === CODE.SIGNED_OUT) leave();
    else tryLater();
  }
}

let isStarted = false;
export async function start() {
  if (isStarted) return;
  isStarted = true;
  await startTelegram();
  await connect();
  const again = () => useData.getState().phase !== "out" && void connect();
  window.addEventListener("online", again);
  let hiddenAt = 0;
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) hiddenAt = Date.now();
    else if (!source || Date.now() - hiddenAt > HIDDEN_MS) again();
  });
}
