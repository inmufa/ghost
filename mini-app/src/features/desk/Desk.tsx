import { Mark, Visor } from "@/features/brand/Mark";
import { Word } from "@/features/brand/Word";
import { Room } from "@/features/chat/Room";
import { useData, useLight } from "@/features/data/store";
import { Needs } from "@/features/needs/Needs";
import { openSheet, openTask, patchApp, useApp } from "@/features/shell/app-store";
import { TaskList } from "@/features/tasks/TaskList";
import { You } from "@/features/you/You";
import { Icon } from "@/ui/Icon";
import { usePainted, usePresence } from "@/ui/motion";

function Left() {
  const light = useLight("ghost");
  const isGhost = useApp((s) => s.task === null);
  const short = useData((s) => s.limits.find((l) => l.id === "five_hour"));
  return (
    <aside className="left">
      <header className="lockup">
        <Mark light={light} size={34} />
        <Word height={14} />
        <button className="rnd clear" aria-label="New task" onClick={() => openSheet("newTask")}>
          <Icon name="plus" size={20} />
        </button>
      </header>
      <button
        className={isGhost ? "row on main" : "row main"}
        aria-current={isGhost ? "page" : undefined}
        onClick={() => openTask(null)}
      >
        <Visor light={light} />
        <span>
          <b>Main chat</b>
          <small>Ask for anything here</small>
        </span>
      </button>
      <TaskList />
      <button className="row foot" onClick={() => patchApp({ isYouOpen: true })}>
        <Icon name="settings" size={21} />
        <span>
          <b>Settings</b>
          {short && (
            <small>{Math.max(0, 100 - Math.round(short.used))}% of the 5-hour limit left</small>
          )}
        </span>
      </button>
    </aside>
  );
}

function YouWindow() {
  const isOpen = useApp((s) => s.isYouOpen);
  const [shown] = usePresence(isOpen || null, 300);
  const isOn = usePainted(isOpen);
  const close = () => patchApp({ isYouOpen: false });
  if (!shown) return null;
  return (
    <>
      <div className={isOn ? "behindwin on" : "behindwin"} onClick={close} />
      <div
        className={isOn ? "window on" : "window"}
        role="dialog"
        aria-modal="true"
        aria-label="Settings"
        inert={!isOpen}
      >
        <header className="shead">
          <h2>Settings</h2>
          <button className="rnd" aria-label="Close" onClick={close}>
            <Icon name="x" size={19} />
          </button>
        </header>
        <div className="winbody">
          <You />
        </div>
      </div>
    </>
  );
}

/** The computer: tasks, the chat, and what waits for the owner. */
export function Desk() {
  const task = useApp((s) => s.task) ?? "ghost";
  const count = useData((s) => s.needs.length);
  return (
    <div className={count ? "desk" : "desk quiet"}>
      <Left />
      <Room key={task} id={task} />
      <aside className="side" inert={count === 0}>
        <div>
          <h2>
            Needs you <b>{count}</b>
          </h2>
          <Needs />
        </div>
      </aside>
      <YouWindow />
    </div>
  );
}
