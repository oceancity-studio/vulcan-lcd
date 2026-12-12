"""Frame layer: ``5A 9F A9 | LEN(2B) | CMD(2B) | data | SUM16(2B)``.

- ``LEN`` = total frame length - 5 (the number of bytes in CMD + data + SUM16).
- ``SUM16`` = byte-wise sum of everything from the magic up to the end of the
  data (the 2 checksum bytes themselves are not included), stored big-endian.
- Multi-byte numbers are always big-endian; file names are always ASCII
  terminated by ``00``.
"""

from __future__ import annotations

MAGIC = b"\x5a\x9f\xa9"
HEADER_LEN = 5         # 3 magic bytes + 2 LEN bytes
TAIL_LEN = 2           # SUM16
MIN_BODY = 4           # smallest body: CMD(2) + SUM16(2)
MIN_FRAME = HEADER_LEN + MIN_BODY   # 9 bytes
MAX_BODY = 64 * 1024   # the largest frame carries a 16KB block; anything bigger is garbage


class FrameError(ValueError):
    """A frame is malformed."""


def checksum(head_with_data: bytes) -> int:
    """SUM16: sum every frame byte except the trailing checksum, keep the low 16 bits."""
    return sum(head_with_data) & 0xFFFF


def build(cmd: int, data: bytes = b"") -> bytes:
    """Assemble one complete frame for a command and its data."""
    body = cmd.to_bytes(2, "big") + data
    head = MAGIC + (len(body) + 2).to_bytes(2, "big") + body
    return head + checksum(head).to_bytes(2, "big")


def parse(buf: bytes) -> tuple[int, bytes]:
    """Parse exactly one complete frame and return ``(command, data)``.

    Raises :class:`FrameError` if the frame is malformed.
    """
    if len(buf) < MIN_FRAME:
        raise FrameError(f"frame too short: only {len(buf)} bytes")
    if buf[:3] != MAGIC:
        raise FrameError("frame does not start with the magic bytes 5A 9F A9")
    declared = int.from_bytes(buf[3:5], "big")
    if declared + HEADER_LEN != len(buf):
        raise FrameError(f"LEN says {declared}, but the frame is {len(buf)} bytes long")
    total = declared + HEADER_LEN
    cmd = int.from_bytes(buf[5:7], "big")
    data = buf[7:total - 2]
    want = int.from_bytes(buf[total - 2:total], "big")
    if checksum(buf[:total - 2]) != want:
        raise FrameError(f"checksum mismatch: computed {checksum(buf[:total - 2]):#06x}, "
                         f"frame carries {want:#06x}")
    return cmd, data


class FrameReader:
    """Streaming re-assembler: feed in serial fragments, get whole frames out.

    Rules: a frame with an incomplete header or body is kept until more bytes
    arrive; only bytes that cannot start a frame are discarded to resynchronise.
    A fake header whose LEN is out of range is skipped, and half a magic at the
    very end of a fragment is kept for the next feed (so a frame is not lost
    when the serial port splits it in the middle of the magic).
    """

    def __init__(self) -> None:
        self._buf = b""

    def feed(self, chunk: bytes) -> list[tuple[int, bytes]]:
        """Add received bytes and return every complete frame found so far."""
        self._buf += chunk
        out: list[tuple[int, bytes]] = []
        while self._buf:
            if self._buf[:3] != MAGIC:
                idx = self._buf.find(MAGIC, 1)   # skip the garbage, look for the next frame
                if idx < 0:
                    self._buf = _partial_magic(self._buf)  # keep half a magic if there is one
                    break
                self._buf = self._buf[idx:]
                continue
            if len(self._buf) < MIN_FRAME:
                break                            # magic seen, LEN not complete yet: wait
            declared = int.from_bytes(self._buf[3:5], "big")
            if not MIN_BODY <= declared <= MAX_BODY:
                self._buf = self._buf[3:]        # LEN out of range: skip the fake magic
                continue
            total = declared + HEADER_LEN
            if len(self._buf) < total:
                break                            # body not complete yet: wait
            body = self._buf[:total]
            try:
                cmd, data = parse(body)
            except FrameError:
                self._buf = self._buf[1:]        # bad checksum: drop one byte and resync
                continue
            self._buf = self._buf[total:]
            out.append((cmd, data))
        if len(self._buf) > 65536:               # safety valve: flush piled-up garbage
            self._buf = b""
        return out


def _partial_magic(buf: bytes) -> bytes:
    """Keep a trailing half magic (e.g. ``...5A``) so the next fragment can complete it."""
    for n in (2, 1):
        if buf[-n:] == MAGIC[:n]:
            return buf[-n:]
    return b""
