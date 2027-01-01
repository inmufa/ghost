import plistlib
import sys

import pytest

from ghost import service, tunnel
from ghost.settings import ROOT, Settings

PORT_TAKEN = "Error: remote port forwarding failed for listen port 8765"


@pytest.fixture
def alarm():
    told, clock = [], [1000.0]
    made = tunnel.Alarm(told.append, now=lambda: clock[0])
    made.told_texts, made.clock = told, clock
    return made


def test_the_way_is_open_on_the_server_itself_only():
    command = tunnel.command(Settings(_env_file=None))
    assert command[command.index("-R") + 1] == "127.0.0.1:8765:127.0.0.1:8907"
    assert command[-1].startswith("ghost@")
    for option in (
        "ExitOnForwardFailure=yes",
        "BatchMode=yes",
        "ServerAliveInterval=15",
    ):
        assert option in command
    assert "StrictHostKeyChecking=yes" in command


def test_a_taken_port_that_stays_taken_is_told_once(alarm):
    mark = tunnel.trouble_in(PORT_TAKEN)
    alarm.heard(mark)
    assert alarm.told_texts == []
    for _ in range(3):
        alarm.clock[0] += 200
        alarm.heard(mark)
    assert len(alarm.told_texts) == 1
    assert "port" in alarm.told_texts[0]


def test_a_port_that_comes_back_after_sleep_is_not_told(alarm):
    mark = tunnel.trouble_in(PORT_TAKEN)
    alarm.heard(mark)
    alarm.clock[0] += 60
    alarm.heard("")
    alarm.clock[0] += 600
    alarm.heard(mark)
    assert alarm.told_texts == []


def test_a_refused_key_is_told_at_once(alarm):
    alarm.heard(tunnel.trouble_in("ghost@server: Permission denied (publickey)."))
    assert len(alarm.told_texts) == 1


def test_being_offline_is_only_logged(alarm, caplog):
    caplog.set_level("INFO")
    script = "import sys; print('ssh: Could not resolve hostname', file=sys.stderr)"
    tunnel.once([sys.executable, "-c", script], alarm)
    assert alarm.told_texts == []
    assert "Could not resolve" in caplog.text


def test_what_ssh_says_reaches_the_log_and_the_alarm(alarm, caplog):
    caplog.set_level("INFO")
    script = f"import sys; print({PORT_TAKEN!r}, file=sys.stderr); sys.exit(255)"
    tunnel.once([sys.executable, "-c", script], alarm)
    out = caplog.text
    assert PORT_TAKEN in out
    assert "code 255" in out
    assert alarm.mark


@pytest.fixture
def mac(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(service, "AGENTS", tmp_path / "agents")
    monkeypatch.setattr(service.sys, "platform", "darwin")
    monkeypatch.setattr(
        service.subprocess, "run", lambda args, **_: calls.append(args[1])
    )
    return calls


def test_on_puts_the_job_in_place_and_off_takes_it_away(mac, tmp_path):
    service.tunnel_on()
    file = tmp_path / "agents" / "com.ghost.tunnel.plist"
    job = plistlib.loads(file.read_bytes())
    assert job["ProgramArguments"] == [sys.executable, "-m", "ghost.tunnel"]
    assert job["WorkingDirectory"] == str(ROOT)
    assert job["KeepAlive"] is True
    assert "__" not in file.read_text().split("-->")[1]
    assert mac == ["bootout", "bootstrap"]
    service.tunnel_off()
    assert not file.exists()
    assert mac[-1] == "bootout"


def test_the_server_itself_needs_no_tunnel(monkeypatch):
    monkeypatch.setattr(service.sys, "platform", "linux")
    with pytest.raises(ValueError, match="Mac"):
        service.tunnel_on()
