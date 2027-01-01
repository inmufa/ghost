import { Icon } from "@/ui/Icon";
import type { IconName } from "@/ui/icon-paths";

interface Props {
  icon: IconName;
  text: string;
  isOn: boolean;
  onFlip: () => void;
}
/** A list row with an on/off switch. */
export function Switch({ icon, text, isOn, onFlip }: Props) {
  return (
    <button role="switch" aria-checked={isOn} onClick={onFlip}>
      <Icon name={icon} size={22} />
      <span>{text}</span>
      <i className="flick" />
    </button>
  );
}
