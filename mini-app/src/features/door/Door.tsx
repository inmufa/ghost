import { useEffect, useRef, useState } from "react";
import { Mark } from "@/features/brand/Mark";
import { Word } from "@/features/brand/Word";
import {
  type Entry,
  entry,
  isWrongKeys,
  MIN_LENGTH,
  signIn,
  waitForYes,
  wordsOf,
} from "@/features/data/door";
import { connect } from "@/features/data/live";
import { DoorForm } from "@/features/door/DoorForm";
import { First } from "@/features/door/First";
import { Secret } from "@/features/door/Secret";
import { useFadeOn } from "@/ui/motion";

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
      <p>
        {navigator.onLine
          ? "The Mac it runs on may be asleep. This page opens by itself when it is back."
          : "This page opens by itself when you are online again."}
      </p>
      <button className="go in wide" disabled={isTrying} onClick={() => void again()}>
        {isTrying ? "Trying" : "Try again"}
      </button>
    </div>
  );
}

/** No password yet, and it can only be chosen in Telegram. */
function Elsewhere({ bot }: { bot: string }) {
  return (
    <div className="wait">
      <h1>No password yet</h1>
      <p>
        Open {bot ? `@${bot}` : "your Ghost bot"} in Telegram, press the Ghost button and choose
        your login and password.
      </p>
    </div>
  );
}

interface KeysProps {
  /** Why the owner is back at the form. */
  reason: string;
  onWait: (code: string) => void;
}
function Keys({ reason, onWait }: KeysProps) {
  async function send(typed: (name: string) => string) {
    const [login, password] = [typed("login"), typed("password")];
    if (!login || password.length < MIN_LENGTH) return WRONG;
    try {
      const code = await signIn(login, password);
      if (code) onWait(code);
    } catch (problem) {
      if (!isWrongKeys(problem)) throw problem;
      return wordsOf(problem);
    }
  }
  return (
    <DoorForm reason={reason} action="Sign in" doing="Signing in" send={send}>
      <Secret name="password" label="Password" autoComplete="current-password" />
    </DoorForm>
  );
}

/** The way in: login and password, and for a new computer a yes from another device. */
export function Door({ isAway, isLeaving }: { isAway: boolean; isLeaving: boolean }) {
  const [code, setCode] = useState("");
  const [reason, setReason] = useState("");
  // Nothing is drawn until it is known which form this is; only Telegram can have the first one.
  const [way, setWay] = useState<Entry | null>(null);
  const view = isAway ? "away" : code ? "wait" : (way?.form ?? null);
  useEffect(() => {
    if (isAway) return;
    entry().then(setWay, (problem: unknown) => {
      setReason(wordsOf(problem));
      setWay({ form: "keys" });
    });
  }, [isAway]);
  const body = useFadeOn<HTMLDivElement>(view, "translateY(14px)", 380);
  function backToKeys(why: string) {
    setReason(why);
    setWay({ form: "keys" });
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
          {view === "first" && <First onSet={backToKeys} />}
          {way?.form === "elsewhere" && view === "elsewhere" && <Elsewhere bot={way.bot} />}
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
