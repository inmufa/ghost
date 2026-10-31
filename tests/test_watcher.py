import pytest

from ghost.watcher import issues
from ghost.watcher.issues import WatchConfig, new_issues
from ghost.watcher.state import WatcherState
from ghost.watcher.triage import is_relevant, is_trivial

TRIGGERS = ("deploy", "bug", "inmufa")
CHATTER = "lunch at one?"


@pytest.mark.parametrize(
    "text", ["Assalomu alaykum", "Rahmat bro", "ok", "👍", "Yaxshimisiz bro"]
)
def test_greetings_and_acknowledgements_are_trivial(text):
    assert is_trivial(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "Prod-debug ham",
        "Ishlamayotgan botlar: support restart bo'lyapti",
        "tz ni tashladim",
    ],
)
def test_real_messages_are_not_trivial(text):
    assert is_trivial(text) is False


def test_trigger_words_always_pass_even_when_short():
    relevant = is_relevant(
        "deploy qildim", mentioned=False, is_dm=False, triggers=TRIGGERS
    )
    assert relevant is True


def test_group_chatter_is_ignored():
    relevant = is_relevant(CHATTER, mentioned=False, is_dm=False, triggers=TRIGGERS)
    assert relevant is False


def test_dms_and_mentions_pass():
    in_dm = is_relevant(CHATTER, mentioned=False, is_dm=True, triggers=TRIGGERS)
    mention = is_relevant(CHATTER, mentioned=True, is_dm=False, triggers=TRIGGERS)
    assert in_dm is True
    assert mention is True


def test_state_round_trip(paths):
    state = WatcherState(last_id={-100: 5}, issues=[1, 2], baselined=True)
    state.save(paths)
    assert WatcherState.load(paths) == state


WATCH = WatchConfig(300, "g/p", "kigo", TRIGGERS)


async def test_first_issue_check_only_records_a_baseline(monkeypatch):
    monkeypatch.setattr(issues, "_list_issues", lambda _: [{"iid": 1, "title": "a"}])
    state = WatcherState()
    assert await new_issues(WATCH, state) == []
    assert state.baselined is True
    assert state.issues == [1]


async def test_later_checks_return_only_new_issues(monkeypatch):
    listing = [{"iid": 1, "title": "a"}, {"iid": 2, "title": "b", "description": "d"}]
    monkeypatch.setattr(issues, "_list_issues", lambda _: listing)
    state = WatcherState(issues=[1], baselined=True)
    fresh = await new_issues(WATCH, state)
    assert [item["iid"] for item in fresh] == [2]
    assert state.issues == [1, 2]
