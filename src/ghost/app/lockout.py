"""Wrong sign-ins: a few per address, somewhat more from everywhere, then a pause."""

import ipaddress
import time
from dataclasses import dataclass, field

PAUSE = 15 * 60
PER_ADDRESS = 5
OVERALL = 20
EVERYWHERE = "*"
IPV6_HOME = 64


def network_of(address: str) -> str:
    """One IPv6 home owns a whole /64, so it counts as one address."""
    try:
        found = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    if found.version == 4:  # noqa: PLR2004
        return str(found)
    return str(ipaddress.ip_network((found, IPV6_HOME), strict=False))


@dataclass
class Lockout:
    _tries: dict[str, list[float]] = field(default_factory=dict)

    def _recent(self, name: str) -> list[float]:
        since = time.time() - PAUSE
        kept = [at for at in self._tries.get(name, []) if at > since]
        if kept:
            self._tries[name] = kept
        else:
            self._tries.pop(name, None)
        return kept

    def wait(self, address: str, *, is_owner_telegram: bool = False) -> int:
        """Seconds until this address may try again, 0 when it may now.

        Strangers can fill the overall limit, so the owner's own Telegram skips it.
        """
        limits = {network_of(address): PER_ADDRESS}
        if not is_owner_telegram:
            limits[EVERYWHERE] = OVERALL
        for name, limit in limits.items():
            tries = self._recent(name)
            if len(tries) >= limit:
                return max(1, int(tries[-limit] + PAUSE - time.time()))
        return 0

    def count(self, address: str) -> None:
        """Counted before the check, so parallel tries cannot pass the limit."""
        for name in list(self._tries):
            self._recent(name)
        now = time.time()
        for name in (network_of(address), EVERYWHERE):
            self._tries.setdefault(name, []).append(now)

    def forgive(self, address: str) -> None:
        """The right password: the tries of this address are forgotten."""
        mine = self._tries.pop(network_of(address), [])
        everywhere = self._tries.get(EVERYWHERE, [])
        self._tries[EVERYWHERE] = [at for at in everywhere if at not in mine]
