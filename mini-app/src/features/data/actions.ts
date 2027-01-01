import { ApiError, CODE, get, post, taskPath, upload } from "@/features/data/api";
import { connect, endTask, leave } from "@/features/data/live";
import { fillTalk, findTask, patchTask, useData } from "@/features/data/store";
import type { Message, Model, Need } from "@/features/data/types";
import { closeSheet, openTask, toast } from "@/features/shell/app-store";
import { haptic } from "@/lib/haptics";

const WORTH_A_RETRY = [CODE.UNREACHABLE, CODE.BROKEN, CODE.NO_MEMORY];

/** True when it worked. Otherwise the owner reads why not, and may try it `again`. */
async function attempt(run: () => Promise<unknown>, again?: () => void): Promise<boolean> {
  try {
    await run();
    return true;
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    haptic("error");
    const canRetry = again && WORTH_A_RETRY.includes(error.code);
    toast(error.message, canRetry ? { label: "Try again", run: again } : undefined);
    if (error.code === CODE.SIGNED_OUT) leave();
    return false;
  }
}

export async function loadTalk(id: string) {
  if (findTask(id)?.talk === "loading") return;
  patchTask(id, () => ({ talk: "loading" }));
  try {
    fillTalk(id, await get<Message[]>(taskPath(id, "talk")));
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    if (error.code === CODE.SIGNED_OUT) leave();
    patchTask(id, () => ({ talk: "failed" }));
  }
}

function sayItWaits(isBusy: boolean | undefined) {
  if (isBusy) toast("It will read this at its next step");
}

export async function send(id: string, text: string, files: File[] = []) {
  const isBusy = findTask(id)?.isWorking;
  const isSent = await attempt(async () => {
    const path = (file: File) => `/api/files?name=${encodeURIComponent(file.name)}`;
    const sent = await Promise.all(files.map((file) => upload<object>(path(file), file)));
    await post(taskPath(id, "send"), { text, files: sent });
  });
  if (isSent) sayItWaits(isBusy);
  return isSent;
}
/** The server writes down what was said, so this takes a while. */
export async function sendVoice(id: string, sound: Blob): Promise<boolean> {
  const isBusy = findTask(id)?.isWorking;
  const isSent = await attempt(
    () => upload(taskPath(id, "voice"), sound),
    () => void sendVoice(id, sound),
  );
  if (isSent) sayItWaits(isBusy);
  return isSent;
}
export const stop = (id: string) => attempt(() => post(taskPath(id, "stop")));

const dropNeed = (id: string) =>
  useData.setState(({ needs }) => ({ needs: needs.filter((n) => n.id !== id) }));

/** The owner's answer to something that waits. `text` is their own words. */
export const settle = (need: Need, isYes: boolean, text = "") =>
  attempt(async () => {
    try {
      await post("/api/needs/settle", { id: need.id, is_yes: isYes, text });
    } catch (error) {
      if (error instanceof ApiError && error.code === CODE.GONE) dropNeed(need.id);
      throw error;
    }
    dropNeed(need.id);
  });

export const startTask = (text: string, folder: string) =>
  attempt(async () => {
    const { id } = await post<{ id: string }>("/api/tasks", { text, folder });
    // Usually it is here already, through the live connection.
    if (!findTask(id)) await connect();
    closeSheet();
    openTask(id);
  });
export const rename = (id: string, name: string) =>
  attempt(async () => {
    await post(taskPath(id, "rename"), { name });
    patchTask(id, () => ({ name }));
  });
export const setModel = (id: string, model: Model) =>
  attempt(async () => {
    await post(taskPath(id, "model"), { model });
    patchTask(id, () => ({ model }));
  });
export const startFresh = (id: string) =>
  attempt(async () => {
    await post(taskPath(id, "fresh"));
    patchTask(id, () => ({ messages: [], talk: "ready" }));
  });
export const closeTask = (id: string) =>
  attempt(async () => {
    await post(taskPath(id, "close"));
    endTask(id);
  });

export const signOut = (id: string) => attempt(() => post("/api/devices/sign-out", { id }));
export const signOutAll = () =>
  attempt(async () => {
    await post("/api/devices/sign-out-all");
    leave();
  });
