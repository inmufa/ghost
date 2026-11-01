from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from ghost import doctor, runlog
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


@router.message(Command("log"))
async def show_log(message: Message, paths: StatePaths) -> None:
    rows = runlog.recent(paths, LOG_COUNT)
    if not rows:
        await message.answer(t("log.none"))
        return
    lines = [
        t(
            "log.line",
            when=runlog.clock(row),
            project=esc(row["project"]),
            kind=esc(row["kind"]),
            seconds=row["seconds"],
            outcome=t(f"outcome.{row['outcome']}"),
        )
        for row in reversed(rows)
    ]
    await message.answer(t("log.head", lines="\n".join(lines)))


@router.message(Command("usage"))
async def show_usage(message: Message, paths: StatePaths) -> None:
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
    await message.answer(t("usage.head", lines="\n".join(lines)))


def _k(count: int) -> str:
    return f"{count / KILO:.1f}k" if count >= KILO else str(count)
