import type { CSSProperties } from "react";
import { setModel, signOut, signOutAll } from "@/features/data/actions";
import { useData, useTask } from "@/features/data/store";
import { type Device, type Limit, MODELS } from "@/features/data/types";
import { openPopup } from "@/features/shell/app-store";
import { ChoiceLine, Line } from "@/features/shell/Lines";
import { setTheme, useTheme } from "@/lib/theme";
import { seenTime, startsOver } from "@/lib/time";
import { Icon } from "@/ui/Icon";
import { Switch } from "@/ui/Switch";
import { useLeaving } from "@/ui/useLeaving";

const HIGH = 80;

function Meter({ limit }: { limit: Limit }) {
  const left = Math.max(0, 100 - Math.round(limit.used));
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
      <small>{startsOver(limit.resetsAt)}</small>
    </div>
  );
}

function askOut(device: Device) {
  openPopup({
    title: `Sign out ${device.name}?`,
    text: "To come back it needs your password and a yes from a signed-in device.",
    stay: "Keep it",
    go: "Sign out",
    isBad: true,
    onYes: () => void signOut(device.id),
  });
}
function askAllOut() {
  openPopup({
    title: "Sign out everywhere?",
    text: "Every device needs your password again. The first one also needs your yes in Telegram.",
    stay: "Stay",
    go: "Sign out",
    isBad: true,
    onYes: () => void signOutAll(),
  });
}

function Devices() {
  const devices = useData((s) => s.devices);
  const thisDevice = useData((s) => s.thisDevice);
  const shown = useLeaving(devices);
  return (
    <ul className="lines">
      {shown.map(({ item, isLeaving }) => (
        <li key={item.id} className={isLeaving ? "fold" : "fold open"} inert={isLeaving}>
          <div className="line">
            <Icon name={item.name.includes("Telegram") ? "mobile" : "laptop"} size={22} />
            <span>
              {item.name}
              <small>{item.id === thisDevice ? "This device" : seenTime(item.seen)}</small>
            </span>
            {item.id !== thisDevice && (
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
  const away = useData((s) => s.away);
  const ghost = useTask("ghost");
  const isDark = useTheme((s) => s.isDark);
  return (
    <>
      <h2 className="part">Claude limit</h2>
      <div className="lines meters">
        {limits.map((limit) => (
          <Meter key={limit.id} limit={limit} />
        ))}
        {limits.length === 0 && <small>Known after the next answer</small>}
      </div>
      <h2 className="part">Ghost</h2>
      <div className="lines">
        <ChoiceLine
          icon="swap"
          text="Model of the main chat"
          options={MODELS}
          value={ghost?.model ?? "opus"}
          onPick={(model) => void setModel("ghost", model)}
        />
        <Switch
          icon="moon"
          text="Dark"
          isOn={isDark}
          onFlip={() => setTheme(isDark ? "light" : "dark")}
        />
      </div>
      {away.length > 0 && (
        <>
          <h2 className="part">Not on this computer</h2>
          <div className="lines meters">
            {away.map((text) => (
              <small key={text}>{text}</small>
            ))}
          </div>
        </>
      )}
      <h2 className="part">Signed in</h2>
      <Devices />
    </>
  );
}
