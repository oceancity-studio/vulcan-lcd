"""The scripts in examples/ are run for real, against the fake screen."""

import runpy
import sys
from pathlib import Path

import pytest

import vulcan_lcd
import vulcan_lcd.device as device
from vulcan_lcd import LcdClient
from vulcan_lcd.fake import FakeLink, FakeScreen

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def fake_screen(monkeypatch):
    """One fake second-generation screen for the whole test, reached through a made-up port."""
    screen = FakeScreen()

    class FakeTransport(FakeLink):
        def __init__(self, port: str, baudrate: int = 115200) -> None:
            super().__init__(screen)
            self.port = port
            self.is_lcd3 = True

    monkeypatch.setattr(device, "find_port", lambda: "FAKE")
    monkeypatch.setattr(vulcan_lcd, "find_port", lambda: "FAKE")
    monkeypatch.setattr(device, "SerialTransport", FakeTransport)
    # The client pauses a real second after registering; tests have no reason to wait.
    monkeypatch.setattr(device, "MODE_ACK_WAIT", 0.0)
    monkeypatch.setattr(device, "FINAL_WAIT", 0.0)
    return screen


@pytest.fixture
def no_keep_alive(monkeypatch):
    """Record the keep-alive call instead of running it: the loop never ends by itself
    (it is covered in test_client.py)."""
    calls = []
    monkeypatch.setattr(device.LcdClient, "play_loop",
                        lambda self, name, **kw: calls.append(name))
    return calls


def _run(monkeypatch, capsys, script: str, *args: str) -> str:
    monkeypatch.setattr(sys, "argv", [script, *args])
    runpy.run_path(str(EXAMPLES / script), run_name="__main__")
    return capsys.readouterr().out


def _clip(tmp_path) -> str:
    clip = tmp_path / "loop.h264"
    clip.write_bytes(b"\x00\x00\x00\x01" + b"z" * 4096)
    return str(clip)


def _preload(screen, *names: str) -> None:
    """Put files on the fake screen through a client, without spending real time."""
    link = FakeLink(screen)
    link.is_lcd3 = True
    lcd = LcdClient(link, sleep=lambda s: None)
    for name in names:
        lcd.upload(b"x" * 10, name)


def test_01_find_screen_prints_the_state(fake_screen, monkeypatch, capsys):
    out = _run(monkeypatch, capsys, "01_find_screen.py")
    assert "screen found on FAKE" in out
    assert "LCD3 (second)" in out
    assert "bytes free" in out


def test_02_picks_the_first_slot_on_an_empty_screen(
        fake_screen, no_keep_alive, monkeypatch, capsys, tmp_path):
    out = _run(monkeypatch, capsys, "02_upload_and_play.py", _clip(tmp_path))
    assert "uploading 4100 bytes as img1.h264" in out
    assert "uploading: 4100/4100 bytes" in out
    assert "('img1.h264', 4100)" in out
    assert no_keep_alive == ["img1.h264"]
    assert fake_screen.playing_now() == "__default__"     # the loop was replaced, nothing was played


def test_02_takes_the_number_after_the_highest_slot(
        fake_screen, no_keep_alive, monkeypatch, capsys, tmp_path):
    _preload(fake_screen, "img1.h264", "img2.h264")
    out = _run(monkeypatch, capsys, "02_upload_and_play.py", _clip(tmp_path))
    assert "uploading 4100 bytes as img3.h264" in out
    assert "('img3.h264', 4100)" in out
    assert no_keep_alive == ["img3.h264"]


def test_02_uses_the_slot_number_it_is_given(
        fake_screen, no_keep_alive, monkeypatch, capsys, tmp_path):
    _preload(fake_screen, "img1.h264", "img2.h264")
    out = _run(monkeypatch, capsys, "02_upload_and_play.py", _clip(tmp_path), "2")
    assert "uploading 4100 bytes as img2.h264" in out     # an existing number is overwritten
    assert no_keep_alive == ["img2.h264"]


def test_02_rejects_a_slot_that_is_not_a_number(fake_screen, monkeypatch, capsys, tmp_path):
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, capsys, "02_upload_and_play.py", _clip(tmp_path), "two")
    assert "02_upload_and_play.py loop.h264" in str(excinfo.value)


def test_03_keeps_a_file_that_is_already_there(fake_screen, monkeypatch, capsys):
    _preload(fake_screen, "img1.h264")
    out = _run(monkeypatch, capsys, "03_keep_alive.py", "img1.h264", "0.05")
    assert "playing img1.h264 for 0.05s" in out


def test_03_without_a_time_limit_runs_until_interrupted(
        fake_screen, no_keep_alive, monkeypatch, capsys):
    _preload(fake_screen, "img1.h264")
    out = _run(monkeypatch, capsys, "03_keep_alive.py", "img1.h264")
    assert "press Ctrl-C to stop" in out
    assert no_keep_alive == ["img1.h264"]


def test_03_refuses_a_file_that_is_not_on_the_screen(fake_screen, monkeypatch, capsys):
    with pytest.raises(SystemExit, match="is not on the screen"):
        _run(monkeypatch, capsys, "03_keep_alive.py", "img9.h264", "0.01")


def test_02_without_arguments_prints_usage(monkeypatch, capsys):
    with pytest.raises(SystemExit) as excinfo:
        _run(monkeypatch, capsys, "02_upload_and_play.py")
    assert "02_upload_and_play.py loop.h264" in str(excinfo.value)
