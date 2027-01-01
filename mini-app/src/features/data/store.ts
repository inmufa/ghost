import { create } from "zustand";
import { openTask, patchApp, toast } from "@/features/shell/app-store";
import { ANSWER, DEVICES, LIMITS, NEEDS, STEPS, TASKS } from "@/features/data/sample";
import type { Device, Light, Limit, Message, Model, Need, Task } from "@/features/data/types";

interface Data {
  /** False until the door lets the owner in. */
  isIn: boolean;
  tasks: Task[];
  needs: Need[];
  limits: Limit[];
  devices: Device[];
}
export const useData = create<Data>(() => ({
  isIn: !new URLSearchParams(location.search).has("door"),
  tasks: TASKS,
  needs: NEEDS,
  limits: LIMITS,
  devices: DEVICES,
}));
const { setState, getState } = useData;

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

const patchTask = (id: string, change: (task: Task) => Partial<Task>) =>
  setState(({ tasks }) => ({
    tasks: tasks.map((t) => (t.id === id ? { ...t, ...change(t) } : t)),
  }));
const addMessage = (id: string, message: Pick<Message, "from" | "text" | "files" | "details">) =>
  patchTask(id, (t) => ({
    messages: [...t.messages, { ...message, id: crypto.randomUUID(), at: Date.now() }],
  }));

const STEP_MS = 1600;
const timers = new Map<string, ReturnType<typeof setTimeout>>();

function work(id: string, at = 0) {
  clearTimeout(timers.get(id));
  const step = STEPS[at];
  if (step === undefined) {
    patchTask(id, () => ({ isWorking: false, step: "" }));
    addMessage(id, { from: "ghost", text: ANSWER });
    return;
  }
  patchTask(id, (t) => ({
    isWorking: true,
    step,
    startedAt: at ? t.startedAt : Date.now(),
  }));
  timers.set(
    id,
    setTimeout(() => work(id, at + 1), STEP_MS),
  );
}

export function send(id: string, text: string, files: string[] = []) {
  const isBusy = getState().tasks.find((t) => t.id === id)?.isWorking;
  addMessage(id, { from: "me", text, files });
  if (isBusy) toast("It will read this at its next step");
  else work(id);
}
export function stop(id: string) {
  clearTimeout(timers.get(id));
  patchTask(id, () => ({ isWorking: false, step: "" }));
  addMessage(id, { from: "ghost", text: "Stopped. What is done so far stays." });
}

/** Takes the card away. `text` is what the owner answered, and the task goes on with it. */
export function settle(need: Need, text: string | null) {
  setState(({ needs }) => ({ needs: needs.filter((n) => n.id !== need.id) }));
  if (text) send(need.task, text);
}

export function startTask(text: string, folder: string) {
  const id = crypto.randomUUID();
  const words = text.split(/\s+/).slice(0, 4).join(" ");
  const task: Task = {
    id,
    name: words.charAt(0).toUpperCase() + words.slice(1),
    folder,
    isWorking: false,
    step: "",
    startedAt: 0,
    model: "sonnet",
    messages: [],
  };
  setState(({ tasks }) => ({ tasks: [...tasks, task] }));
  send(id, text);
  openTask(id);
}
export const rename = (id: string, name: string) => patchTask(id, () => ({ name }));
export const setModel = (id: string, model: Model) => patchTask(id, () => ({ model }));
export function startFresh(id: string) {
  clearTimeout(timers.get(id));
  patchTask(id, () => ({ messages: [], isWorking: false, step: "" }));
}
export function closeTask(id: string) {
  clearTimeout(timers.get(id));
  setState(({ tasks, needs }) => ({
    tasks: tasks.filter((t) => t.id !== id),
    needs: needs.filter((n) => n.task !== id),
  }));
}
export const signOut = (id: string) =>
  setState(({ devices }) => ({ devices: devices.filter((d) => d.id !== id) }));
export function signOutAll() {
  patchApp({ task: null, tab: "ghost", isYouOpen: false });
  setState({ isIn: false });
}
export const letIn = () => setState({ isIn: true });
