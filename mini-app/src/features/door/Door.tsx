import { type SyntheticEvent, useEffect, useRef, useState } from "react";
import { Mark } from "@/features/brand/Mark";
import { Word } from "@/features/brand/Word";
import { isWrongKeys, signIn, waitForYes, wordsOf } from "@/features/data/door";
import { connect } from "@/features/data/live";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { isCalm, useFadeOn } from "@/ui/motion";

const MIN_LENGTH = 14;
const WRONG = "The login or the password is wrong";

interface WaitingProps {
  code: string;
  onRefused: () => void;
  onBack: () => void;
}
function Waiting({ code, onRefused, onBack }: WaitingProps) {
  const refused = useRef(onRefused);
  useEffect(() => waitForYes(() => refused.current()), []);
  return (
    <div className="wait" role="status">
      <h1>Waiting for your yes</h1>
      <p className="number">{code}</p>
      <p>
        Open Ghost where you are signed in, or Telegram. Allow it only if you see this number there.
      </p>
      <button className="go in wide" onClick={onBack}>
        Cancel
      </button>
    </div>
  );
}

/** Ghost did not answer at all. It keeps trying by itself too. */
function Away() {
  const [isTrying, setTrying] = useState(false);
  async function again() {
    setTrying(true);
    await connect();
    setTrying(false);
  }
  return (
    <div className="wait" role="alert">
      <h1>{navigator.onLine ? "Ghost does not answer" : "No internet"}</h1>
      <p>This page opens by itself as soon as it does.</p>
      <button className="go in wide" disabled={isTrying} onClick={() => void again()}>
        {isTrying ? "Trying" : "Try again"}
      </button>
    </div>
  );
}

interface KeysProps {
  /** Why the owner is back at the form. */
  reason: string;
  onWait: (code: string) => void;
}
function Keys({ reason, onWait }: KeysProps) {
  const [isSeen, setSeen] = useState(false);
  const [error, setError] = useState(reason);
  const [isBusy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  function refuse(text: string, isWrong: boolean) {
    setError(text);
    if (!isWrong || isCalm()) return;
    form.current?.animate(
      [0, -9, 7, -5, 3, 0].map((x) => ({ transform: `translateX(${String(x)}px)` })),
      { duration: 380 },
    );
  }
  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    const data = new FormData(form.current!);
    const [login, password] = [data.get("login") as string, data.get("password") as string];
    if (!login || password.length < MIN_LENGTH) return refuse(WRONG, true);
    setBusy(true);
    try {
      const code = await signIn(login, password);
      if (code) onWait(code);
    } catch (problem) {
      refuse(wordsOf(problem), isWrongKeys(problem));
    }
    setBusy(false);
  }
  return (
    <form ref={form} onSubmit={(e) => void onSubmit(e)} onInput={() => setError("")}>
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
          {error || WRONG}
        </p>
      </Fold>
      <button className="go wide" disabled={isBusy}>
        {isBusy ? "Signing in" : "Sign in"}
      </button>
    </form>
  );
}

/** The way in: login and password, and for a new computer a yes from another device. */
export function Door({ isAway, isLeaving }: { isAway: boolean; isLeaving: boolean }) {
  const [code, setCode] = useState("");
  const [reason, setReason] = useState("");
  const view = isAway ? "away" : code ? "wait" : "keys";
  const body = useFadeOn<HTMLDivElement>(view, "translateY(14px)", 380);
  function backToKeys(why: string) {
    setReason(why);
    setCode("");
  }
  const light = isLeaving ? "needs" : view === "wait" ? "working" : "idle";
  return (
    <main className={isLeaving ? "door out" : "door"} data-lift inert={isLeaving}>
      <div className="doorbox" data-rise>
        <Mark light={light} size={132} />
        <Word height={20} />
        <div className="doorbody" ref={body}>
          {view === "away" && <Away />}
          {view === "keys" && <Keys reason={reason} onWait={setCode} />}
          {view === "wait" && (
            <Waiting
              code={code}
              onRefused={() => backToKeys("It was not allowed. Try again.")}
              onBack={() => backToKeys("")}
            />
          )}
        </div>
      </div>
    </main>
  );
}
