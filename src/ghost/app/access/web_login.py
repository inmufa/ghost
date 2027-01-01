"""`ghost web-login`: the owner types the login and password of the app, hidden."""

import getpass

from ghost.app.access import devices, password
from ghost.paths import StatePaths
from ghost.settings import Settings


def ask(settings: Settings, paths: StatePaths) -> str:
    """Save the pair and sign every device out; returns what to tell the owner."""
    login = input("Login: ").strip()
    secret = getpass.getpass(
        f"Password, {password.MIN_LENGTH} characters or more (hidden): "
    )
    if problem := password.problem(login, secret):
        raise ValueError(problem)
    if getpass.getpass("The same password again (hidden): ") != secret:
        msg = "the two passwords differ"
        raise ValueError(msg)
    password.save(settings.APP_FILE, login, secret)
    count = devices.sign_out(paths)
    return f"saved. Signed out: {count} device(s)"
