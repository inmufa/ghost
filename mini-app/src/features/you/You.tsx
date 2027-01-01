import type { CSSProperties } from "react";
import { setModel, signOut, signOutAll, useData, useTask } from "@/features/data/store";
import { type Device, type Limit, MODELS } from "@/features/data/types";
import { openPopup } from "@/features/shell/app-store";
import { ChoiceLine, Line } from "@/features/shell/Lines";
import { setTheme, useTheme } from "@/lib/theme";
import { Icon } from "@/ui/Icon";
import { Switch } from "@/ui/Switch";
import { useLeaving } from "@/ui/useLeaving";

const HIGH = 80;

function Meter({ limit }: { limit: Limit }) {
  const left = 100 - limit.used;
  return (
    <div className="meter">
      <b>{limit.name}</b>
      <span>{left}% left</span>
      <i
        className={limit.used >= HIGH ? "track high" : "track"}
        role="meter"
        aria-label={`${limit.name}, left`}
        aria-valuenow={left}
        aria-valuemin={0}
        aria-valuemax={100}
        style={{ "--left": left / 100 } as CSSProperties}
      />
      <small>{limit.resets}</small>
    </div>
  );
}

function askOut(device: Device) {
  openPopup({
    title: `Sign out ${device.name}?`,
    text: "It needs your password and your OK in Telegram to come back.",
    stay: "Keep it",
    go: "Sign out",
    isBad: true,
    onYes: () => signOut(device.id),
  });
}
function askAllOut() {
  openPopup({
    title: "Sign out everywhere?",
    text: "Every device needs your password and your OK in Telegram again.",
    stay: "Stay",
    go: "Sign out",
    isBad: true,
    onYes: signOutAll,
  });
}

function Devices() {
  const devices = useData((s) => s.devices);
  const shown = useLeaving(devices);
  return (
    <ul className="lines">
      {shown.map(({ item, isLeaving }) => (
        <li key={item.id} className={isLeaving ? "fold" : "fold open"} inert={isLeaving}>
          <div className="line">
            <Icon name={item.name.includes("Telegram") ? "mobile" : "laptop"} size={22} />
            <span>
              {item.name}
              <small>{item.isThis ? "This device" : item.seen}</small>
            </span>
            {!item.isThis && (
              <button className="chip" onClick={() => askOut(item)}>
                Sign out
              </button>
            )}
          </div>
        </li>
      ))}
      <li>
        <Line icon="out" text="Sign out everywhere" className="bad" onClick={askAllOut} />
      </li>
    </ul>
  );
}

/** Limits, models, look and devices. A tab on the phone, a window on a computer. */
export function You() {
  const limits = useData((s) => s.limits);
  const ghost = useTask("ghost");
  const isDark = useTheme((s) => s.isDark);
  return (
    <>
      <h2 className="part">Claude limit</h2>
      <div className="lines meters">
        {limits.map((limit) => (
          <Meter key={limit.id} limit={limit} />
        ))}
      </div>
      <h2 className="part">Ghost</h2>
      <div className="lines">
        <ChoiceLine
          icon="swap"
          text="Model of the main chat"
          options={MODELS}
          value={ghost?.model ?? "opus"}
          onPick={(model) => setModel("ghost", model)}
        />
        <Switch
          icon="moon"
          text="Dark"
          isOn={isDark}
          onFlip={() => setTheme(isDark ? "light" : "dark")}
        />
      </div>
      <h2 className="part">Signed in</h2>
      <Devices />
    </>
  );
}
