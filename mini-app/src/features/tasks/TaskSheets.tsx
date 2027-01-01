import { type SyntheticEvent, useState } from "react";
import { rename, startTask } from "@/features/data/actions";
import { useData, useTask } from "@/features/data/store";
import { closeSheet, useApp } from "@/features/shell/app-store";

export function NewTask() {
  const [text, setText] = useState("");
  const projects = useData((s) => s.projects);
  const [folder, setFolder] = useState(projects[0] ?? "");
  const [isStarting, setStarting] = useState(false);
  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (!text.trim() || isStarting) return;
    setStarting(true);
    await startTask(text.trim(), folder);
    setStarting(false);
  }
  return (
    <form className="sform" onSubmit={(e) => void onSubmit(e)}>
      <div className="grow letter" data-text={text}>
        <textarea
          value={text}
          rows={1}
          readOnly={isStarting}
          placeholder="What should be done?"
          aria-label="What should be done?"
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      {projects.length > 0 && (
        <>
          <h3>Project</h3>
          <div className="chips" role="group" aria-label="Project">
            {projects.map((name) => (
              <button
                key={name}
                type="button"
                className="chip"
                aria-pressed={name === folder}
                onClick={() => setFolder(name === folder ? "" : name)}
              >
                {name}
              </button>
            ))}
          </div>
        </>
      )}
      <button className="go wide" disabled={!text.trim() || isStarting}>
        {isStarting ? "Starting" : "Start"}
      </button>
    </form>
  );
}

export function Rename() {
  const id = useApp((s) => s.task) ?? "";
  const task = useTask(id);
  const [name, setName] = useState(task?.name ?? "");
  const [isSaving, setSaving] = useState(false);
  async function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (!name.trim() || isSaving) return;
    setSaving(true);
    if (await rename(id, name.trim())) closeSheet();
    setSaving(false);
  }
  return (
    <form className="sform" onSubmit={(e) => void onSubmit(e)}>
      <input
        className="field"
        value={name}
        maxLength={40}
        aria-label="Name of the task"
        onChange={(e) => setName(e.target.value)}
      />
      <button className="go wide" disabled={!name.trim() || isSaving}>
        Save
      </button>
    </form>
  );
}
