"""Byte layouts of the commands.

The expected values come from upstream capture samples, expanded by hand into
hexadecimal (the "PROTOCOL.md" sections quoted below refer to
ChangLe2002/vulcan-lcd-uploader, see the acknowledgements in the README).
"""

import pytest

from vulcan_lcd import commands, frames


def test_query_space_matches_capture():
    """PROTOCOL.md section 2.2: the handshake frame sent by the host."""
    assert commands.query_space() == bytes.fromhex("5A9FA90004EA1502A5")


def test_list_query_matches_capture():
    """PROTOCOL.md section 7.3: a list query is a 9-byte frame with an empty payload."""
    assert commands.list_files_query() == bytes.fromhex("5A9FA90004E61902A5")


def test_announce_legacy_matches_capture():
    """PROTOCOL.md section 2.3: img2.pak / 2397564 bytes / checksum 0x7F76 (first generation)."""
    pkt = commands.announce_legacy("img2.pak", 2397564, 0x7F76)
    assert pkt == bytes.fromhex(
        "5A9FA90015E31C"        # magic + LEN(0x15=21) + command
        "0000"                  # flags
        "24957C"                # size, 3 bytes big-endian = 2397564
        "7F76"                  # pak checksum
        "01"                    # version
        "696D67322E70616B00"    # "img2.pak" + 00
        "07BA"                  # frame checksum
    )


def test_mode_upload_announce_layout():
    """Second-generation registration: 00 | size 4B | sum16 | language | name + 00."""
    f = commands.mode_upload_announce("img2.h264", 4112, 0x6B91, lang=0)
    cmd, data = frames.parse(f)
    assert cmd == commands.CMD_ANNOUNCE
    assert data[0] == 0x00                                   # flags
    assert data[1:5] == (4112).to_bytes(4, "big")            # size, 4B big-endian
    assert data[5:7] == (0x6B91).to_bytes(2, "big")          # sum16
    assert data[7] == 0                                      # language
    assert data[8:-1] == b"img2.h264" and data[-1] == 0


def test_delete_matches_capture():
    """Deleting img3.pak = 00 + file name + 00."""
    assert commands.delete_file("img3.pak") == bytes.fromhex(
        "5A9FA9000EE71800696D67332E70616B000589")


def test_play_matches_capture():
    """PROTOCOL.md section 7.2: show img1.pak."""
    assert commands.play("img1.pak") == bytes.fromhex(
        "5A9FA9000DE51A696D67312E70616B000586")


def test_file_list_push_matches_capture():
    """PROTOCOL.md section 6: the full list pushed after an upload (two files)."""
    entries = [("img1.pak", 0x249BEC), ("img2.pak", 0x2C0690)]
    assert commands.build_file_list(entries) == bytes.fromhex(
        "5A9FA90020E619"
        "0000249BEC696D67312E70616B00"
        "00002C0690696D67322E70616B00"
        "0ADF")


def test_data_block_layout():
    pkt = commands.data_block(0, b"AB")
    assert pkt[7:-2] == bytes.fromhex("00004142")            # block 0 + data
    assert int.from_bytes(pkt[3:5], "big") == len(pkt) - 5   # LEN covers the whole frame
    assert int.from_bytes(pkt[-2:], "big") == sum(pkt[:-2]) & 0xFFFF


def test_data_block_len_covers_whole_block():
    """A full block is 16395 bytes long with LEN=16390=0x4006 (PROTOCOL.md section 7.1)."""
    pkt = commands.data_block(0, b"x" * 16384)
    assert len(pkt) == 16395
    assert int.from_bytes(pkt[3:5], "big") == 16390


def test_all_twelve_commands_build_and_parse():
    built = [
        commands.query_space(),
        commands.mode_upload_announce("img1.h264", 1, 2),
        commands.data_block(3, b"xy"),
        commands.play("img1.h264"),
        commands.list_files_query(),
        commands.delete_file("img1.h264"),
        commands.state_query(),
        commands.set_setting(10),
        commands.set_op(255),
        commands.set_id(1),
        commands.set_start_image("img1.h264"),
        commands.play_op(0),
    ]
    assert len(built) == 12
    for f in built:
        cmd, data = frames.parse(f)                 # each one parses back
        assert 0xE000 <= cmd <= 0xEFFF
        assert frames.checksum(f[:-2]) == int.from_bytes(f[-2:], "big")


def test_announce_size_must_fit_24_bit():
    with pytest.raises(ValueError):
        commands.announce_legacy("img1.pak", 1 << 24, 0)


def test_data_block_number_must_fit_16_bit():
    with pytest.raises(ValueError):
        commands.data_block(0x10000, b"x")


def test_parse_space_reply():
    """EA15 reply: free(4B) + total(4B)."""
    assert commands.parse_space_reply(bytes.fromhex("03D9C0001E3DC000")) \
        == (0x03D9C000, 0x1E3DC000)


def test_parse_space_reply_too_short():
    with pytest.raises(ValueError):
        commands.parse_space_reply(b"\x01\x02")


def test_parse_ack():
    assert commands.parse_ack(b"\x00\x00\x01") == (0, 1)             # announce accepted
    assert commands.parse_ack(bytes.fromhex("004504")) == (0x45, 4)  # block 69: resend


def test_parse_ack_too_short():
    with pytest.raises(ValueError):
        commands.parse_ack(b"\x00\x01")


def test_parse_state_reply_fields():
    payload = bytes.fromhex("0a000110" + "00ff" + "01")
    payload += b"default.h264\x00"
    st = commands.parse_state_reply(payload)
    assert st["bri"] == 10 and st["major"] == 1 and st["minor"] == 16
    assert st["op_type"] == 255 and st["id"] == 1
    assert st["current_file"] == "default.h264"


def test_list_roundtrip():
    entries = [("img1.pak", 12345), ("img12.pak", 99)]
    data = b"".join(commands.encode_list_entry(n, s) for n, s in entries)
    assert commands.parse_list_reply(data) == entries


def test_parse_list_rejects_truncated():
    with pytest.raises(ValueError):
        commands.parse_list_reply(b"\x00\x00\x01\x02")


def test_build_file_list_rejects_empty():
    """An empty list must never be pushed: it may wipe the device's file table."""
    with pytest.raises(ValueError):
        commands.build_file_list([])


def test_slot_number():
    # Slots accept imgN with any extension: this screen ships with img1.h264.
    assert commands.slot_number("img1.pak") == 1
    assert commands.slot_number("img12.pak") == 12
    assert commands.slot_number("img1.h264") == 1
    assert commands.slot_number("img1.jpg") == 1
    assert commands.slot_number("picture.pak") is None
    assert commands.slot_number("img1.pak.bak") is None
    assert commands.slot_number("official.pak") is None
