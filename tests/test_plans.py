from ghost import plans, worker

ITEMS = [{"src": "group", "from": "Anvar", "text": "fix it"}]


def test_a_saved_plan_is_announced_once(paths):
    plans.save(paths, "100", "kigo", "1. do x", ITEMS)
    assert [p.key for p in plans.unannounced(paths)] == ["100"]
    plans.mark_announced(paths, "100")
    assert plans.unannounced(paths) == []


def test_approving_a_plan_returns_it_and_moves_it_aside(paths):
    plans.save(paths, "100", "kigo", "1. do x", ITEMS)
    plan = plans.take(paths, "100", approved=True)
    assert (plan.project, plan.text, plan.items) == ("kigo", "1. do x", ITEMS)
    assert (paths.plans_used / "100.approved.json").exists()
    assert plans.take(paths, "100", approved=True) is None


def test_skipping_a_plan_keeps_a_record(paths):
    plans.save(paths, "100", "kigo", "1. do x", ITEMS)
    assert plans.take(paths, "100", approved=False) is not None
    assert (paths.plans_used / "100.skipped.json").exists()


def test_plan_keys_cannot_escape_the_folder(paths):
    assert plans.take(paths, "../x", approved=True) is None


def test_team_batches_run_read_only_without_skipped_prompts():
    plan_flags = worker.flags(plan_mode=True)
    assert "--dangerously-skip-permissions" not in plan_flags
    assert plan_flags[:2] == ["--permission-mode", "plan"]
    assert "Bash(git push" not in plan_flags[-1]
    assert "team_batch" in worker.PLAN_KINDS


def test_owner_commands_and_approved_plans_keep_full_permissions():
    full = worker.flags(plan_mode=False)
    assert full[0] == "--dangerously-skip-permissions"
    assert "--permission-mode" not in full
    assert "approved_plan" not in worker.PLAN_KINDS
