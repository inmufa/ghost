"""File names that sort by time and differ between processes."""

import os
import time

PID_DIGITS = 1000


def new() -> str:
    """The clock has microsecond steps, so the last three digits carry the process."""
    now = time.time_ns()
    return str(now - now % PID_DIGITS + os.getpid() % PID_DIGITS)
