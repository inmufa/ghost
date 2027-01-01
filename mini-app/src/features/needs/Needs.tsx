import { useMemo } from "react";
import { useData } from "@/features/data/store";
import { NeedCard } from "@/features/needs/NeedCard";
import { useGlide, useLeaving } from "@/ui/useLeaving";

/** The cards that wait for the owner: all of them, or those of one task. */
export function Needs({ task }: { task?: string }) {
  const all = useData((s) => s.needs);
  const needs = useMemo(() => (task ? all.filter((n) => n.task === task) : all), [all, task]);
  const shown = useLeaving(needs);
  const list = useGlide<HTMLUListElement>(needs.map((n) => n.id).join());
  return (
    <ul className="needs" ref={list}>
      {shown.map(({ item, isLeaving }) => (
        <li key={item.id} className={isLeaving ? "fold" : "fold open"} inert={isLeaving}>
          <div>
            <NeedCard need={item} hasName={!task} />
          </div>
        </li>
      ))}
    </ul>
  );
}
