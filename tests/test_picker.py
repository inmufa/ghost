from ghost.picker import Row, matching, move

ROWS = [
    Row("general", "Main chat"),
    Row("flat", "Flat search", where="~/tasks/flat"),
    Row("", "Other recent sessions", head=True),
    Row("abc", "Fix login", where="~/projects/shop"),
]


def test_arrows_skip_headings_and_stop_at_the_ends():
    assert move(ROWS, 1, 1) == 3
    assert move(ROWS, 3, -1) == 1
    assert move(ROWS, 3, 1) == 3
    assert move(ROWS, 0, -1) == 0


def test_typing_filters_by_title_and_folder():
    assert matching(ROWS, "") == ROWS
    assert [r.key for r in matching(ROWS, "shop log")] == ["abc"]
    assert matching(ROWS, "nothing") == []
