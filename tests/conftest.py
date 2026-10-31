import pytest

from ghost.paths import StatePaths


@pytest.fixture
def paths(tmp_path):
    state = StatePaths(tmp_path)
    state.ensure()
    return state
