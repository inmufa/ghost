import { type ReactNode, type SyntheticEvent, useRef, useState } from "react";
import { wordsOf } from "@/features/data/door";
import { Fold } from "@/ui/Fold";
import { Icon } from "@/ui/Icon";
import { isCalm } from "@/ui/motion";

interface DoorFormProps {
  /** Why the owner is at this form again. */
  reason: string;
  action: string;
  doing: string;
  /** Returns what is wrong with the words that were typed, or nothing when it went through. */
  send: (typed: (name: string) => string) => Promise<string | undefined>;
  children?: ReactNode;
}
export function DoorForm({ reason, action, doing, send, children }: DoorFormProps) {
  const [error, setError] = useState(reason);
  const [shown, setShown] = useState(reason);
  const [isBusy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  function refuse(text: string) {
    setShown(text);
    setError(text);
  }
  function shake() {
    if (isCalm()) return;
    form.current?.animate(
      [0, -9, 7, -5, 3, 0].map((x) => ({ transform: `translateX(${String(x)}px)` })),
      { duration: 380 },
    );
  }
  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    const data = new FormData(form.current!);
    setBusy(true);
    try {
      const wrong = await send((name) => data.get(name) as string);
      if (wrong) {
        refuse(wrong);
        shake();
      }
    } catch (problem) {
      refuse(wordsOf(problem));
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
      {children}
      <Fold isOpen={error !== ""}>
        <p className="wrong" role="alert">
          <Icon name="warning" size={17} />
          {shown}
        </p>
      </Fold>
      <button className="go wide" disabled={isBusy}>
        {isBusy ? doing : action}
      </button>
    </form>
  );
}
