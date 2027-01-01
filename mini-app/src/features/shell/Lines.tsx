import { type ReactNode, useRef } from "react";
import { Menu } from "@/features/shell/Menu";
import { useMenu } from "@/features/shell/useMenu";
import { Icon } from "@/ui/Icon";
import type { IconName } from "@/ui/icon-paths";
import { useFadeOn } from "@/ui/motion";

interface LineProps {
  icon: IconName;
  text: string;
  hint?: ReactNode;
  end?: ReactNode;
  className?: string;
  onClick: () => void;
}
/** One row of a settings-style list. */
export function Line({ icon, text, hint, end, className, onClick }: LineProps) {
  return (
    <button className={className} onClick={onClick}>
      <Icon name={icon} size={23} />
      <span>
        {text}
        {hint && <small>{hint}</small>}
      </span>
      {end}
    </button>
  );
}

interface ChoiceProps<T extends string> {
  icon: IconName;
  text: string;
  hint?: string;
  options: readonly { value: T; label: string; icon?: IconName }[];
  value: T;
  onPick: (value: T) => void;
}
export function ChoiceLine<T extends string>({
  icon,
  text,
  hint,
  options,
  value,
  onPick,
}: ChoiceProps<T>) {
  const menu = useMenu();
  const chosen = useRef<HTMLElement>(null);
  const sign = useFadeOn<SVGSVGElement>(icon, "scale(.4) rotate(-20deg)", 360);
  return (
    <>
      <button
        aria-haspopup="menu"
        aria-expanded={menu.anchor !== null}
        onClick={() => chosen.current && menu.open(chosen.current)}
      >
        <Icon name={icon} size={23} ref={sign} />
        <span>
          {text}
          {hint && <small>{hint}</small>}
        </span>
        <b className="choice" ref={chosen}>
          {options.find((o) => o.value === value)?.label}
          <Icon name="pick" size={16} />
        </b>
      </button>
      <Menu
        anchor={menu.anchor}
        options={[...options]}
        value={value}
        onPick={onPick}
        onClose={menu.close}
      />
    </>
  );
}
