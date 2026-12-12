"""Software model of the screen (fake screen): develop and test without hardware.

It answers the host side the way the device does, following the protocol
notes:

- EA15 space query: replies with 8 bytes (free space, 4B big-endian, plus the
  4 opaque tail bytes seen in captures);
- E01F state query: replies with brightness, firmware version, OPType,
  device ID and the file currently playing (the built-in animation is
  reported under its real name, ``default.h264``);
- E11E setting write: stores the brightness so the state query shows it;
  no reply;
- E31C announce / E41B block acknowledgements (block numbers start at 0; can
  be told to demand one resend or to reject an announce);
- slot rule: a new file only registers under "highest existing slot number
  + 1"; skipped numbers are dropped silently (the acknowledgement still looks
  normal);
- E619 with an empty payload is a query and returns the list; E619 with
  entries is the vendor's "list push" and is only recorded, it changes
  nothing;
- E51A plays a file; when the play command stops coming (1.5 s by default,
  stricter than real hardware on purpose) the screen falls back to its
  built-in animation;
- E718 deletes a file.

These are modelled behaviours, not measurements. The list of what is assumed
and what has been checked against real hardware is in
``docs/fake-screen-assumptions.md``.

Usage::

    from vulcan_lcd import LcdClient
    from vulcan_lcd.fake import FakeLink, FakeScreen

    screen = FakeScreen()
    link = FakeLink(screen)
    link.is_lcd3 = True                     # omit for a first-generation screen
    lcd = LcdClient(link, sleep=lambda s: None)
    lcd.upload(b"...", "img1.h264")
"""

from __future__ import annotations

import re
import time

from vulcan_lcd import commands, frames

DEFAULT_ANIMATION = "__default__"              # stand-in name for the built-in animation
BUILT_IN_ANIMATION = "default.h264"            # what a real screen calls its built-in animation
DEFAULT_TOTAL_SPACE = 61 * 1024 * 1024         # about 61MB (first-generation measurement)
DEFAULT_HEARTBEAT_TIMEOUT = 1.5                # how long without E51A before falling back
_SPACE_REPLY_TAIL = bytes.fromhex("1E3DC000")  # last 4 bytes of an EA15 reply, copied from a capture

_SLOT_RE = re.compile(r"img(\d+)\.(?:pak|h264)")   # slots of both generations


