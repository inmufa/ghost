import { create } from "zustand";
import type {
  Card,
  Device,
  Light,
  Limit,
  Message,
  Need,
  Snapshot,
  Task,
} from "@/features/data/types";

/** "away" means the server did not answer yet, "out" that the owner has to sign in. */
export type Phase = "starting" | "away" | "out" | "in";

interface Data {
  phase: Phase;
  /** False while changes do not come in. */
  isLive: boolean;
  tasks: Task[];
  needs: Need[];
  limits: Limit[];
  devices: Device[];
  thisDevice: string;
  away: string[];
  projects: string[];
}
const NOTHING = { tasks: [], needs: [], limits: [], devices: [], thisDevice: "", projects: [], away: [] };
export const useData = create<Data>(() => ({ phase: "starting", isLive: true, ...NOTHING }));
const { setState } = useData;

export const findTask = (id: string) => useData.getState().tasks.find((t) => t.id === id);
export const useTask = (id: string) => useData((s) => s.tasks.find((t) => t.id === id));
export function lightOf({ tasks, needs }: Pick<Data, "tasks" | "needs">, id: string): Light {
  const isWorking = tasks.find((t) => t.id === id)?.isWorking;
  // Ghost itself speaks for every task, so its own work comes before what waits elsewhere.
  if (id === "ghost" && isWorking) return "working";
  const isWaiting = id === "ghost" ? needs.length > 0 : needs.some((n) => n.task === id);
  if (isWaiting) return "needs";
  return isWorking ? "working" : "idle";
}
export const useLight = (id: string) => useData((s) => lightOf(s, id));

export const patchTask = (id: string, change: (task: Task) => Partial<Task>) =>
  setState(({ tasks }) => ({
    tasks: tasks.map((t) => (t.id === id ? { ...t, ...change(t) } : t)),
  }));

/** The card brings only the newest message, an opened chat keeps the others. */
function taskOf({ last, ...card }: Card, before: Task | undefined): Task {
  if (!last) return { ...card, messages: [], talk: "ready" };
  if (!before || before.talk === "none") return { ...card, messages: [last], talk: "none" };
  const isComplete = before.messages.some((m) => m.id === last.id);
  const talk = isComplete || before.talk !== "ready" ? before.talk : "none";
  return { ...card, messages: before.messages, talk };
}

export const showTask = (card: Card) =>
  setState(({ tasks }) => {
    const before = tasks.find((t) => t.id === card.id);
    const task = taskOf(card, before);
    return { tasks: before ? tasks.map((t) => (t === before ? task : t)) : [...tasks, task] };
  });
export const dropTask = (id: string) =>
  setState(({ tasks }) => ({ tasks: tasks.filter((t) => t.id !== id) }));

/** New messages of a chat that is open here. The others get them when they are opened. */
export const addMessages = (id: string, said: Message[]) =>
  patchTask(id, ({ messages, talk }) => {
    if (talk === "none") return {};
    const known = new Set(messages.map((m) => m.id));
    const cameAt = Date.now();
    const fresh = said.filter((m) => !known.has(m.id)).map((m) => ({ ...m, cameAt }));
    return fresh.length ? { messages: [...messages, ...fresh] } : {};
  });

/** A whole chat from the server. What came in live after it was read stays. */
export const fillTalk = (id: string, talk: Message[]) =>
  patchTask(id, ({ messages }) => {
    const known = new Set(talk.map((m) => m.id));
    const end = talk.at(-1)?.at ?? 0;
    const later = messages.filter((m) => !known.has(m.id) && m.at > end);
    return { messages: [...talk, ...later], talk: "ready" };
  });

export const showAll = ({ tasks: cards, needs, devices, projects, limits, thisDevice, away }: Snapshot) =>
  setState(({ tasks }) => ({
    needs,
    devices,
    projects,
    limits,
    thisDevice,
    away,
    tasks: cards.map((card) => {
      const before = tasks.find((t) => t.id === card.id);
      const task = taskOf(card, before);
      // A chat that could not load gets another try with every new connection.
      return task.talk === "failed" ? { ...task, talk: "none" } : task;
    }),
    phase: "in",
  }));
export const showSignedOut = () => setState({ ...NOTHING, phase: "out", isLive: true });
