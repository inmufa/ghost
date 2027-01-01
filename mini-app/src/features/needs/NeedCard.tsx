import { type SyntheticEvent, useState } from "react";
import { settle, useTask } from "@/features/data/store";
import type { Need } from "@/features/data/types";
import { openPopup, openTask, toast } from "@/features/shell/app-store";
import { shortTime } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";

type Of<K extends Need["kind"]> = Extract<Need, { kind: K }>;

function Question({ need }: { need: Of<"question"> }) {
  const [text, setText] = useState("");
  function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (text.trim()) settle(need, text.trim());
  }
  return (
    <>
      <div className="choices">
        {need.options.map((option) => (
          <button key={option} className="go in" onClick={() => settle(need, option)}>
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
  onNo: () => void;
  onYes: () => void;
}
const Buttons = ({ no, yes, onNo, onYes }: Pair) => (
  <div className="pair">
    <button className="go in" onClick={onNo}>
      {no}
    </button>
    <button className="go" onClick={onYes}>
      {yes}
    </button>
  </div>
);

function Push({ need }: { need: Of<"push"> }) {
  const [isOpen, setOpen] = useState(false);
  const ask = () =>
    openPopup({
      title: `${need.title}?`,
      text: "Others can see them there right away.",
      stay: "Not now",
      go: "Push",
      onYes: () => settle(need, "Push it"),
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
      <Buttons no="Not now" yes="Push" onNo={() => settle(need, null)} onYes={ask} />
    </>
  );
}

function Draft({ need }: { need: Of<"draft"> }) {
  const [text, setText] = useState(need.text);
  const ask = () =>
    openPopup({
      title: `Send it to ${need.to}?`,
      text: "It goes out from your account and can't be taken back from here.",
      stay: "Not yet",
      go: "Send",
      onYes: () => {
        settle(need, null);
        toast(`Sent to ${need.to}`);
      },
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
      <Buttons no="Drop" yes="Send" onNo={() => settle(need, null)} onYes={ask} />
    </>
  );
}

function Allow({ need }: { need: Of<"allow"> }) {
  return (
    <>
      {need.details && <p className="letter">{need.details}</p>}
      <Buttons
        no="No"
        yes="Allow once"
        onNo={() => settle(need, "No, do it another way")}
        onYes={() => settle(need, "Allowed")}
      />
    </>
  );
}

function Body({ need }: { need: Need }) {
  switch (need.kind) {
    case "question":
      return <Question need={need} />;
    case "push":
      return <Push need={need} />;
    case "draft":
      return <Draft need={need} />;
    case "allow":
      return <Allow need={need} />;
    case "suggestion":
      return (
        <Buttons
          no="Skip"
          yes="Start"
          onNo={() => settle(need, null)}
          onYes={() => settle(need, "Yes, do it")}
        />
      );
  }
}

const KIND: Record<Need["kind"], string> = {
  question: "asks",
  suggestion: "suggests",
  allow: "wants to",
  push: "is ready",
  draft: "wrote",
};

export function NeedCard({ need, hasName }: { need: Need; hasName: boolean }) {
  const task = useTask(need.task);
  return (
    <article className="need">
      {hasName && task && (
        <button className="from" onClick={() => openTask(task.id)}>
          <b>{task.name}</b> {KIND[need.kind]}
          <time>{shortTime(need.at)}</time>
        </button>
      )}
      <h3>{need.title}</h3>
      <Body need={need} />
    </article>
  );
}
