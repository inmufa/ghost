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
  messages: Message[];
}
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
    | { kind: "suggestion" }
    | { kind: "allow"; details?: string }
    | { kind: "push"; changes: string[] }
    | { kind: "draft"; to: string; text: string }
  );

export interface Device {
  id: string;
  name: string;
  seen: string;
  isThis?: boolean;
}
export interface Limit {
  id: string;
  name: string;
  /** Used so far, percent. */
  used: number;
  resets: string;
}
