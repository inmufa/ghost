import type { ReactNode } from "react";
import { type Tab, useApp } from "@/features/shell/app-store";

export function Screen({ name, children }: { name: Tab; children: ReactNode }) {
  const isOn = useApp((s) => s.tab === name);
  const isPeeking = useApp((s) => s.peek === name);
  const isStill = useApp((s) => s.isStill);
  const marks = [isOn && "on", isPeeking && "peek", isStill && "still"].filter(Boolean).join(" ");
  return (
    <section className={`screen ${marks}`} data-tab={name} inert={!isOn}>
      {children}
    </section>
  );
}
