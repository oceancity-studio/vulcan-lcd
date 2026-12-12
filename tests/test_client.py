"""The client's flows against a scripted transport: reads, uploads, keep-alive."""

from __future__ import annotations

import pytest

import vulcan_lcd
from vulcan_lcd import LcdClient, LcdError, UploadError, commands, frames
from helpers import FakeClock, ScriptTransport

LIST_WITH_ONE = frames.build(commands.CMD_LIST, commands.encode_list_entry(
    "img1.h264", 135553))
SPACE = frames.build(commands.CMD_QUERY_SPACE,
                     (90439680).to_bytes(4, "big") + (91160576).to_bytes(4, "big"))
ACCEPT = frames.build(commands.CMD_ANNOUNCE, b"\x00\x00\x01")


def _lcd3_client(replies):
    return LcdClient(ScriptTransport(replies, is_lcd3=True), sleep=lambda s: None)


# ---- reads ----

def test_client_read_trio_against_scripted_replies():
    e01f = frames.build(commands.CMD_STATE,
                        bytes.fromhex("0a000110" + "00ff" + "01")
                        + b"default.h264\x00")
    lcd = _lcd3_client([LIST_WITH_ONE, SPACE, e01f])
    assert lcd.is_lcd3
    assert lcd.list_files() == [("img1.h264", 135553)]
    assert lcd.query_space() == (90439680, 91160576)
    assert lcd.query_state()["current_file"] == "default.h264"


def test_client_as_context_manager_closes_the_transport():
    closed = []
    transport = ScriptTransport()
    transport.close = lambda: closed.append(True)
    with LcdClient(transport) as lcd:
        assert lcd.is_lcd3
    assert closed == [True]


def test_find_without_a_screen_raises(monkeypatch):
    monkeypatch.setattr(vulcan_lcd.device, "find_port", lambda: None)
    with pytest.raises(LcdError):
        LcdClient.find()


# ---- uploads ----

def test_client_upload_lcd3_happy_path():
    content = b"z" * 50
    name = "img5.h264"
    e619_after = frames.build(
        commands.CMD_LIST,
        commands.encode_list_entry("img1.h264", 135553)
        + commands.encode_list_entry(name, len(content)))
    lcd = _lcd3_client([LIST_WITH_ONE, SPACE, ACCEPT, ACCEPT, e619_after])
    ret = lcd.upload(content, name)
    assert ret == name
    # Write order: list query -> space query -> mode registration -> data block -> list push -> check
    assert lcd._t.written[2] == commands.mode_upload_announce(
        name, len(content), sum(content) & 0xFFFF, lang=0)
    assert lcd._t.written[3][5:7] == b"\xe4\x1b"          # the data block


def test_client_upload_reports_progress():
    name = "img5.h264"
    e619_after = frames.build(commands.CMD_LIST,
                              commands.encode_list_entry(name, 100))
    lcd = _lcd3_client([LIST_WITH_ONE, SPACE, ACCEPT, ACCEPT, e619_after])
    seen = []
    lcd.upload(b"z" * 100, name, progress=lambda sent, total: seen.append((sent, total)))
    assert seen == [(100, 100)]


def test_client_upload_rejected_mode_raises():
    reject = frames.build(commands.CMD_ANNOUNCE, b"\x00\x00\x04")
    lcd = _lcd3_client([LIST_WITH_ONE, SPACE, reject, LIST_WITH_ONE])
    with pytest.raises(UploadError, match="rejected the mode registration"):
        lcd.upload(b"z" * 50, "img5.h264")
    for w in lcd._t.written:
        assert w[5:7] != b"\xe4\x1b"                      # no data block was sent


def test_client_upload_first_generation_uses_the_legacy_announce():
    content = b"z" * 50
    name = "img2.pak"
    e619_after = frames.build(commands.CMD_LIST,
                              commands.encode_list_entry(name, len(content)))
    lcd = LcdClient(ScriptTransport([LIST_WITH_ONE, SPACE, ACCEPT, ACCEPT, e619_after],
                                    is_lcd3=False),
                    sleep=lambda s: None)
    lcd.upload(content, name)
    assert lcd._t.written[2] == commands.announce_legacy(
        name, len(content), sum(content) & 0xFFFF)
    assert lcd._t.written[3][5:7] == b"\xe4\x1b"


def test_client_upload_refuses_when_space_is_short():
    tight = frames.build(commands.CMD_QUERY_SPACE,
                         (60).to_bytes(4, "big") + (91160576).to_bytes(4, "big"))
    lcd = _lcd3_client([LIST_WITH_ONE, tight])
    with pytest.raises(UploadError, match="not enough space"):
        lcd.upload(b"z" * 5000, "img5.h264")
    assert len(lcd._t.written) == 2                       # nothing but the two queries


# ---- keep-alive ----

class StopAt:
    """A stop_event that reports "stop" once the fake clock passes a time."""

    def __init__(self, clock: FakeClock, at: float) -> None:
        self.clock = clock
        self.at = at

    def is_set(self) -> bool:
        return self.clock() >= self.at


def _playing_client():
    transport = ScriptTransport()
    clock = FakeClock()
    return LcdClient(transport, sleep=clock.sleep, clock=clock), transport, clock


def test_play_loop_resends_the_play_command_every_second():
    lcd, transport, clock = _playing_client()
    lcd.play_loop("img1.h264", stop_event=StopAt(clock, 1002.5))
    assert transport.written == [commands.play("img1.h264")] * 3   # at 0s, 1s and 2s


def test_play_loop_honours_a_custom_interval():
    lcd, transport, clock = _playing_client()
    lcd.play_loop("img1.h264", interval=0.5, stop_event=StopAt(clock, 1001.25))
    assert transport.written == [commands.play("img1.h264")] * 3   # at 0s, 0.5s and 1s


def test_play_loop_runs_until_ctrl_c():
    class Interrupting(ScriptTransport):
        def write(self, data):
            if self.written:
                raise KeyboardInterrupt
            super().write(data)

    clock = FakeClock()
    lcd = LcdClient(Interrupting(), sleep=clock.sleep, clock=clock)
    with pytest.raises(KeyboardInterrupt):
        lcd.play_loop("img1.h264")


# ---- public surface ----

def test_everything_exported_exists():
    for name in vulcan_lcd.__all__:
        assert hasattr(vulcan_lcd, name), name
