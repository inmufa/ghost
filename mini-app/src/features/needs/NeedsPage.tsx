import { Mark } from "@/features/brand/Mark";
import { useData } from "@/features/data/store";
import { Needs } from "@/features/needs/Needs";
import { Fold } from "@/ui/Fold";

export function NeedsPage() {
  const count = useData((s) => s.needs.length);
  return (
    <div className="sheetless">
      <h1 className="title">Needs you</h1>
      <Needs />
      <Fold isOpen={count === 0}>
        <div className="empty">
          <Mark light="idle" size={92} />
          <h2>Nothing waits for you</h2>
          <p>Questions, messages to read and things to push show up here.</p>
        </div>
      </Fold>
    </div>
  );
}
