import pytest

from ghost.paths import StatePaths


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
