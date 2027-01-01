import { useEffect, useRef, useState } from "react";
import { type Mic, openMic } from "@/features/chat/voice";
import { patchApp, toast } from "@/features/shell/app-store";
import { haptic } from "@/lib/haptics";

const LONGEST_MS = 120_000;

/** Records the owner and hands the sound to `onDone`, at the latest after two minutes. */
export function useVoice(onDone: (sound: Blob) => Promise<unknown>) {
  const mic = useRef<Mic | null>(null);
  const limit = useRef<ReturnType<typeof setTimeout>>(undefined);
  const [phase, setPhase] = useState<"idle" | "talking" | "writing">("idle");

  function letGo() {
    clearTimeout(limit.current);
    mic.current?.close();
    mic.current = null;
  }
  useEffect(
    () => () => {
      letGo();
      patchApp({ isHolding: false });
    },
    [],
  );

  function end() {
    letGo();
    setPhase("idle");
    patchApp({ isHolding: false });
  }
  async function start() {
    try {
      mic.current = await openMic();
      haptic("success");
      setPhase("talking");
      patchApp({ isHolding: true });
      limit.current = setTimeout(() => void finish(), LONGEST_MS);
    } catch {
      haptic("error");
      toast("The microphone is not allowed");
    }
  }
  async function finish() {
    const sound = await mic.current?.take();
    letGo();
    setPhase("writing");
    if (sound) await onDone(sound);
    end();
  }
  return { mic, phase, start, finish, cancel: end };
}
