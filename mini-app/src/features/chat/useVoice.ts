import { useEffect, useRef, useState } from "react";
import { type Mic, openMic } from "@/features/chat/voice";
import { toast } from "@/features/shell/app-store";
import { haptic } from "@/lib/haptics";

/** Holds the open microphone. `done` gives how long the recording was, in seconds. */
export function useVoice() {
  const mic = useRef<Mic | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  useEffect(() => () => mic.current?.close(), []);

  async function start() {
    try {
      mic.current = await openMic();
      haptic("success");
      setStartedAt(Date.now());
    } catch {
      haptic("error");
      toast("The microphone is not allowed");
    }
  }
  function end() {
    mic.current?.close();
    mic.current = null;
    setStartedAt(null);
  }
  async function done() {
    const length = Math.round((Date.now() - (startedAt ?? Date.now())) / 1000);
    await mic.current?.take();
    end();
    return length;
  }
  return { mic, startedAt, start, cancel: end, done };
}
