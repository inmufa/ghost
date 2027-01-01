import { TaskList } from "@/features/tasks/TaskList";
import { openSheet } from "@/features/shell/app-store";
import { Icon } from "@/ui/Icon";

export function TasksPage() {
  return (
    <div className="sheetless">
      <div className="titled">
        <h1 className="title">Tasks</h1>
        <button className="rnd main up" aria-label="New task" onClick={() => openSheet("newTask")}>
          <Icon name="plus" size={22} />
        </button>
      </div>
      <TaskList />
    </div>
  );
}
