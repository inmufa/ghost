import pytest

from ghost.paths import StatePaths
from ghost.settings import get_settings


@pytest.fixture(autouse=True)
def own_state(tmp_path, monkeypatch):
    """Tests never read the state of the installed Ghost."""
    monkeypatch.setenv("STATE_DIR", str(tmp_path / "own-state"))
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def paths(tmp_path):
    state = StatePaths(tmp_path)
    state.ensure()
    return state


@pytest.fixture
def settings_for(tmp_path):
    from ghost.settings import Settings  # noqa: PLC0415

    def make(paths):
        return Settings(
            STATE_DIR=paths.root, TOKENS_DIR=tmp_path / "tokens", _env_file=None
        )

    return make
