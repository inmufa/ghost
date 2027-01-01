import { useState } from "react";
import { closeTask, setModel, startFresh } from "@/features/data/actions";
import { MODELS, type Task } from "@/features/data/types";
import { openPopup, openSheet, toast } from "@/features/shell/app-store";
import { Menu } from "@/features/shell/Menu";
import type { useMenu } from "@/features/shell/useMenu";

type Act = "rename" | "model" | "fresh" | "close";

function askFresh(task: Task) {
  openPopup({
    title: "Start fresh?",
    text: `${task.name} forgets this chat. Your files and projects stay as they are.`,
    stay: "Keep it",
    go: "Start fresh",
    onYes: () => void startFresh(task.id),
  });
}
function askClose(task: Task) {
  openPopup({
    title: `Close ${task.name}?`,
    text: task.isWorking
      ? "It is working right now and will stop. What is done so far stays."
      : "It leaves the list. What it made stays.",
    stay: "Keep it",
    go: "Close",
    isBad: true,
    onYes: () => {
      toast(`Closing ${task.name}`);
      void closeTask(task.id);
    },
  });
}

/** What can be done with a chat. The models open in the same place. */
export function RoomMenu({ task, menu }: { task: Task; menu: ReturnType<typeof useMenu> }) {
  const [models, setModels] = useState<DOMRect | null>(null);
  const isGhost = task.id === "ghost";
  const model = MODELS.find((m) => m.value === task.model)!.label;
  function onPick(act: Act) {
    menu.close();
    if (act === "rename") openSheet("rename");
    if (act === "fresh") askFresh(task);
    if (act === "close") askClose(task);
    if (act === "model") setModels(menu.anchor);
  }
  return (
    <>
      <Menu<Act>
        anchor={menu.anchor}
        onPick={onPick}
        onClose={menu.close}
        options={[
          { value: "model", label: `Model: ${model}`, icon: "swap" },
          { value: "fresh", label: "Start fresh", icon: "again" },
          ...(isGhost
            ? []
            : ([
                { value: "rename", label: "Rename", icon: "pencil" },
                { value: "close", label: "Close task", icon: "x", isBad: true },
              ] as const)),
        ]}
      />
      <Menu
        anchor={models}
        options={MODELS}
        value={task.model}
        onPick={(value) => {
          void setModel(task.id, value);
          setModels(null);
        }}
        onClose={() => setModels(null)}
      />
    </>
  );
}
