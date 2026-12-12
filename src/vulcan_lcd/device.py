"""Device client for the LCD5A smart screen: connect, upload, play, query, delete, settings.

The transport is either a real serial port (:class:`SerialTransport`) or any
object with ``write`` / ``read`` / ``close`` methods (a test double such as
:class:`vulcan_lcd.fake.FakeLink`). The upload flow branches on the screen
generation:

- LCD3 (18D1:D002): mode registration -> data blocks;
- LCD2 (0C45:9830): legacy announce -> data blocks (compatibility layer).

Keep-alive: the screen falls back to its built-in animation a few seconds
after the last play command, so a file only stays on screen while the play
command is resent about once per second. :meth:`LcdClient.play_loop` does
that for you.
"""

from __future__ import annotations

import time

from vulcan_lcd import commands
from vulcan_lcd.frames import FrameReader

VULCAN_LCD3 = (0x18D1, 0xD002)     # second-generation firmware (RTX 50-series screens, 2026 batch)
VULCAN_LCD2 = (0x0C45, 0x9830)     # first generation (older batch)

BLOCK_SIZE = 16384       # data block payload
SLICE_SIZE = 4096        # serial writes are sliced to 4KB (the device's receive buffer is small)
SLICE_GAP = 0.002        # 2ms pause between slices
MODE_ACK_WAIT = 1.0      # wait for the acknowledgement after mode registration (official: sleep 1000ms)
FINAL_WAIT = 0.05
SPACE_MARGIN = 1024
REPLY_TIMEOUT = 8.0
PLAY_INTERVAL = 1.0      # resend period that keeps a file on screen
_PLAY_POLL = 0.05        # how often play_loop wakes up (keeps Ctrl-C responsive)


class LcdError(Exception):
    """Something went wrong while talking to the screen."""


class LcdTimeout(LcdError):
    """The screen did not reply in time."""


class UploadError(LcdError):
    """An upload failed."""


def find_port() -> str | None:
    """Find the screen's serial port by USB VID:PID (both generations); None if not found."""
    try:
        from serial.tools import list_ports
    except ImportError:                       # software-only environment (tests): no serial dependency
        return None
    for p in list_ports.comports():
        if p.vid is None:
            continue
        if (p.vid, p.pid) in (VULCAN_LCD3, VULCAN_LCD2):
            return p.device
    return None


class SerialTransport:
    """Real serial transport (pyserial, 115200 8N1)."""

    def __init__(self, port: str, baudrate: int = 115200) -> None:
        import serial
        self.port = port
        self._ser = serial.Serial(port=port, baudrate=baudrate, bytesize=8,
                                  parity=serial.PARITY_NONE, stopbits=1,
                                  timeout=0.05, write_timeout=5.0)
        self.is_lcd3 = self._detect(port)

    @staticmethod
    def _detect(port: str) -> bool:
        from serial.tools import list_ports
        for p in list_ports.comports():
            if p.device == port and p.vid is not None:
                return (p.vid, p.pid) == VULCAN_LCD3
        return False

    def write(self, data: bytes) -> None:
        self._ser.write(data)
        self._ser.flush()

    def read(self, size: int = 4096, timeout: float | None = None) -> bytes:
        if timeout is not None:
            self._ser.timeout = timeout
        return self._ser.read(size)

    def close(self) -> None:
        self._ser.close()


