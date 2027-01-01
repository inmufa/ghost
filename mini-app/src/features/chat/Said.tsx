import { memo, useState } from "react";
import type { Message } from "@/features/data/types";
import { copyText } from "@/features/shell/app-store";
import { Markdown } from "@/lib/markdown";
import { clock } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";

const FRESH_MS = 1000;

function Files({ names }: { names: string[] }) {
  return (
    <div className="files">
      {names.map((name, i) => (
        <span key={`${name}-${String(i)}`}>
          <Icon name={name.startsWith("Voice") ? "sound" : "doc"} size={17} />
          <em>{name}</em>
        </span>
      ))}
    </div>
  );
}

function Answer({ message, look }: { message: Message; look: string }) {
  const [isOpen, setOpen] = useState(false);
  return (
    <article className={`answer ${look}`}>
      <div className="prose">
        <Markdown text={message.text} />
      </div>
      {message.details && (
        <Fold isOpen={isOpen}>
          <div className="prose more">
            <Markdown text={message.details} />
          </div>
        </Fold>
      )}
      <footer>
        {message.details && (
          <button className="pick" aria-expanded={isOpen} onClick={() => setOpen(!isOpen)}>
            {isOpen ? "Less" : "Details"}
            <Icon name="down" size={15} />
          </button>
        )}
        <button className="tiny" aria-label="Copy" onClick={() => copyText(message.text)}>
          <Icon name="copy" size={17} />
        </button>
        <time>{clock.format(message.at)}</time>
      </footer>
    </article>
  );
}

/** One message. The owner's stand in a bubble, Ghost's are plain text on the page. */
export const Said = memo(function Said({ message }: { message: Message }) {
  // Only a message that arrives now plays its entrance, not the whole chat each time it opens.
  const [look] = useState(() => (Date.now() - (message.cameAt ?? 0) < FRESH_MS ? "fresh" : ""));
  if (message.from === "ghost") return <Answer message={message} look={look} />;
  return (
    <article className={`mine ${look}`}>
      {message.files && message.files.length > 0 && <Files names={message.files} />}
      {message.text && <p>{message.text}</p>}
    </article>
  );
});
