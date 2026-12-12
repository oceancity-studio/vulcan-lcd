"""LCD5A (second-generation firmware) instruction set: build and parse its 12 commands.

The byte layouts were recovered by reverse engineering the vendor software for
interoperability and verified command by command on real hardware (see
``docs/PROTOCOL_LCD5A.md`` for the verification notes).

Command table::

  EA15  GetSDSize     remaining / total space       reply: free(4B) + total(4B)
  E31C  ModeUpload    mode register / upload start  reply: block no.(2B) + status(1B)
  E41B  UploadFile    send a data block             reply: same (E31C frame)
  E51A  SetImg/PlayMov play a file                  no reply
  E619  GetImages     query / push the file list    query reply: entry sequence
  E718  DeleteMov     delete a file                 no reply
  E01F  GetID/GetSetting/GetCOMCheckID             reply: settings frame
  E11E  SetSetting    write a setting (brightness)  no reply
  EB14  SetOP         write OPType                  no reply
  EC13  SetID         write the device ID           no reply
  E916  SetStartIMG   set the power-on picture      no reply
  E21D  PlayOp        play an official mode         no reply
"""

from __future__ import annotations

import re

from vulcan_lcd import frames

CMD_QUERY_SPACE = 0xEA15
CMD_ANNOUNCE = 0xE31C
CMD_DATA = 0xE41B
CMD_PLAY = 0xE51A
CMD_LIST = 0xE619
CMD_DELETE = 0xE718
CMD_STATE = 0xE01F          # state / settings query (GetID, GetSetting, GetCOMCheckID)
CMD_SET_SETTING = 0xE11E    # write a setting: brightness (LCD5ASetting.Bri)
CMD_SET_OP = 0xEB14         # write OPType
CMD_SET_ID = 0xEC13         # write the device ID
CMD_SET_START_IMG = 0xE916  # set the power-on picture
CMD_PLAY_OP = 0xE21D        # play an official mode

ACK_ACCEPT = 0x01
ACK_RESEND = 0x04
# 02 / 03 / 05 = device fatal error (upstream capture notes)

_SLOT_RE = re.compile(r"img(\d+)\.[A-Za-z0-9]+")


def slot_number(filename: str) -> int | None:
    """``img7.pak`` / ``img1.h264`` -> 7; anything else -> None."""
    m = _SLOT_RE.fullmatch(filename)
    return int(m.group(1)) if m else None


# ---- write commands ----

def query_space() -> bytes:
    """EA15: query space, empty payload."""
    return frames.build(CMD_QUERY_SPACE)


def mode_upload_announce(filename: str, size: int, file_sum: int,
                         lang: int = 0) -> bytes:
    """E31C mode registration: 00 | size(4B) | sum16 | language | file name + 00.

    Every upload must start with this; the screen only honours a later play
    command for files that are registered in its mode table.
    """
    data = (b"\x00"
            + size.to_bytes(4, "big")
            + file_sum.to_bytes(2, "big")
            + bytes([lang & 0xFF])
            + filename.encode("ascii") + b"\x00")
    return frames.build(CMD_ANNOUNCE, data)


def announce_legacy(filename: str, size: int, file_sum: int) -> bytes:
    """First-generation (LCD2 / 0C45:9830) announce: 00 00 | size(3B) | sum(2B) | 01 | name.

    Kept for older batches of the screen; do not use it on LCD3.
    """
    if not 0 <= size <= 0xFFFFFF:
        raise ValueError(f"file size must fit in 24 bits: {size}")
    data = (b"\x00\x00"
            + size.to_bytes(3, "big")
            + file_sum.to_bytes(2, "big")
            + b"\x01"
            + filename.encode("ascii") + b"\x00")
    return frames.build(CMD_ANNOUNCE, data)


def data_block(block_no: int, payload: bytes) -> bytes:
    """E41B data block: block number (2B big-endian, starting at 0) + data."""
    if not 0 <= block_no <= 0xFFFF:
        raise ValueError(f"block number must fit in 16 bits: {block_no}")
    return frames.build(CMD_DATA, block_no.to_bytes(2, "big") + payload)


def play(filename: str) -> bytes:
    """E51A play: file name + 00. Resend once per second to keep it on screen."""
    return frames.build(CMD_PLAY, filename.encode("ascii") + b"\x00")


def delete_file(filename: str) -> bytes:
    """E718 delete: 00 + file name + 00. No reply; verify with a list query."""
    return frames.build(CMD_DELETE, b"\x00" + filename.encode("ascii") + b"\x00")


def list_files_query() -> bytes:
    """E619 list query, empty payload."""
    return frames.build(CMD_LIST)


