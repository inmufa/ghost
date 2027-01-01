import { type RefObject, useEffect, useRef } from "react";
import type { Mic } from "@/features/chat/voice";

const STEP = 6;
const BAR = 3;
const STEP_MS = 70;
const TALL = 26;

/** The sound of the voice as bars that move from right to left. Silence is a row of dots. */
export function VoiceBar({ mic }: { mic: RefObject<Mic | null> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const el = canvas.current;
    const pen = el?.getContext("2d");
    if (!el || !pen) return;
    const { offsetWidth: width, offsetHeight: height } = el;
    el.width = width * devicePixelRatio;
    el.height = height * devicePixelRatio;
    pen.scale(devicePixelRatio, devicePixelRatio);
    pen.fillStyle = getComputedStyle(el).color;
    const levels = Array<number>(Math.ceil(width / STEP) + 2).fill(0);
    let last = performance.now();
    let peak = 0;
    let frame = 0;
    const draw = (now: number) => {
      peak = Math.max(peak, mic.current?.level() ?? 0);
      if (now - last >= STEP_MS) {
        levels.shift();
        levels.push(peak);
        peak = 0;
        last = now - ((now - last) % STEP_MS);
      }
      const shift = ((now - last) / STEP_MS) * STEP;
      pen.clearRect(0, 0, width, height);
      pen.beginPath();
      levels.forEach((level, i) => {
        const tall = BAR + level * (TALL - BAR);
        const x = width - (levels.length - 2 - i) * STEP - shift;
        pen.roundRect(x, (height - tall) / 2, BAR, tall, BAR / 2);
      });
      pen.fill();
      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, [mic]);
  return <canvas ref={canvas} className="voice" aria-hidden="true" />;
}
