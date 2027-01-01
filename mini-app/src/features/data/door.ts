import { ApiError, CODE, post } from "@/features/data/api";
import { connect } from "@/features/data/live";
import { telegram } from "@/lib/telegram";

const ASK_MS = 2000;
export const MIN_LENGTH = 14;

type Pass = { state: "allowed" } | { state: "waiting"; code: string };

const proof = () => ({
  init_data: telegram()?.initData ?? "",
  is_framed: window.parent !== window,
});

export type Entry = { form: "keys" | "first" } | { form: "elsewhere"; bot: string };

/** Which way in to show. While there is no password, a plain browser is sent to Telegram. */
export async function entry(): Promise<Entry> {
  const told = await post<{ is_free: boolean; bot?: string }>("/api/door/first", proof());
  if (!told.is_free) return { form: "keys" };
  return proof().init_data ? { form: "first" } : { form: "elsewhere", bot: told.bot ?? "" };
}
export async function chooseFirst(login: string, password: string) {
  await post<Pass>("/api/door/first", { login, password, ...proof() });
  await connect();
}

/** The number to compare when another device has to say yes, or null when the way is open. */
export async function signIn(login: string, password: string): Promise<string | null> {
  const pass = await post<Pass>("/api/door/keys", {
    login,
    password,
    ...proof(),
  });
  if (pass.state === "waiting") return pass.code;
  await connect();
  return null;
}

export const isWrongKeys = (error: unknown) =>
  error instanceof ApiError && error.code === CODE.WRONG_KEYS;
export const isAlreadySet = (error: unknown) =>
  error instanceof ApiError && error.code === CODE.PASSWORD_SET;
export const wordsOf = (error: unknown) =>
  error instanceof ApiError ? error.message : "Something broke. Try again.";

/** Asks until the owner answers on another device. Returns a stop. */
export function waitForYes(onRefused: () => void) {
  let isOver = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  async function ask() {
    let state = "waiting";
    try {
      state = (await post<{ state: string }>("/api/door/enter")).state;
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
    }
    // Checked on purpose after the answer: a yes that came in late still counts.
    if (state === "allowed") return void connect();
    if (isOver) return;
    if (state === "refused") onRefused();
    else timer = setTimeout(() => void ask(), ASK_MS);
  }
  timer = setTimeout(() => void ask(), ASK_MS);
  return () => {
    isOver = true;
    clearTimeout(timer);
  };
}
