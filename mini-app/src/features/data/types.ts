/** What the visor shows: nothing to do, a run in progress, or something that waits for the owner. */
export type Light = "idle" | "working" | "needs";

export interface Message {
  id: string;
  from: "me" | "ghost";
  text: string;
  /** The long part of an answer. It stays folded until it is opened. */
  details?: string;
  files?: string[];
  at: number;
  /** When it came in live, by this device's clock. */
  cameAt?: number;
}
/** A task as the server sends it. */
export interface Card extends Omit<Task, "messages" | "talk"> {
  last: Message | null;
}
export interface Task {
  id: string;
  name: string;
  folder: string;
  isWorking: boolean;
  /** What the run is doing right now, in plain words. */
  step: string;
  startedAt: number;
  model: Model;
  /** Only the newest one until the chat is opened. */
  messages: Message[];
  talk: Talk;
}
/** How much of a chat is here. */
export type Talk = "none" | "loading" | "ready" | "failed";
export type Model = "opus" | "sonnet" | "haiku";
export const MODELS: { value: Model; label: string }[] = [
  { value: "opus", label: "Opus" },
  { value: "sonnet", label: "Sonnet" },
  { value: "haiku", label: "Haiku" },
];

interface NeedBase {
  id: string;
  task: string;
  at: number;
  title: string;
}
export type Need = NeedBase &
  (
    | { kind: "question"; options: string[] }
    | { kind: "suggestion"; details?: string }
    | { kind: "allow"; details?: string }
    | { kind: "push"; changes: string[] }
    | { kind: "draft"; to: string; text: string }
    | { kind: "device"; code: string }
    | { kind: "plan"; details?: string }
    | { kind: "followup"; details?: string }
    | { kind: "limit"; details?: string; options: string[] }
  );

export interface Device {
  id: string;
  name: string;
  seen: number;
}
export interface Limit {
  id: string;
  name: string;
  /** Used so far, percent. */
  used: number;
  /** Zero when it is not known. */
  resetsAt: number;
}
/** Everything the server tells a page that connects. */
export interface Snapshot {
  tasks: Card[];
  needs: Need[];
  devices: Device[];
  projects: string[];
  limits: Limit[];
  thisDevice: string;
  /** What this computer cannot do; empty on the Mac. */
  away: string[];
  /** Changes with every new build of the app. */
  page: string;
}
