import time
from datetime import UTC, datetime

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from ghost import accounts, doctor, limits, runlog
from ghost.bot.formatting import esc
from ghost.locales import t
from ghost.paths import StatePaths
from ghost.settings import Settings

router = Router(name="ops")
LOG_COUNT = 10
KILO = 1000


@router.message(Command("doctor"))
async def run_doctor(message: Message, settings: Settings, paths: StatePaths) -> None:
    checks = doctor.run(settings, paths)
    lines = [
        t(
            "doctor.line",
            mark=t("doctor.pass" if check.ok else "doctor.fail"),
            label=t(f"doctor.{check.key}"),
            detail=esc(check.detail),
        )
        for check in checks
    ]
    failed = sum(1 for check in checks if not check.ok)
    await message.answer(t("doctor.head", failed=failed, lines="\n".join(lines)))


def _runs_text(paths: StatePaths) -> str:
    rows = runlog.recent(paths, LOG_COUNT)
    lines = [
        t(
            "log.line",
            when=runlog.clock(row),
            project=esc(row["project"]),
            kind=esc(row["kind"]),
            seconds=row["seconds"],
            outcome=t(f"outcome.{row['outcome']}"),
            tokens=_k(_tokens(row.get("usage") or {})),
        )
        for row in reversed(rows)
    ]
    return t("log.head", lines="\n".join(lines)) if lines else t("log.none")


def _tokens(usage: dict) -> int:
    keys = ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    return sum(int(usage.get(key) or 0) for key in keys)


@router.message(Command("usage"))
async def show_usage(message: Message, settings: Settings, paths: StatePaths) -> None:
    lines = []
    for label, days in (("usage.today", 1), ("usage.week", 7)):
        total = runlog.usage_since(paths, days * runlog.DAY)
        lines.append(
            t(
                "usage.line",
                label=t(label),
                runs=total["runs"],
                tin=_k(total["tokens_in"]),
                tout=_k(total["tokens_out"]),
                cached=_k(total["cached"]),
                cost=f"{total['cost']:.2f}",
            )
        )
    text = t("usage.head", lines="\n".join(lines))
    await message.answer(
        "\n\n".join((_limits_text(settings, paths), text, _runs_text(paths)))
    )


def _limits_text(settings: Settings, paths: StatePaths) -> str:
    found = accounts.active_usage(paths, settings.ACCOUNTS)
    rows = []
    for name in limits.WINDOWS:
        window = found.get(name)
        if not window:
            rows.append(t("limits.idle", label=t(f"limits.{name}")))
            continue
        left = int(window["resets_at"] - time.time())
        rows.append(
            t(
                "limits.line",
                label=t(f"limits.{name}"),
                pct=f"{window['pct']:.0f}",
                at=datetime.fromtimestamp(window["resets_at"], tz=UTC)
                .astimezone()
                .strftime("%a %H:%M"),
                left=f"{left // 3600}h{left % 3600 // 60:02d}m",
            )
        )
    if not rows:
        return t("limits.none")
    return t("limits.head", lines="\n".join(rows))


def _k(count: int) -> str:
    return f"{count / KILO:.1f}k" if count >= KILO else str(count)
