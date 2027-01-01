from pathlib import Path

import pytest

from ghost import private


@pytest.mark.parametrize(
    "name",
    [
        ".env",
        ".env.production",
        "deploy/prod.env",
        ".ENV",
        "me.session",
        "me.session-journal",
        "certs/server.KEY",
        "id_ed25519",
        "google-credentials.json",
        "secrets/readme.md",
        "token.json",
        ".git/config",
        ".ssh/known_hosts",
        "profile/Cookies",
        "Login Data",
    ],
)
def test_secret_files_are_private(name):
    assert private.is_private(Path("/home/me/projects/shop", name))


@pytest.mark.parametrize("name", ["src/app.py", "docs/environment.md", "session.py"])
def test_normal_files_are_not(name):
    assert not private.is_private(Path("/home/me/projects/shop", name))


@pytest.mark.parametrize(
    "line",
    [
        'password = "hunter2hunter2"',
        "API_KEY='hunter2hunter2'",
        "DB_PASSWORD=hunter2hunter2",
        "12  DB_PASSWORD=hunter2hunter2",
        "app/conf.py:7:DB_PASSWORD=hunter2hunter2",
        "+DB_PASSWORD=hunter2hunter2",
        "db_password: hunter2hunter2",
        '"client_secret": "hunter2hunter2"',
        "postgres://me:hunter2hunter2@db/shop",
        "-----BEGIN RSA PRIVATE KEY-----\nhunter2hunter2\n-----END RSA PRIVATE KEY-----",
        "-----BEGIN PRIVATE KEY-----\nhunter2hunter2",
    ],
)
def test_secret_values_are_covered(line):
    assert "hunter2" not in private.cover(line)


@pytest.mark.parametrize(
    "line",
    [
        "token = make_token(user)",
        "def check(password: str) -> bool:",
        'password = ""',
        "https://example.com/path",
    ],
)
def test_normal_code_stays_readable(line):
    assert private.cover(line) == line
