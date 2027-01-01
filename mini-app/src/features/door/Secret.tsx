import { useState } from "react";

interface SecretProps {
  name: string;
  label: string;
  autoComplete: "current-password" | "new-password";
}
export function Secret({ name, label, autoComplete }: SecretProps) {
  const [isSeen, setSeen] = useState(false);
  return (
    <div className="secret">
      <input
        className="field"
        name={name}
        type={isSeen ? "text" : "password"}
        placeholder={label}
        aria-label={label}
        autoComplete={autoComplete}
        autoCapitalize="none"
        spellCheck={false}
      />
      <button type="button" className="tiny" aria-pressed={isSeen} onClick={() => setSeen(!isSeen)}>
        {isSeen ? "Hide" : "Show"}
      </button>
    </div>
  );
}
