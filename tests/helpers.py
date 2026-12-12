"""Shared test helpers: a scripted transport, a fake clock, and tools for
talking to the fake screen directly."""

from vulcan_lcd import commands, frames


class FakeClock:
    """Time that only moves when ``sleep`` is called."""

    def __init__(self, now: float = 1000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class ScriptTransport:
    """Minimal transport that records writes and replays scripted replies."""

    def __init__(self, replies=(), is_lcd3=True):
        self.written = []
        self._replies = list(replies)
        self.is_lcd3 = is_lcd3

    def write(self, data):
        self.written.append(bytes(data))

    def read(self, size=4096, timeout=None):
        return self._replies.pop(0) if self._replies else b""

    def close(self):
        pass


def talk(screen, cmd: int, data: bytes = b"") -> list[tuple[int, bytes]]:
    """Send one command straight to the fake screen; return its replies as [(command, data), ...]."""
    inbox = bytearray()
    screen.process(frames.build(cmd, data), inbox.extend)
    return list(frames.FrameReader().feed(bytes(inbox)))


def mode_upload_payload(name: str, size: int, file_sum: int = 0, lang: int = 0) -> bytes:
    """Hand-build the data part of a second-generation registration frame (bypasses LcdClient)."""
    return (b"\x00" + size.to_bytes(4, "big") + file_sum.to_bytes(2, "big")
            + bytes([lang]) + name.encode("ascii") + b"\x00")


def announce_payload(name: str, size: int, pak_sum: int = 0) -> bytes:
    """Hand-build the data part of a first-generation announce frame (bypasses LcdClient)."""
    return (b"\x00\x00" + size.to_bytes(3, "big") + pak_sum.to_bytes(2, "big")
            + b"\x01" + name.encode("ascii") + b"\x00")


def upload_raw(screen, name: str, content: bytes, block_size: int = 16384,
               *, mode: bool = False):
    """Push a file into the fake screen by hand, bypassing LcdClient.

    Returns every acknowledgement as [(command, data), ...]. ``mode=True``
    uses the second-generation registration frame instead of the legacy announce.
    """
    payload = (mode_upload_payload(name, len(content)) if mode
               else announce_payload(name, len(content)))
    acks = talk(screen, commands.CMD_ANNOUNCE, payload)
    for no, pos in enumerate(range(0, len(content), block_size)):
        acks += talk(screen, commands.CMD_DATA,
                     no.to_bytes(2, "big") + content[pos:pos + block_size])
    return acks
