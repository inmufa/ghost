"""What must never be shown from a project folder: secret files and secret values."""

import re
from fnmatch import fnmatchcase
from pathlib import Path

from ghost import mirror

NAMES = (
    ".env*",
    "*.env",
    "*.session",
    "*.session-*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.p8",
    "*.jks",
    "*.keystore",
    "*.kdbx",
    "*.tfvars",
    "id_rsa*",
    "id_ed25519*",
    "id_ecdsa*",
    "*credential*",
    "*secrets*",
    "*token*.json",
    "service-account*",
    ".npmrc",
    ".pypirc",
    ".netrc",
    ".pgpass",
    ".htpasswd",
    ".git",
    ".ssh",
    ".aws",
    ".gnupg",
    "cookies*",
    "login data*",
    "local state",
)
_WORD = (
    r"(?:pass(?:word|wd|phrase)?|secret|token|api_?-?key|private_?key|auth_?key|dsn)"
)
_RULES = (
    (
        re.compile(
            r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*-----|\Z)", re.S
        ),
        mirror.HIDDEN,
    ),
    (re.compile(r"(://[^\s/:@\"']*:)[^\s/@\"']+@"), rf"\1{mirror.HIDDEN}@"),
    (
        re.compile(rf"(?i)({_WORD}\w*[\"']?\s*[:=]>?\s*)([\"'])(?!\2)[^\"'\n]+\2"),
        rf"\1\2{mirror.HIDDEN}\2",
    ),
    (
        re.compile(rf"(?im)(?<![^\s:+-])(\w*{_WORD}\w*=)[^\s\"'(]+[ \t]*$"),
        rf"\1{mirror.HIDDEN}",
    ),
    (
        re.compile(
            rf"(?im)(?<![^\s:+-])([\w-]*{_WORD}[\w-]*:[ \t]+)[^\s\"'{{\[(,]+[ \t]*$"
        ),
        rf"\1{mirror.HIDDEN}",
    ),
)


def is_private(path: Path) -> bool:
    """Any part of the path counts, in any letter case, as the Mac ignores it."""
    parts = [part.lower() for part in path.parts]
    return any(fnmatchcase(part, name) for part in parts for name in NAMES)


def excludes() -> list[str]:
    """The same names as git pathspecs, with all that lies inside such folders."""
    return [
        f":(exclude,glob,icase)**/{name}{inside}"
        for name in NAMES
        for inside in ("", "/**")
    ]


def cover(text: str) -> str:
    for rule, instead in _RULES:
        text = rule.sub(instead, text)
    return mirror.redact(text)
