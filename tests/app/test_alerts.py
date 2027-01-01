from types import SimpleNamespace

import pytest

from ghost import (
    control,
    files,
    mirror,
    outbox,
    runner,
    saved,
    slots,
    talk,
    topic_cleanup,
)
from ghost.bot import mirroring, topics
from ghost.bot.alerts import steps
from ghost.bot.middlewares.app_only import AppOnlyMiddleware


@pytest.fixture
def alert(context, paths):
    saved.create(paths, "trip", title="Trip plan")

    async def run(step):
        await step(context.bot, context.settings, paths)
        sent, context.bot.sent = context.bot.sent, []
        return sent

    return run


def link_of(message):
    return message["reply_markup"].inline_keyboard[0][0].web_app.url


async def test_an_answer_is_told_shortly_with_a_way_in(alert, paths):
    outbox.put(paths, "**Booked.**\n\nDetails:\nRoom 4", slot="trip")
    (sent,) = await alert(steps.alert_answers)
    assert sent["text"] == "<b>Trip plan</b>\n<b>Booked.</b>"
    assert link_of(sent) == "https://ghost.example/?task=trip"
    assert await alert(steps.alert_answers) == []
    assert talk.last(paths, "trip", 1)[0]["text"].endswith("Room 4")


async def test_a_long_answer_is_cut(alert, paths):
    outbox.put(paths, "word " * 300, slot="general")
    (sent,) = await alert(steps.alert_answers)
    assert len(sent["text"]) < 230
    assert link_of(sent).endswith("?task=ghost")


async def test_a_notice_of_no_task_is_short_and_kept_whole(alert, paths):
    outbox.put(paths, "Reminder: " + "word " * 200)
    (sent,) = await alert(steps.alert_answers)
    assert len(sent["text"]) < 230
    assert link_of(sent).endswith("?task=ghost")
    assert len(talk.last(paths, "general", 1)[0]["text"]) > 900


async def test_a_limit_is_told_with_its_reset_and_a_way_in(alert, context, paths):
    context.settings.CHAT_IN_BOT = False
    paths.topics_on.touch()
    saved.update(paths, "trip", topic=7)
    context.bot.get_me = _me
    await topics.setup(context.bot, paths, wanted=False)
    hit = {"key": "k1", "text": "Limit hit, resets 9pm", "project": "trip"}
    files.write_json(paths.limited / "k1.json", hit)
    (sent,) = await alert(steps.announce_limits)
    assert "resets 9pm" in sent["text"]
    assert "message_thread_id" not in sent
    last = sent["reply_markup"].inline_keyboard[-1][0]
    assert last.web_app.url == "https://ghost.example/?task=trip"


async def _me():
    return SimpleNamespace(username="some_bot", has_topics_enabled=True)


def test_old_topics_are_only_listed_unless_told(context, paths):
    saved.create(paths, "trip", title="Trip plan")
    saved.update(paths, "trip", topic=7)
    said = topic_cleanup.run(context.settings, paths, delete=False)
    assert "Trip plan (trip)" in said
    assert saved.get(paths, "trip").topic == 7
    context.settings.CHAT_IN_BOT = True
    with pytest.raises(ValueError, match="CHAT_IN_BOT"):
        topic_cleanup.run(context.settings, paths, delete=True)


async def test_each_need_is_told_once(alert, paths):
    body = {"project": "trip", "question": "Which flat?", "options": ["A", "B"]}
    files.write_json(paths.questions / "trip-flat.json", body)
    (sent,) = await alert(steps.alert_needs)
    assert sent["text"] == "<b>Trip plan</b> asks:\nWhich flat?"
    assert await alert(steps.alert_needs) == []
    (paths.pending / "-100777_1.txt").write_text("Hello")
    assert len(await alert(steps.alert_needs)) == 1


async def test_waiting_work_starts_without_a_message(alert, paths, monkeypatch):
    runs = []
    monkeypatch.setattr(runner, "spawn_worker", runs.append)
    entry = {"text": "go", "project": "trip", "kind": "owner", "chat_id": 1}
    control.stack(slots.scoped(paths, "trip"), entry)
    assert await alert(steps.start_waiting) == []
    assert len(runs) == 1


async def test_the_build_is_part_of_the_address(alert, context, paths):
    context.settings.APP_PAGES.mkdir()
    (context.settings.APP_PAGES / "index.html").write_text("")
    outbox.put(paths, "Hi", slot="trip")
    (sent,) = await alert(steps.alert_answers)
    assert "?v=" in link_of(sent)


@pytest.mark.parametrize(
    ("text", "is_handled"),
    [("hi", False), (None, False), ("/start", False), ("/login hh", True)],
)
async def test_the_bot_only_opens_the_app(context, text, is_handled):
    answers, handled = [], []

    async def answer(text, **_extra):
        answers.append(text)

    async def handler(event, _data):
        handled.append(event)

    event = SimpleNamespace(text=text, answer=answer)
    await AppOnlyMiddleware(context.settings)(handler, event, {})
    assert bool(handled) is is_handled
    assert bool(answers) is not is_handled


def test_without_the_app_the_chat_stays(context):
    context.settings.CHAT_IN_BOT = False
    assert not context.settings.has_chat
    context.settings.APP_URL = ""
    assert context.settings.has_chat


def test_work_in_a_window_is_written_into_the_talk(alert, paths):
    (paths.live / "s1").mkdir(parents=True)
    turn = {"id": "1", "text": "Find it"}
    files.write_json(paths.live / "s1" / "turn.json", turn)
    for _ in range(2):
        mirroring.note(paths, "trip", "s1")
    done = {**turn, "done": True, "answer": "Found"}
    files.write_json(paths.live / "s1" / "turn.json", done)
    for _ in range(2):
        mirroring.note(paths, "trip", "s1")
    assert [row["text"] for row in talk.last(paths, "trip", 5)] == ["Find it", "Found"]
    assert mirror.shown_of(paths, "s1").done
