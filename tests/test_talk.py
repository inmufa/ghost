from ghost import chat, outbox, talk


def said(paths, slot):
    return [(row["from"], row["text"]) for row in talk.last(paths, slot, 50)]


def test_messages_keep_their_order(paths):
    talk.add(paths, "shop", "me", "hi", ["a.png"])
    outbox.put(paths, "hello", slot="shop")
    assert said(paths, "shop") == [("me", "hi"), ("ghost", "hello")]
    assert talk.last(paths, "shop", 50)[0]["files"] == ["a.png"]
    assert talk.last(paths, "shop", 1)[0]["text"] == "hello"


def test_notices_without_a_task_are_not_talk(paths):
    outbox.put(paths, "reminder")
    assert not (paths.root / "talk").exists()


def test_team_work_shows_in_its_task(paths):
    outbox.put(paths, "done", slot="shop.team")
    assert said(paths, "shop") == [("ghost", "done")]


def test_old_exchanges_are_taken_over_once(paths):
    chat.remember(paths, "shop", tokens=1, ask="old ask", answer="old answer")
    assert said(paths, "shop") == [("me", "old ask"), ("ghost", "old answer")]
    talk.add(paths, "shop", "me", "new")
    assert len(talk.last(paths, "shop", 50)) == 3


def test_an_answer_already_in_the_chat_log_is_not_doubled(paths):
    answer = "a" * (chat.ANSWER_CHARS + 50)
    chat.remember(paths, "shop", tokens=1, ask="ask", answer=answer)
    talk.add(paths, "shop", "ghost", answer)
    assert said(paths, "shop") == [("me", "ask"), ("ghost", answer)]


def test_broken_lines_are_skipped(paths):
    talk.add(paths, "shop", "me", "one")
    with (paths.root / "talk" / "shop.jsonl").open("a") as file:
        file.write("{half\n")
    assert said(paths, "shop") == [("me", "one")]
