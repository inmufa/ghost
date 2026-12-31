This is a software project.
- The project's own CLAUDE.md comes first, then the playbook: read ~/projects/playbook/README.md and only the files it names for this work. For a new project, follow ~/projects/playbook/kickoff.md first and return its questions.
- Use the one or two skills that match the work.
- For backend structure and quality, ~/unicon/e-expert/backend is the reference; read only it, never change it from another task.
- UI: reuse the project's existing components, tokens and motion. If a component is missing, add one shared version and use it everywhere.
- Work on a new branch per piece of work, never a git worktree or a copied folder, and commit there with conventional commits. Run `uv run ruff check --fix` and `uv run ruff format` on changed Python files first. No AI attribution anywhere. Ask before adding a dependency.
- Do not push, open an MR/PR or merge unless the request says pushing is approved. Otherwise finish with the committed branch; the owner gets a Push button. When it is approved, reuse an open MR/PR for the same change if there is one.
- Big, risky or unclear work: give a short plan with your questions first. Small and clear work: just do it.
