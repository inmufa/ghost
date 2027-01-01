import { Fragment, useEffect, useLayoutEffect, useRef, useState } from "react";
import { Mark, Visor } from "@/features/brand/Mark";
import { Word } from "@/features/brand/Word";
import { Composer } from "@/features/chat/Composer";
import { RoomMenu } from "@/features/chat/RoomMenu";
import { Said } from "@/features/chat/Said";
import { Working } from "@/features/chat/Working";
import { loadTalk, send } from "@/features/data/actions";
import { useLight, useTask } from "@/features/data/store";
import type { Message, Task } from "@/features/data/types";
import { Needs } from "@/features/needs/Needs";
import { closePage } from "@/features/shell/app-store";
import { useMenu } from "@/features/shell/useMenu";
import { dayOf } from "@/lib/time";
import { Icon } from "@/ui/Icon";
import { isCalm, usePresence } from "@/ui/motion";
import { useWide } from "@/ui/useWide";

const NEAR = 120;
const IDEAS = ["What is going on?", "What needs me?", "How much of the limit is left?"];

/** Keeps the list at its end while the owner reads there, and leaves it alone otherwise. */
function useEnd(last: Message | undefined) {
  const list = useRef<HTMLDivElement>(null);
  const isNear = useRef(true);
  const lastTop = useRef(0);
  const [isAway, setAway] = useState(false);
  const toEnd = (isSmooth = true) =>
    list.current?.scrollTo({
      top: list.current.scrollHeight,
      behavior: isSmooth && !isCalm() ? "smooth" : "auto",
    });
  useLayoutEffect(() => {
    const el = list.current;
    if (!el) return;
    toEnd(false);
    // Folds and a growing field change the height little by little.
    const sizes = new ResizeObserver(() => isNear.current && toEnd(false));
    sizes.observe(el.firstElementChild!);
    sizes.observe(el);
    return () => sizes.disconnect();
  }, []);
  useLayoutEffect(() => {
    if (last?.from === "me") isNear.current = true;
    // A chat that just loaded opens at its end. Only what comes in live moves there.
    if (isNear.current) toEnd(last?.cameAt !== undefined);
  }, [last]);
  function onScroll() {
    const el = list.current!;
    // A list that grows also ends up away from its end. Only a move up means the owner reads there.
    const isUp = el.scrollTop < lastTop.current - 1;
    lastTop.current = el.scrollTop;
    if (el.scrollHeight - el.scrollTop - el.clientHeight < NEAR) isNear.current = true;
    else if (isUp) isNear.current = false;
    setAway(!isNear.current);
  }
  return { list, isAway, toEnd, onScroll };
}

function Empty({ task }: { task: Task }) {
  const [isAsking, setAsking] = useState(false);
  async function ask(idea: string) {
    setAsking(true);
    await send(task.id, idea);
    setAsking(false);
  }
  return (
    <div className="empty">
      <Mark light="idle" size={92} />
      <h2>What should I do?</h2>
      {task.id === "ghost" && (
        <div className="ideas">
          {IDEAS.map((idea) => (
            <button key={idea} className="chip" disabled={isAsking} onClick={() => void ask(idea)}>
              {idea}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Stands above the newest message while the rest of the chat is on its way. */
function Older({ task }: { task: Task }) {
  if (task.talk === "failed") {
    return (
      <div className="older" role="alert">
        <p>The chat did not load</p>
        <button className="chip" onClick={() => void loadTalk(task.id)}>
          Try again
        </button>
      </div>
    );
  }
  if (task.talk === "ready" || task.messages.length > 1) return null;
  return (
    <div className="ghosted" role="status" aria-label="Loading the chat">
      {["62%", "88%", "74%", "40%"].map((width) => (
        <i key={width} style={{ width }} />
      ))}
    </div>
  );
}

function Head({ task, isPage }: { task: Task; isPage: boolean }) {
  const menu = useMenu();
  const light = useLight(task.id);
  const isWideNow = useWide();
  const dots = (
    <button
      className="rnd clear"
      aria-label="More"
      aria-haspopup="menu"
      onClick={(e) => menu.open(e.currentTarget)}
    >
      <Icon name="dots" size={22} />
    </button>
  );
  if (!isPage && !isWideNow) {
    return (
      <header className="crest">
        <button aria-haspopup="menu" onClick={(e) => menu.open(e.currentTarget)}>
          <Mark light={light} size={30} />
          <Word height={13} />
        </button>
        <RoomMenu task={task} menu={menu} />
      </header>
    );
  }
  return (
    <header className="rhead">
      {isPage && (
        <button className="rnd clear" aria-label="Back" onClick={closePage}>
          <span className="turned">
            <Icon name="down" size={22} />
          </span>
        </button>
      )}
      <div className="rname">
        <h1>{task.id === "ghost" ? "Main chat" : task.name}</h1>
        <small>
          <Visor light={light} />
          <span>{task.folder}</span>
        </small>
      </div>
      {dots}
      <RoomMenu task={task} menu={menu} />
    </header>
  );
}

/** The chat of one session: Ghost itself or a task. */
export function Room({ id, isPage = false }: { id: string; isPage?: boolean }) {
  const task = useTask(id);
  const isWideNow = useWide();
  const messages = task?.messages ?? [];
  const talk = task?.talk;
  useEffect(() => {
    if (talk === "none") void loadTalk(id);
  }, [id, talk]);
  const { list, isAway, toEnd, onScroll } = useEnd(messages.at(-1));
  // A closed task stays on the screen without its data while the page slides away.
  const [shown] = usePresence(task ?? null, 600);
  if (!shown) return null;
  return (
    <section className={isPage ? "room page" : "room"} data-lift aria-label={shown.name}>
      <div className="talk" data-end ref={list} onScroll={onScroll}>
        <div className="lane">
          <Older task={shown} />
          {shown.talk === "ready" && shown.messages.length === 0 && !shown.isWorking && (
            <Empty task={shown} />
          )}
          {shown.messages.map((m, i) => {
            const day = dayOf(m.at);
            const before = shown.messages[i - 1];
            return (
              <Fragment key={m.id}>
                {(!before || dayOf(before.at) !== day) && <p className="day">{day}</p>}
                <Said message={m} />
              </Fragment>
            );
          })}
          {!isWideNow && isPage && <Needs task={id} />}
          <Working task={shown} />
        </div>
      </div>
      <Head task={shown} isPage={isPage} />
      <button
        className={isAway ? "rnd clear toend on" : "rnd clear toend"}
        aria-label="To the newest message"
        inert={!isAway}
        onClick={() => toEnd()}
      >
        <Icon name="down" size={22} />
      </button>
      <Composer key={id} id={id} name={shown.name} isWorking={shown.isWorking} />
    </section>
  );
}
