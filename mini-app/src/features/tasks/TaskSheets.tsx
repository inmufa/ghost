import { type SyntheticEvent, useState } from "react";
import { PROJECTS } from "@/features/data/sample";
import { rename, startTask, useTask } from "@/features/data/store";
import { closeSheet, useApp } from "@/features/shell/app-store";

export function NewTask() {
  const [text, setText] = useState("");
  const [folder, setFolder] = useState(PROJECTS[0]!);
  function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (!text.trim()) return;
    closeSheet();
    startTask(text.trim(), folder);
  }
  return (
    <form className="sform" onSubmit={onSubmit}>
      <div className="grow letter" data-text={text}>
        <textarea
          value={text}
          rows={1}
          placeholder="What should be done?"
          aria-label="What should be done?"
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      <h3>Project</h3>
      <div className="chips" role="group" aria-label="Project">
        {PROJECTS.map((name) => (
          <button
            key={name}
            type="button"
            className="chip"
            aria-pressed={name === folder}
            onClick={() => setFolder(name)}
          >
            {name}
          </button>
        ))}
      </div>
      <button className="go wide" disabled={!text.trim()}>
        Start
      </button>
    </form>
  );
}

export function Rename() {
  const id = useApp((s) => s.task) ?? "";
  const task = useTask(id);
  const [name, setName] = useState(task?.name ?? "");
  function onSubmit(e: SyntheticEvent) {
    e.preventDefault();
    if (!name.trim()) return;
    rename(id, name.trim());
    closeSheet();
  }
  return (
    <form className="sform" onSubmit={onSubmit}>
      <input
        className="field"
        value={name}
        maxLength={40}
        aria-label="Name of the task"
        onChange={(e) => setName(e.target.value)}
      />
      <button className="go wide" disabled={!name.trim()}>
        Save
      </button>
    </form>
  );
}
