from ghost import accounts, outbox
from ghost.bot import layout
from ghost.bot.formatting import to_html


def test_details_mark_folds_the_rest():
    [part] = layout.parts("Done, pushed.\n\nDetails:\n- **a** <b>\n- c")
    assert part.html == (
        "Done, pushed.\n\n<blockquote expandable>• <b>a</b> &lt;b&gt;\n• c</blockquote>"
    )


def test_short_answers_are_not_folded():
    assert layout.parts("Yes.")[0].html == "Yes."


def test_long_answer_keeps_its_start_and_its_question_visible():
    text = "Two tasks are open.\n\n" + "\n\n".join(["fact " * 40] * 5)
    [part] = layout.parts(f"{text}\n\nWhich one first?")
    assert part.html.startswith("Two tasks are open.")
    assert part.html.endswith("</blockquote>\n\nWhich one first?")


def test_very_long_answer_fits_telegram_and_every_part_is_closed():
    found = layout.parts("Start.\n\n" + "word " * 3000)
    assert len(found) > 1
    for part in found:
        assert len(part.plain) <= outbox.CHUNK
        assert part.html.count("<blockquote") == part.html.count("</blockquote>")


def test_code_blocks_and_links():
    assert to_html("```env\nA=<1>\n```") == "<pre>A=&lt;1&gt;</pre>"
    assert to_html("[MR](https://x.uz/1)") == '<a href="https://x.uz/1">MR</a>'


def test_weekly_and_session_limits_are_recognised():
    for kind in ("weekly", "5-hour", "session"):
        text = f"You've hit your {kind} limit · resets 1pm (Asia/Tashkent)"
        assert accounts.is_limit(text, error=False)
    assert accounts.is_limit("You've hit your limit", error=False)


def test_tables_become_lists():
    [part] = layout.parts(
        "Commits:\n\n| Id | What |\n|---|---|\n| a1 | fix |\n| b2 | add |"
    )
    assert part.html == "Commits:\n\n• a1 · fix\n• b2 · add"