class LcdClient:
    """Client for the screen. ``transport`` is swappable: real serial port or a test double."""

    def __init__(self, transport, *, sleep=time.sleep, clock=time.monotonic,
                 reply_timeout: float = REPLY_TIMEOUT) -> None:
        self._t = transport
        self._sleep = sleep
        self._clock = clock
        self._reply_timeout = reply_timeout
        self._reader = FrameReader()
        self.is_lcd3 = getattr(transport, "is_lcd3", False)

    # ---- connecting ----

    @classmethod
    def find(cls, port: str | None = None, **kwargs) -> "LcdClient":
        """Connect to the real screen. Without ``port`` it is found by USB identity.

        Raises :class:`LcdError` when no screen is found.
        """
        if port is None:
            port = find_port()
            if port is None:
                raise LcdError("no LCD screen found on a serial port "
                               "(USB VID:PID 18D1:D002 or 0C45:9830)")
        return cls(SerialTransport(port), **kwargs)

    def close(self) -> None:
        self._t.close()

    def __enter__(self) -> "LcdClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # ---- single commands ----

    def query_space(self) -> tuple[int, int]:
        """Free and total space in bytes. Reply: free(4B big-endian) + total(4B big-endian)."""
        data = self._request(commands.query_space(), commands.CMD_QUERY_SPACE)
        return commands.parse_space_reply(data)

    def list_files(self) -> list[tuple[str, int]]:
        """Files registered on the screen as ``[(name, size)]``."""
        data = self._request(commands.list_files_query(), commands.CMD_LIST)
        return commands.parse_list_reply(data)

    def play(self, filename: str) -> None:
        """Play a file. Resend about once per second to keep it on screen (see play_loop)."""
        self._t.write(commands.play(filename))

    def play_loop(self, filename: str, *, interval: float = PLAY_INTERVAL,
                  stop_event=None) -> None:
        """Play a file and keep it on screen until interrupted.

        The screen returns to its built-in animation a few seconds after the
        last play command, so this resends the command every ``interval``
        seconds. It blocks until Ctrl-C is pressed or ``stop_event`` (any
        object with an ``is_set()`` method, e.g. ``threading.Event``) is set.
        On exit the screen is left alone and reverts to its default animation
        by itself.
        """
        next_beat = self._clock()
        while stop_event is None or not stop_event.is_set():
            now = self._clock()
            if now >= next_beat:
                self.play(filename)
                next_beat = now + interval
            self._sleep(min(_PLAY_POLL, max(0.0, next_beat - self._clock())))

    def delete(self, filename: str) -> None:
        """Delete a file. No reply; check with list_files afterwards."""
        self._t.write(commands.delete_file(filename))

    def query_state(self) -> dict:
        """E01F state / settings query (brightness, firmware version, current file, ...)."""
        data = self._request(commands.state_query(), commands.CMD_STATE)
        return commands.parse_state_reply(data)

    def set_brightness(self, value: int) -> None:
        """E11E write the brightness (the vendor's SetSetting writes the Bri field). No reply."""
        self._t.write(commands.set_setting(value))

    def set_start_image(self, filename: str) -> None:
        """E916 set the power-on picture (and switch to it immediately). No reply."""
        self._t.write(commands.set_start_image(filename))

    def play_op(self, op: int) -> None:
        """E21D play an official mode. The opcode semantics are not mapped yet. No reply."""
        self._t.write(commands.play_op(op))

    def set_op(self, value: int) -> None:
        """EB14 write OPType. No reply."""
        self._t.write(commands.set_op(value))

    def set_id(self, value: int) -> None:
        """EC13 write the device ID. **Changes device state**; leave it alone unless you need it."""
        self._t.write(commands.set_id(value))

    # ---- uploading ----

    def upload(self, content: bytes, filename: str, *,
               play_after: bool = False, progress=None,
               lang: int = 0) -> str:
        """Upload one file in full (the registration step is chosen per generation).

        LCD3: mode registration (E31C metadata) -> data blocks;
        LCD2: legacy announce (E31C ``00 00 | size 3B | sum | 01 | name``) -> data blocks.
        ``progress(sent, total)`` is called after each acknowledged block.
        Returns the file name.
        """
        entries = self.list_files()
        remaining, _ = self.query_space()
        if len(content) > remaining - SPACE_MARGIN:
            raise UploadError(f"not enough space: need {len(content)} bytes, {remaining} left")
        if self.is_lcd3:
            if not self._mode_upload(content, filename, lang=lang):
                raise UploadError(f"the screen rejected the mode registration: {filename}")
        else:
            self._write_sliced(commands.announce_legacy(
                filename, len(content), _sum16(content)))
            self._sleep(1.0)
            ack = self._read_ack()
            if len(ack) < 3 or ack[2] != commands.ACK_ACCEPT:
                raise UploadError(f"the screen rejected the upload announcement: {filename}")
        self._send_blocks(content, progress)
        self._sleep(FINAL_WAIT)
        self._t.write(commands.build_file_list(
            [(n, s) for (n, s) in entries if n != filename]
            + [(filename, len(content))]))
        self._sleep(FINAL_WAIT)
        self._await_registered(filename, len(content))
        if play_after:
            self.play(filename)
        return filename

    # ---- internals ----

    def _mode_upload(self, content: bytes, filename: str, *,
                     lang: int = 0) -> bool:
        pkt = commands.mode_upload_announce(filename, len(content),
                                            _sum16(content), lang=lang)
        self._write_sliced(pkt)
        self._sleep(MODE_ACK_WAIT)
        ack = self._read_ack()
        return len(ack) >= 3 and ack[2] == commands.ACK_ACCEPT

    def _send_blocks(self, content: bytes, progress=None) -> None:
        for no, pos in enumerate(range(0, len(content), BLOCK_SIZE)):
            self._send_block(no, content[pos:pos + BLOCK_SIZE])
            if progress is not None:
                progress(min(pos + BLOCK_SIZE, len(content)), len(content))

    def _send_block(self, block_no: int, chunk: bytes) -> None:
        pkt = commands.data_block(block_no, chunk)
        for attempt in range(4):
            self._write_sliced(pkt)
            try:
                no, status = commands.parse_ack(self._read_ack())
            except LcdTimeout:
                if attempt == 3:
                    raise
                continue
            if status == commands.ACK_ACCEPT:
                return
            if status == commands.ACK_RESEND:
                continue
            raise UploadError(f"the screen rejected block {block_no}, status {status:#04x}")
        raise UploadError(f"block {block_no} was still not accepted after 4 attempts")

    def _await_registered(self, filename: str, size: int) -> None:
        """Wait until the file shows up in the list (registration is asynchronous on this screen)."""
        deadline = self._clock() + 10.0
        while True:
            for name, sz in self.list_files():
                if name == filename and sz == size:
                    return
            if self._clock() >= deadline:
                raise UploadError(f"upload finished but {filename} is not in the list after 10s")
            self._sleep(0.5)

    def _write_sliced(self, pkt: bytes) -> None:
        """Write in 4KB slices with a 2ms gap (the device's receive buffer is small)."""
        for i in range(0, len(pkt), SLICE_SIZE):
            if i:
                self._sleep(SLICE_GAP)
            self._t.write(pkt[i:i + SLICE_SIZE])

    def _read_ack(self) -> bytes:
        return self._expect(commands.CMD_ANNOUNCE)

    def _request(self, pkt: bytes, expect_cmd: int) -> bytes:
        self._t.write(pkt)
        return self._expect(expect_cmd)

    def _expect(self, expect_cmd: int) -> bytes:
        deadline = self._clock() + self._reply_timeout
        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise LcdTimeout(f"timed out waiting for a {expect_cmd:#06x} reply")
            chunk = self._t.read(4096, timeout=min(0.1, remaining))
            if chunk:
                for cmd, data in self._reader.feed(chunk):
                    if cmd == expect_cmd:
                        return data
                continue
            time.sleep(0.001)


def _sum16(data: bytes) -> int:
    return sum(data) & 0xFFFF
