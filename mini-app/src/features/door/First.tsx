import { chooseFirst, isAlreadySet, MIN_LENGTH, wordsOf } from "@/features/data/door";
import { DoorForm } from "@/features/door/DoorForm";
import { Secret } from "@/features/door/Secret";

/** Shown once, inside the owner's Telegram, while Ghost has no password. */
export function First({ onSet }: { onSet: (why: string) => void }) {
  async function send(typed: (name: string) => string) {
    const [login, password] = [typed("login").trim(), typed("password")];
    if (!login) return "Choose a login too";
    if (password.length < MIN_LENGTH) return `Use ${MIN_LENGTH} characters or more`;
    if (password !== typed("again")) return "The two passwords differ";
    try {
      await chooseFirst(login, password);
    } catch (problem) {
      if (!isAlreadySet(problem)) throw problem;
      onSet(wordsOf(problem));
    }
  }
  return (
    <>
      <div className="wait">
        <h1>Choose your password</h1>
        <p>You sign in with it everywhere, here and in a browser.</p>
      </div>
      <DoorForm reason="" action="Save and open" doing="Saving" send={send}>
        <Secret
          name="password"
          label={`Password, ${MIN_LENGTH}+ characters`}
          autoComplete="new-password"
        />
        <Secret name="again" label="The same password again" autoComplete="new-password" />
      </DoorForm>
    </>
  );
}
