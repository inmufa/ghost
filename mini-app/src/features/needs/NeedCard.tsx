import { type SyntheticEvent, useState } from "react";
import { settle } from "@/features/data/actions";
import { useTask } from "@/features/data/store";
import type { Need } from "@/features/data/types";
import { goTab, openPopup, openTask, toast } from "@/features/shell/app-store";
import { shortTime } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";

/** Sends the owner's yes or no. True when the server has it. */
type Answer = (isYes: boolean, text?: string) => Promise<boolean>;
interface Of<K extends Need["kind"]> {
  need: Extract<Need, { kind: K }>;
  answer: Answer;
}

/** Answers as short as a number stand in even rows, up to five in each. */
function inRow(options: string[]) {
  if (options.some((option) => option.length > 5)) return undefined;
  return Math.ceil(options.length / Math.ceil(options.length / 5));
}

function Question({ need, answer }: Of<"question">) {
  const [text, setText] = useState("");
  function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (text.trim()) void answer(true, text.trim());
  }
  return (
    <>
      <div className="choices" data-row={inRow(need.options)}>
        {need.options.map((option) => (
          <button key={option} className="go in" onClick={() => void answer(true, option)}>
            {option}
          </button>
        ))}
      </div>
      <form className="own" onSubmit={onSubmit}>
        <input
          value={text}
          placeholder="Or say it yourself"
          aria-label="Your own answer"
          onChange={(e) => setText(e.target.value)}
        />
        <button className="rnd main up" aria-label="Send" disabled={!text.trim()}>
          <Icon name="up" size={18} />
        </button>
      </form>
    </>
  );
}

interface Pair {
  no: string;
  yes: string;
  answer: Answer;
  /** What the yes does first, when it is not sent right away. */
  onYes?: () => void;
  canSayYes?: boolean;
}
const Buttons = ({ no, yes, answer, onYes, canSayYes = true }: Pair) => (
  <div className="pair">
    <button className="go in" onClick={() => void answer(false)}>
      {no}
    </button>
    <button className="go" disabled={!canSayYes} onClick={onYes ?? (() => void answer(true))}>
      {yes}
    </button>
  </div>
);

function Push({ need, answer }: Of<"push">) {
  const [isOpen, setOpen] = useState(false);
  const ask = () =>
    openPopup({
      title: `${need.title}?`,
      text: "Others can see them there right away.",
      stay: "Not now",
      go: "Push",
      onYes: () => void answer(true),
    });
  return (
    <>
      <div>
        <Fold isOpen={isOpen}>
          <ul className="changes">
            {need.changes.map((change) => (
              <li key={change}>{change}</li>
            ))}
          </ul>
        </Fold>
        <button className="pick" aria-expanded={isOpen} onClick={() => setOpen(!isOpen)}>
          {isOpen ? "Less" : "What changed"}
          <Icon name="down" size={15} />
        </button>
      </div>
      <Buttons no="Not now" yes="Push" answer={answer} onYes={ask} />
    </>
  );
}

function Draft({ need, answer }: Of<"draft">) {
  const [text, setText] = useState(need.text);
  async function sendIt() {
    if (await answer(true, text)) toast(`Going out to ${need.to}`);
  }
  const ask = () =>
    openPopup({
      title: `Send it to ${need.to}?`,
      text: "It goes out from your account and can't be taken back from here.",
      stay: "Not yet",
      go: "Send",
      onYes: () => void sendIt(),
    });
  return (
    <>
      <div className="grow letter" data-text={text}>
        <textarea
          value={text}
          rows={1}
          aria-label={`Message to ${need.to}`}
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      <Buttons no="Drop" yes="Send" answer={answer} onYes={ask} canSayYes={!!text.trim()} />
    </>
  );
}

function Allow({ need, answer }: Of<"allow">) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      <Buttons no="No" yes="Allow once" answer={answer} />
    </>
  );
}

function Suggestion({ need, answer }: Of<"suggestion">) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      <Buttons no="Skip" yes="Start" answer={answer} />
    </>
  );
}

function Plan({ need, answer }: Of<"plan">) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      <button className="pick" onClick={() => void answer(true, "discuss")}>
        Talk it over first
      </button>
      <Buttons no="Skip" yes="Start" answer={answer} />
    </>
  );
}

function Followup({ need, answer }: Of<"followup">) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      <Buttons no="Ignore" yes="Continue" answer={answer} />
    </>
  );
}

function Stopped({ need, answer }: Of<"limit">) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      {need.options.length > 0 && (
        <div className="choices">
          {need.options.map((name) => (
            <button key={name} className="go in" onClick={() => void answer(true, name)}>
              Run on {name}
            </button>
          ))}
        </div>
      )}
      <Buttons no="Drop" yes="Run again" answer={answer} />
    </>
  );
}

function Newcomer({ need, answer }: Of<"device">) {
  return (
    <>
      <p className="number">{need.code}</p>
      <p>Check that it shows this number.</p>
      <Buttons no="No" yes="Allow" answer={answer} />
    </>
  );
}

function Body({ need, answer }: { need: Need; answer: Answer }) {
  switch (need.kind) {
    case "question":
      return <Question need={need} answer={answer} />;
    case "push":
      return <Push need={need} answer={answer} />;
    case "draft":
      return <Draft need={need} answer={answer} />;
    case "allow":
      return <Allow need={need} answer={answer} />;
    case "suggestion":
      return <Suggestion need={need} answer={answer} />;
    case "device":
      return <Newcomer need={need} answer={answer} />;
    case "plan":
      return <Plan need={need} answer={answer} />;
    case "followup":
      return <Followup need={need} answer={answer} />;
    case "limit":
      return <Stopped need={need} answer={answer} />;
  }
}

/** The chat a card comes from. */
function openFrom(task: string) {
  if (task !== "ghost") return openTask(task);
  openTask(null);
  goTab("ghost");
}

const KIND: Record<Need["kind"], string> = {
  question: "asks",
  suggestion: "suggests",
  allow: "wants to",
  push: "is ready",
  draft: "wrote",
  device: "asks",
  plan: "has a plan",
  followup: "has news",
  limit: "stopped",
};

export function NeedCard({ need, hasName }: { need: Need; hasName: boolean }) {
  const task = useTask(need.task);
  const [isBusy, setBusy] = useState(false);
  async function answer(isYes: boolean, text?: string) {
    setBusy(true);
    const isSettled = await settle(need, isYes, text);
    setBusy(false);
    return isSettled;
  }
  return (
    <article className={isBusy ? "need busy" : "need"} inert={isBusy}>
      {hasName && task && (
        <button className="from" onClick={() => openFrom(task.id)}>
          <b>{task.name}</b> {KIND[need.kind]}
          <time>{shortTime(need.at)}</time>
        </button>
      )}
      <h3>{need.title}</h3>
      <Body need={need} answer={answer} />
    </article>
  );
}