class FakeScreen:
    """Device-side behaviour model. Connect it to an LcdClient with a FakeLink."""

    def __init__(self, total_space: int = DEFAULT_TOTAL_SPACE,
                 heartbeat_timeout: float = DEFAULT_HEARTBEAT_TIMEOUT,
                 clock=time.monotonic) -> None:
        self._total = total_space
        self._heartbeat_timeout = heartbeat_timeout
        self._clock = clock
        self._files: dict[str, bytes] = {}
        self._reader = frames.FrameReader()
        self._pending: dict | None = None
        self._current = DEFAULT_ANIMATION
        self._last_play: float | None = None
        self.rx_log: list[tuple[int, bytes]] = []                 # every command received
        self.notified_lists: list[list[tuple[str, int]]] = []     # every list push received
        # fault-injection knobs (all off by default)
        self.announce_status: int = commands.ACK_ACCEPT
        self.resend_block_once: int | None = None
        self._resend_triggered = False
        # what the E01F state query reports
        self.brightness: int = 10
        self.firmware: tuple[int, int] = (1, 16)
        self.op_type: int = 0xFF
        self.device_id: int = 0x01

    # ---- observation points ----

    def remaining_space(self) -> int:
        return self._total - sum(len(f) for f in self._files.values())

    def _state_frame(self) -> bytes:
        """E01F reply: brightness | 00 | major | minor | 00 | OPType | ID | file name + 00."""
        current = self.playing_now()
        shown = BUILT_IN_ANIMATION if current == DEFAULT_ANIMATION else current
        return (bytes([self.brightness, 0x00, self.firmware[0], self.firmware[1],
                       0x00, self.op_type, self.device_id])
                + shown.encode("ascii") + b"\x00")

    def playing_now(self) -> str:
        """What is playing right now. Falls back to the built-in animation when play commands stop."""
        if (self._current != DEFAULT_ANIMATION and self._last_play is not None
                and self._clock() - self._last_play > self._heartbeat_timeout):
            self._current = DEFAULT_ANIMATION
        return self._current

    def process(self, chunk: bytes, respond) -> None:
        """Feed in bytes from the host; reply frames are handed to ``respond(bytes)``."""
        for cmd, data in self._reader.feed(chunk):
            for reply in self._handle(cmd, data):
                respond(reply)

    # ---- device-side behaviour ----

    def _handle(self, cmd: int, data: bytes) -> list[bytes]:
        self.rx_log.append((cmd, data))
        if cmd == commands.CMD_QUERY_SPACE:
            body = self.remaining_space().to_bytes(4, "big") + _SPACE_REPLY_TAIL
            return [frames.build(cmd, body)]
        if cmd == commands.CMD_STATE:
            return [frames.build(cmd, self._state_frame())]
        if cmd == commands.CMD_SET_SETTING:
            if data:                               # brightness is the only setting the host writes
                self.brightness = data[0]
            return []
        if cmd == commands.CMD_ANNOUNCE:
            return [self._handle_announce(data)]
        if cmd == commands.CMD_DATA:
            return [self._handle_block(data)]
        if cmd == commands.CMD_PLAY:
            name = data[:-1].decode("ascii")
            if name in self._files:            # unknown file names are ignored
                self._current = name
                self._last_play = self._clock()
            return []
        if cmd == commands.CMD_LIST:
            if not data:                       # empty payload = query, return the full list
                entries = [(name, len(content)) for name, content in sorted(
                    self._files.items(), key=lambda kv: _slot_no(kv[0]) or 0)]
                return [frames.build(cmd, b"".join(commands.encode_list_entry(n, s)
                                                   for n, s in entries))]
            self.notified_lists.append(commands.parse_list_reply(data))
            return []                          # entries = list push, recorded only
        if cmd == commands.CMD_DELETE:
            self._files.pop(data[1:-1].decode("ascii"), None)
            return []
        return []

    def _handle_announce(self, data: bytes) -> bytes:
        # Layout: flags(2B) + size(3B) + checksum(2B) + version(1B) + file name + 00.
        # A second-generation registration (00 | size 4B | sum 2B | lang | name) lines up
        # with the same offsets for files smaller than 16MB, so one parser serves both.
        name = data[8:-1].decode("ascii")
        size = int.from_bytes(data[2:5], "big")
        pak_sum = int.from_bytes(data[5:7], "big")
        self._pending = {
            "name": name, "size": size, "sum": pak_sum,
            "doomed": not self._slot_allows(name),
            "next_block": 0, "buf": bytearray(),
        }
        # Acknowledgement: 00 00 + status. A skipped slot still gets a normal
        # acknowledgement (the drop is silent on the device side).
        return frames.build(commands.CMD_ANNOUNCE, b"\x00\x00" + bytes([self.announce_status]))

    def _handle_block(self, data: bytes) -> bytes:
        no = int.from_bytes(data[:2], "big")
        payload = data[2:]
        p = self._pending
        if p is None:
            return self._ack(no, commands.ACK_RESEND)
        if self.resend_block_once == no and not self._resend_triggered:
            self._resend_triggered = True
            return self._ack(no, commands.ACK_RESEND)
        if no != p["next_block"]:
            return self._ack(p["next_block"], commands.ACK_RESEND)
        p["buf"] += payload
        p["next_block"] += 1
        if len(p["buf"]) >= p["size"]:
            self._finalize()
        return self._ack(no, commands.ACK_ACCEPT)

    def _ack(self, block_no: int, status: int) -> bytes:
        return frames.build(commands.CMD_ANNOUNCE,
                            block_no.to_bytes(2, "big") + bytes([status]))

    def _finalize(self) -> None:
        p = self._pending
        self._pending = None
        if p is None or p["doomed"]:
            return
        if len(p["buf"]) != p["size"] or len(p["buf"]) > self.remaining_space():
            return
        self._files[p["name"]] = bytes(p["buf"])

    def _slot_allows(self, name: str) -> bool:
        """Slot rule: only "highest existing number + 1" registers; overwriting a name is fine."""
        if name in self._files:
            return True
        n = _slot_no(name)
        if n is None:
            return False
        return n == max((_slot_no(k) or 0 for k in self._files), default=0) + 1


def _slot_no(name: str) -> int | None:
    m = _SLOT_RE.fullmatch(name)
    return int(m.group(1)) if m else None


class FakeLink:
    """In-memory transport: host writes go straight to the fake screen, replies land in the read buffer."""

    def __init__(self, screen: FakeScreen) -> None:
        self._screen = screen
        self._inbox = bytearray()
        self.write_sizes: list[int] = []       # bytes per write (handy for checking slicing)

    def write(self, data: bytes) -> None:
        self.write_sizes.append(len(data))
        self._screen.process(data, self._inbox.extend)

    def read(self, size: int = 4096, timeout: float | None = None) -> bytes:
        out = bytes(self._inbox[:size])
        del self._inbox[:size]
        return out

    def close(self) -> None:
        pass
