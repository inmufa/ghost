import { useMemo, useState } from "react";
import { Visor } from "@/features/brand/Mark";
import { lightOf, useData } from "@/features/data/store";
import type { Light, Need, Task } from "@/features/data/types";
import { openTask, useApp } from "@/features/shell/app-store";
import { shortTime } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { useGlide, useLeaving } from "@/ui/useLeaving";

const RANK: Record<Light, number> = { needs: 0, working: 1, idle: 2 };
const lastAt = (task: Task) => task.messages.at(-1)?.at ?? 0;
const plain = (text: string) => text.replace(/[*`#]/g, "").replace(/\s+/g, " ");

function lineOf(task: Task, needs: Need[], light: Light) {
  if (light === "needs") return needs.find((n) => n.task === task.id)!.title;
  return light === "working" ? task.step : plain(task.messages.at(-1)?.text ?? "");
}

function Row({ task, needs }: { task: Task; needs: Need[] }) {
  const light = lightOf({ tasks: [task], needs }, task.id);
  const isOpen = useApp((s) => s.task === task.id);
  const at = lastAt(task);
  return (
    <button
      className={isOpen ? "row on" : "row"}
      aria-current={isOpen ? "page" : undefined}
      onClick={() => openTask(task.id)}
    >
      <Visor light={light} />
      <span>
        <b>{task.name}</b>
        <small>{lineOf(task, needs, light)}</small>
      </span>
      <time>{light === "working" ? "Now" : at > 0 && shortTime(at)}</time>
    </button>
  );
}

/** Every task, those that wait for the owner first. */
export function TaskList() {
  const tasks = useData((s) => s.tasks);
  const needs = useData((s) => s.needs);
  const [query, setQuery] = useState("");
  const sorted = useMemo(() => {
    const words = query.trim().toLowerCase();
    const rank = (t: Task) => RANK[lightOf({ tasks, needs }, t.id)];
    return tasks
      .filter((t) => t.id !== "ghost" && `${t.name} ${t.folder}`.toLowerCase().includes(words))
      .sort((a, b) => rank(a) - rank(b) || lastAt(b) - lastAt(a));
  }, [tasks, needs, query]);
  const shown = useLeaving(sorted);
  const list = useGlide<HTMLUListElement>(sorted.map((t) => t.id).join());
  return (
    <>
      <label className="find">
        <Icon name="search" size={19} />
        <input
          type="search"
          value={query}
          placeholder="Find a task"
          aria-label="Find a task"
          onChange={(e) => setQuery(e.target.value)}
        />
      </label>
      <ul className="rows" ref={list}>
        {shown.map(({ item, isLeaving }) => (
          <li key={item.id} className={isLeaving ? "fold" : "fold open"} inert={isLeaving}>
            <div>
              <Row task={item} needs={needs} />
            </div>
          </li>
        ))}
      </ul>
      <Fold isOpen={sorted.length === 0}>
        <p className="nothing">{query ? "No task with this name" : "No tasks yet"}</p>
      </Fold>
    </>
  );
}
