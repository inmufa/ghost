import { type ChangeEvent, type KeyboardEvent, useRef } from "react";
import { FileRow } from "@/features/chat/FileRow";
import { useGrow } from "@/features/chat/useGrow";
import { useLetter } from "@/features/chat/useLetter";
import { useVoice } from "@/features/chat/useVoice";
import { VoiceBar } from "@/features/chat/VoiceBar";
import { sendVoice, stop } from "@/features/data/actions";
import { isWide, patchApp } from "@/features/shell/app-store";
import { Icon } from "@/ui/Icon";

interface Props {
  id: string;
  name: string;
  isWorking: boolean;
}

export function Composer({ id, name, isWorking }: Props) {
  const letter = useLetter(id);
  const { text, files, isSending, isFull } = letter;
  const { field, box } = useGrow(text);
  const picker = useRef<HTMLInputElement>(null);
  const voice = useVoice((sound) => sendVoice(id, sound));
  const isTalking = voice.phase === "talking";
  const isWriting = voice.phase === "writing";
  const isLocked = isSending || isWriting;

  function onKeyDown(e: KeyboardEvent) {
    if (e.key !== "Enter" || e.shiftKey || e.nativeEvent.isComposing || !isWide()) return;
    e.preventDefault();
    if (isFull && !isLocked) void letter.submit();
  }
  function onPick(e: ChangeEvent<HTMLInputElement>) {
    letter.addFiles([...(e.target.files ?? [])]);
    e.target.value = "";
  }

  const main = isTalking || isFull || isWriting ? "up" : isWorking ? "stop" : "mic";
  const label = { up: "Send", stop: "Stop", mic: "Speak" }[main];
  function onMain() {
    if (isTalking) void voice.finish();
    else if (main === "up") void letter.submit();
    else if (main === "stop") void stop(id);
    else void voice.start();
  }
  return (
    <div className="say" data-rise ref={box}>
      <div className="clear pen" aria-busy={isLocked}>
        <FileRow files={files} isLocked={isLocked} onDrop={letter.dropFile} />
        <div className="penline">
          <button
            className="rnd"
            aria-label={isTalking ? "Throw the recording away" : "Add a file"}
            disabled={isLocked}
            onClick={() => (isTalking ? voice.cancel() : picker.current?.click())}
          >
            <span key={String(isTalking)} className="pop">
              <Icon name={isTalking ? "trash" : "plus"} size={21} />
            </span>
          </button>
          {isTalking && <VoiceBar mic={voice.mic} />}
          {isWriting && (
            <p className="note" role="status">
              Writing down what you said
            </p>
          )}
          {voice.phase === "idle" && (
            <textarea
              ref={field}
              rows={1}
              value={text}
              readOnly={isSending}
              placeholder={id === "ghost" ? "Message Ghost" : "Message"}
              aria-label={`Message ${name}`}
              enterKeyHint="enter"
              onChange={(e) => letter.write(e.target.value)}
              onKeyDown={onKeyDown}
              onFocus={() => patchApp({ isTyping: true })}
              onBlur={() => patchApp({ isTyping: false })}
            />
          )}
          {/* The field keeps the focus, so the keyboard stays up after sending. */}
          <button
            className={`rnd main ${main}`}
            aria-label={label}
            disabled={isLocked}
            onPointerDown={(e) => e.preventDefault()}
            onClick={onMain}
          >
            <span key={main} className="pop">
              <Icon name={main} size={21} />
            </span>
          </button>
        </div>
      </div>
      <input ref={picker} type="file" multiple hidden onChange={onPick} />
    </div>
  );
}
