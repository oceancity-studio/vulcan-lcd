"""Frame building, checksums and the streaming reader.

The golden frame comes from an upstream capture and was checked by hand.
"""

import pytest

from vulcan_lcd import frames

# Golden frame: the "query space" command, whole.
GOLDEN_QUERY_SPACE = bytes.fromhex("5A9FA90004EA1502A5")


def test_golden_query_space_byte_for_byte():
    assert frames.build(0xEA15) == GOLDEN_QUERY_SPACE
    assert frames.parse(GOLDEN_QUERY_SPACE) == (0xEA15, b"")


def test_checksum_matches_hand_computation():
    # 90+159+169+0+4+234+21 = 677 = 0x02A5
    assert frames.checksum(bytes.fromhex("5A9FA90004EA15")) == 0x02A5


def test_len_field_is_total_minus_5():
    f = frames.build(0xE51A, b"img1.pak\x00")
    assert int.from_bytes(f[3:5], "big") == len(f) - 5


@pytest.mark.parametrize("cmd,data", [
    (0xEA15, b""),
    (0xE41B, b"x" * 100),
    (0xE51A, b"img9.pak\x00"),
    (0xE619, bytes(range(256))),
])
def test_build_then_parse_roundtrip(cmd, data):
    assert frames.parse(frames.build(cmd, data)) == (cmd, data)


def test_parse_rejects_wrong_magic():
    with pytest.raises(frames.FrameError):
        frames.parse(b"\x5b\x9f\xa9\x00\x04\xea\x15\x02\xa5")


def test_parse_rejects_bad_checksum():
    with pytest.raises(frames.FrameError):
        frames.parse(GOLDEN_QUERY_SPACE[:-1] + b"\x02")


def test_parse_rejects_short_buffer():
    with pytest.raises(frames.FrameError):
        frames.parse(b"\x5a\x9f\xa9")


def test_parse_rejects_wrong_length():
    """LEN must match the real length, one byte more or less is an error."""
    bad = GOLDEN_QUERY_SPACE[:3] + b"\x00\x05" + GOLDEN_QUERY_SPACE[5:]
    with pytest.raises(frames.FrameError):
        frames.parse(bad)


def test_reader_assembles_frame_from_byte_drips():
    r = frames.FrameReader()
    got = []
    for b in GOLDEN_QUERY_SPACE:
        got += list(r.feed(bytes([b])))
    assert got == [(0xEA15, b"")]


def test_reader_resyncs_after_garbage():
    r = frames.FrameReader()
    out = list(r.feed(b"\x00\x01\x02" + GOLDEN_QUERY_SPACE + b"\xff"))
    assert out == [(0xEA15, b"")]


def test_reader_waits_for_the_second_half_of_a_frame():
    """A reply arriving in two pieces must be kept, not eaten as garbage.

    Regression test from real hardware: an earlier implementation chewed
    through half frames byte by byte and then spun on an empty buffer.
    """
    full = frames.build(0xEA15, (0x05640000).to_bytes(4, "big")
                        + (0x056F0000).to_bytes(4, "big"))
    reader = frames.FrameReader()
    assert reader.feed(full[:8]) == []              # half a frame: wait
    got = reader.feed(full[8:])                     # the rest: complete and emit
    assert got == [(0xEA15, full[7:-2])]


def test_reader_keeps_partial_magic_tail():
    """A trailing half magic (e.g. ...5A) is kept until the next piece arrives."""
    r = frames.FrameReader()
    assert list(r.feed(b"\x00\x5a")) == []
    out = list(r.feed(b"\x9f\xa9\x00\x04\xea\x15\x02\xa5"))
    assert out == [(0xEA15, b"")]


def test_reader_drops_corrupt_frame_and_finds_next():
    """A frame with a bad checksum is dropped without affecting the next good frame."""
    bad = bytes.fromhex("5A9FA90004EA150000")   # the golden frame with a broken checksum
    r = frames.FrameReader()
    out = list(r.feed(bad + GOLDEN_QUERY_SPACE))
    assert out == [(0xEA15, b"")]


def test_reader_drops_impossible_len():
    """LEN below 4 cannot be a real frame: skip the fake magic and keep looking."""
    r = frames.FrameReader()
    out = list(r.feed(bytes.fromhex("5A9FA90003") + GOLDEN_QUERY_SPACE))
    assert out == [(0xEA15, b"")]
