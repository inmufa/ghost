import { type SyntheticEvent, useEffect, useRef, useState } from "react";
import { Mark } from "@/features/brand/Mark";
import { Word } from "@/features/brand/Word";
import { letIn } from "@/features/data/store";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { useFadeOn } from "@/ui/motion";

const MIN_LENGTH = 14;
/** The sample says yes by itself. The real one waits for the tap in Telegram. */
const SAMPLE_YES_MS = 3500;

function Waiting({ onBack }: { onBack: () => void }) {
  useEffect(() => {
    const timer = setTimeout(letIn, SAMPLE_YES_MS);
    return () => clearTimeout(timer);
  }, []);
  return (
    <div className="wait" role="status">
      <h1>Allow it in Telegram</h1>
      <p>Ghost sent you a message there. Tap Allow and this page opens by itself.</p>
      <button className="go in wide" onClick={onBack}>
        Cancel
      </button>
    </div>
  );
}

function Keys({ onPass }: { onPass: () => void }) {
  const [isSeen, setSeen] = useState(false);
  const [error, setError] = useState("");
  const form = useRef<HTMLFormElement>(null);
  function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    const data = new FormData(form.current!);
    const isLong = (data.get("password") as string).length >= MIN_LENGTH;
    if (data.get("login") && isLong) return onPass();
    setError("The login or the password is wrong");
    form.current!.animate(
      [0, -9, 7, -5, 3, 0].map((x) => ({ transform: `translateX(${String(x)}px)` })),
      { duration: matchMedia("(prefers-reduced-motion:reduce)").matches ? 0 : 380 },
    );
  }
  return (
    <form ref={form} onSubmit={onSubmit} onInput={() => setError("")}>
      <input
        className="field"
        name="login"
        placeholder="Login"
        aria-label="Login"
        autoComplete="username"
        autoCapitalize="none"
        spellCheck={false}
      />
      <div className="secret">
        <input
          className="field"
          name="password"
          type={isSeen ? "text" : "password"}
          placeholder="Password"
          aria-label="Password"
          autoComplete="current-password"
        />
        <button
          type="button"
          className="tiny"
          aria-pressed={isSeen}
          onClick={() => setSeen(!isSeen)}
        >
          {isSeen ? "Hide" : "Show"}
        </button>
      </div>
      <Fold isOpen={error !== ""}>
        <p className="wrong" role="alert">
          <Icon name="warning" size={17} />
          {error || "The login or the password is wrong"}
        </p>
      </Fold>
      <button className="go wide">Sign in</button>
    </form>
  );
}

/** The way in on a computer: login and password, then a yes in Telegram. */
export function Door({ isLeaving }: { isLeaving: boolean }) {
  const [isWaiting, setWaiting] = useState(false);
  const body = useFadeOn<HTMLDivElement>(isWaiting, "translateY(14px)", 380);
  return (
    <main className={isLeaving ? "door out" : "door"} data-lift inert={isLeaving}>
      <div className="doorbox" data-rise>
        <Mark light={isLeaving ? "needs" : isWaiting ? "working" : "idle"} size={132} />
        <Word height={20} />
        <div className="doorbody" ref={body}>
          {isWaiting ? (
            <Waiting onBack={() => setWaiting(false)} />
          ) : (
            <Keys onPass={() => setWaiting(true)} />
          )}
        </div>
      </div>
    </main>
  );
}
