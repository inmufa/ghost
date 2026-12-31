from ghost import claude_cmd, plans, prompts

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


def test_team_batches_only_read():
    found = claude_cmd.flags(plan_mode=True)
    assert found[:2] == ["--permission-mode", "plan"]
    assert "Bash(git push" not in found[-1]
    assert "team_batch" in prompts.PLAN_KINDS


def test_owner_runs_work_alone_but_do_not_push():
    found = claude_cmd.flags(plan_mode=False)
    assert found[:2] == ["--permission-mode", "auto"]
    assert "Bash(git push *)" in found[-1]
    assert "Agent" in found[-1]
    approved = claude_cmd.flags(plan_mode=False, allow_push=True)
    assert "push" not in approved[-1]
    assert "approved_plan" not in prompts.PLAN_KINDS
