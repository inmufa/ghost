import { type KeyboardEvent, useLayoutEffect, useRef, useState } from "react";
import { VoiceBar } from "@/features/chat/VoiceBar";
import { useVoice } from "@/features/chat/useVoice";
import { send, stop } from "@/features/data/store";
import { patchApp } from "@/features/shell/app-store";
import { runTime } from "@/lib/time";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { usePresence } from "@/ui/motion";
import { isWide } from "@/features/shell/app-store";

const TALLEST = 150;
/** What was typed but not sent, per chat. */
const drafts = new Map<string, string>();

interface Props {
  id: string;
  name: string;
  isWorking: boolean;
}

/** The field grows with its text, and the list above keeps the same room free. */
function useGrow(text: string) {
  const field = useRef<HTMLTextAreaElement>(null);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const el = field.current;
    if (!el) return;
    el.style.height = "0";
    el.style.height = `${String(Math.min(TALLEST, el.scrollHeight))}px`;
  }, [text]);
  useLayoutEffect(() => {
    const el = box.current;
    const room = el?.closest<HTMLElement>(".room");
    if (!el || !room) return;
    const sizes = new ResizeObserver(() =>
      room.style.setProperty("--say", `${String(el.offsetHeight)}px`),
    );
    sizes.observe(el);
    return () => sizes.disconnect();
  }, []);
  return { field, box };
}

function FileRow({ files, onDrop }: { files: string[]; onDrop: (name: string) => void }) {
  const [shown] = usePresence(files.length ? files : null, 300);
  return (
    <Fold isOpen={files.length > 0}>
      <div className="files slide">
        {shown?.map((name) => (
          <span key={name}>
            <Icon name="doc" size={17} />
            <em>{name}</em>
            <button aria-label={`Remove ${name}`} onClick={() => onDrop(name)}>
              <Icon name="x" size={14} />
            </button>
          </span>
        ))}
      </div>
    </Fold>
  );
}

export function Composer({ id, name, isWorking }: Props) {
  const [text, setText] = useState(drafts.get(id) ?? "");
  const [files, setFiles] = useState<string[]>([]);
  const { field, box } = useGrow(text);
  const picker = useRef<HTMLInputElement>(null);
  const voice = useVoice();
  const isTalking = voice.startedAt !== null;
  const isFull = text.trim() !== "" || files.length > 0;

  function write(value: string) {
    setText(value);
    drafts.set(id, value);
  }
  function submit() {
    if (!isFull) return;
    send(id, text.trim(), files);
    write("");
    setFiles([]);
  }
  function onKeyDown(e: KeyboardEvent) {
    if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing || !isWide()) return;
    e.preventDefault();
    submit();
  }
  async function sendVoice() {
    const length = await voice.done();
    send(id, "", [`Voice, ${runTime(0, length * 1000)}`]);
  }

  const main = isTalking || isFull ? "up" : isWorking ? "stop" : "mic";
  const label = { up: "Send", stop: "Stop", mic: "Speak" }[main];
  function onMain() {
    if (isTalking) void sendVoice();
    else if (main === "up") submit();
    else if (main === "stop") stop(id);
    else void voice.start();
  }
  return (
    <div className="say" data-rise ref={box}>
      <div className="clear pen">
        <FileRow files={files} onDrop={(n) => setFiles(files.filter((f) => f !== n))} />
        <div className="penline">
          <button
            className="rnd"
            aria-label={isTalking ? "Throw the recording away" : "Add a file"}
            onClick={() => (isTalking ? voice.cancel() : picker.current?.click())}
          >
            <span key={String(isTalking)} className="pop">
              <Icon name={isTalking ? "trash" : "plus"} size={21} />
            </span>
          </button>
          {isTalking ? (
            <VoiceBar mic={voice.mic} />
          ) : (
            <textarea
              ref={field}
              rows={1}
              value={text}
              placeholder={id === "ghost" ? "Message Ghost" : "Message"}
              aria-label={`Message ${name}`}
              enterKeyHint="enter"
              onChange={(e) => write(e.target.value)}
              onKeyDown={onKeyDown}
              onFocus={() => patchApp({ isTyping: true })}
              onBlur={() => patchApp({ isTyping: false })}
            />
          )}
          {/* The field keeps the focus, so the keyboard stays up after sending. */}
          <button
            className={`rnd main ${main}`}
            aria-label={label}
            onPointerDown={(e) => e.preventDefault()}
            onClick={onMain}
          >
            <span key={main} className="pop">
              <Icon name={main} size={21} />
            </span>
          </button>
        </div>
      </div>
      <input
        ref={picker}
        type="file"
        multiple
        hidden
        onChange={(e) => {
          const names = [...(e.target.files ?? [])].map((f) => f.name);
          setFiles([...new Set([...files, ...names])]);
          e.target.value = "";
        }}
      />
    </div>
  );
}
