import { useEffect, useState } from "react";
import { Visor } from "@/features/brand/Mark";
import type { Task } from "@/features/data/types";
import { runTime } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { useFadeOn, usePresence } from "@/ui/motion";

function Clock({ from }: { from: number }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  return <time>{runTime(from, now)}</time>;
}

/** What the run is doing right now. */
export function Working({ task }: { task: Task }) {
  const [step] = usePresence(task.isWorking ? task.step : null, 320);
  const text = useFadeOn<HTMLSpanElement>(step, "translateY(8px)", 300);
  return (
    <Fold isOpen={task.isWorking}>
      <div className="working" role="status">
        <Visor light="working" />
        <span ref={text}>{step}</span>
        {step !== null && <Clock from={task.startedAt} />}
      </div>
    </Fold>
  );
}
