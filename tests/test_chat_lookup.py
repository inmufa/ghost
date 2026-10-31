from ghost import chat_lookup

DIALOGS = [
    ("KiGo SPORT * MATCH * PLAY", -100, "group"),
    ("Anvar PM KiGo", 7, "dm"),
    ("Lapka Dev", 9, "dm"),
]


def test_match_is_case_insensitive_and_partial():
    assert [d[1] for d in chat_lookup.match(DIALOGS, "kigo")] == [-100, 7]


def test_match_returns_nothing_for_an_unknown_name():
    assert chat_lookup.match(DIALOGS, "zzz") == []


def test_match_is_capped():
    many = [(f"chat {i}", i, "dm") for i in range(40)]
    assert len(chat_lookup.match(many, "chat")) == chat_lookup.MAX_RESULTS


def test_requests_are_taken_once(paths):
    chat_lookup.ask(paths, "  lapka ")
    assert chat_lookup.take(paths) == ["lapka"]
    assert chat_lookup.take(paths) == []