def encode_list_entry(name: str, size: int, flags: int = 0) -> bytes:
    """List entry: flags(2B) + size(3B) + file name + 00 (same shape for queries and pushes)."""
    return (flags.to_bytes(2, "big")
            + size.to_bytes(3, "big")
            + name.encode("ascii") + b"\x00")


def build_file_list(entries: list[tuple[str, int]]) -> bytes:
    """E619 pushing the full list (the "commit" step after an upload).

    An empty list is rejected on purpose: E619 with entries is a commit, and a
    stray empty push is suspected of wiping the device's file table. To query
    the list use the empty-payload :func:`list_files_query`.
    """
    if not entries:
        raise ValueError("refusing to push an empty file list (it may wipe the device's table)")
    return frames.build(CMD_LIST,
                        b"".join(encode_list_entry(n, s) for n, s in entries))


def state_query() -> bytes:
    """E01F state / settings query, empty payload."""
    return frames.build(CMD_STATE)


def set_setting(value: int) -> bytes:
    """E11E write a setting: 1 byte (the vendor's SetSetting writes LCD5ASetting.Bri = brightness)."""
    return frames.build(CMD_SET_SETTING, bytes([value & 0xFF]))


def set_op(value: int) -> bytes:
    """EB14 write OPType: 1 byte."""
    return frames.build(CMD_SET_OP, bytes([value & 0xFF]))


def set_id(value: int) -> bytes:
    """EC13 write the device ID: 1 byte. Changes device state; use with care."""
    return frames.build(CMD_SET_ID, bytes([value & 0xFF]))


def set_start_image(filename: str) -> bytes:
    """E916 set the power-on picture: file name + 00."""
    return frames.build(CMD_SET_START_IMG, filename.encode("ascii") + b"\x00")


def play_op(op: int) -> bytes:
    """E21D play an official mode: 1-byte opcode."""
    return frames.build(CMD_PLAY_OP, bytes([op & 0xFF]))


# ---- reply parsing ----

def parse_space_reply(data: bytes) -> tuple[int, int]:
    """EA15 reply: free(4B big-endian) + total(4B big-endian). Returns (free, total)."""
    if len(data) < 8:
        raise ValueError(f"EA15 reply too short: {data.hex()}")
    free = int.from_bytes(data[0:4], "big")
    total = int.from_bytes(data[4:8], "big")
    return free, total


def parse_ack(data: bytes) -> tuple[int, int]:
    """E31C/E41B acknowledgement: block number(2B) + status(1B). Returns (block no., status)."""
    if len(data) < 3:
        raise ValueError(f"incomplete acknowledgement frame: {data.hex()}")
    return int.from_bytes(data[0:2], "big"), data[2]


def parse_list_reply(data: bytes) -> list[tuple[str, int]]:
    """E619 query reply: entries of flags(2B) + size(3B) + file name + 00, back to back.

    A trailing fragment that does not add up to a whole entry means the
    transfer was corrupted, so it raises instead of silently dropping it.
    """
    entries: list[tuple[str, int]] = []
    pos = 0
    while pos + 5 <= len(data):
        size = int.from_bytes(data[pos + 2:pos + 5], "big")
        end = data.find(b"\x00", pos + 5)
        if end < 0:
            raise ValueError(f"list entry is missing its 00 terminator: {data.hex()}")
        name = data[pos + 5:end].decode("ascii")
        entries.append((name, size))
        pos = end + 1
    if pos != len(data):
        raise ValueError(f"list reply is truncated at the end: {data[pos:].hex()} left over")
    return entries


def parse_state_reply(data: bytes) -> dict:
    """E01F reply (the LCD5A state / settings frame, layout recovered from the vendor software
    and confirmed on hardware).

    The 20 bytes seen on hardware: ``0a 00 | 01 10 | 00 xx | 01 | current file name + 00``.
    The vendor's GetSetting reads the payload as a list: item 0 = brightness,
    items 2/3 = firmware major/minor version, item 5 = OPType, item 6 = device
    ID; the ASCII tail is the file currently playing.
    """
    out: dict = {"raw": data.hex()}
    if len(data) >= 7:
        out["bri"] = data[0]
        out["major"] = data[2]
        out["minor"] = data[3]
        if len(data) > 5:
            out["op_type"] = data[5]
        if len(data) > 6:
            out["id"] = data[6]
    runs: list[bytes] = []
    cur = b""
    for b in data:
        if 32 <= b < 127:
            cur += bytes([b])
        elif len(cur) >= 4:
            runs.append(cur)
            cur = b""
        else:
            cur = b""
    if len(cur) >= 4:
        runs.append(cur)
    if runs:
        out["current_file"] = runs[-1].decode("ascii")
    return out
