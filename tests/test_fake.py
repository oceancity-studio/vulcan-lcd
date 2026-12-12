"""Device-side behaviour of the fake screen: acknowledgements, slot rule, space,
heartbeat fallback, deletion; plus the fake screen behind a real client."""

from vulcan_lcd import LcdClient, commands
from vulcan_lcd.fake import DEFAULT_ANIMATION, FakeLink, FakeScreen
from helpers import FakeClock, announce_payload, talk, upload_raw

TOTAL = 61 * 1024 * 1024


def make_screen(**kwargs):
    clock = FakeClock()
    return FakeScreen(clock=clock, **kwargs), clock


def listed_names(screen) -> list[str]:
    [(cmd, data)] = talk(screen, commands.CMD_LIST)
    assert cmd == commands.CMD_LIST
    return [name for name, _ in commands.parse_list_reply(data)]


def test_space_reply_mirrors_capture_shape():
    """EA15 reply is 8 bytes: free space in the first 4, the tail copied from a capture."""
    screen, _ = make_screen()
    [(cmd, data)] = talk(screen, commands.CMD_QUERY_SPACE)
    assert cmd == commands.CMD_QUERY_SPACE
    assert data[:4] == TOTAL.to_bytes(4, "big")
    assert data[4:] == bytes.fromhex("1E3DC000")


def test_announce_ack_is_flag_plus_status():
    screen, _ = make_screen()
    [(cmd, data)] = talk(screen, commands.CMD_ANNOUNCE,
                         announce_payload("img1.pak", 100))
    assert (cmd, data) == (commands.CMD_ANNOUNCE, b"\x00\x00\x01")


def test_upload_registers_file_and_deducts_space():
    screen, _ = make_screen()
    content = b"A" * 20000
    acks = upload_raw(screen, "img1.pak", content)
    assert all(commands.parse_ack(d)[1] == commands.ACK_ACCEPT for _, d in acks)
    assert listed_names(screen) == ["img1.pak"]
    assert screen.remaining_space() == TOTAL - 20000


def test_second_generation_registration_also_registers():
    """The second-generation registration frame lines up with the same offsets."""
    screen, _ = make_screen()
    acks = upload_raw(screen, "img1.h264", b"A" * 20000, mode=True)
    assert all(commands.parse_ack(d)[1] == commands.ACK_ACCEPT for _, d in acks)
    assert listed_names(screen) == ["img1.h264"]


def test_block_numbers_start_from_zero():
    screen, _ = make_screen()
    acks = upload_raw(screen, "img1.pak", b"B" * 20000)   # 2 blocks
    block_acks = [commands.parse_ack(d) for _, d in acks[1:]]  # the first reply is the announce ack
    assert [no for no, _ in block_acks] == [0, 1]


def test_slot_skip_is_silently_dropped():
    """Uploading into a skipped slot: every acknowledgement looks normal, but the file never appears."""
    screen, _ = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    acks = upload_raw(screen, "img3.pak", b"B" * 100)     # img2 was skipped
    assert all(commands.parse_ack(d)[1] == commands.ACK_ACCEPT for _, d in acks)
    assert listed_names(screen) == ["img1.pak"]
    assert screen.remaining_space() == TOTAL - 100        # img3 takes no space


def test_overwrite_same_name_allowed():
    screen, _ = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    upload_raw(screen, "img1.pak", b"B" * 200)
    [(_, data)] = talk(screen, commands.CMD_LIST)
    [entry] = commands.parse_list_reply(data)
    assert entry == ("img1.pak", 200)


def test_non_img_name_dropped():
    screen, _ = make_screen()
    upload_raw(screen, "fish.pak", b"A" * 100)
    assert listed_names(screen) == []


def test_delete_restores_space():
    screen, _ = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    talk(screen, commands.CMD_DELETE, b"\x00img1.pak\x00")
    assert listed_names(screen) == []
    assert screen.remaining_space() == TOTAL


def test_play_unknown_file_ignored():
    screen, _ = make_screen()
    talk(screen, commands.CMD_PLAY, b"ghost.pak\x00")
    assert screen.playing_now() == DEFAULT_ANIMATION


def test_heartbeat_expiry_reverts_to_default():
    screen, clock = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    talk(screen, commands.CMD_PLAY, b"img1.pak\x00")
    assert screen.playing_now() == "img1.pak"
    clock.sleep(1.4)
    assert screen.playing_now() == "img1.pak"      # 1.4s is inside the 1.5s threshold
    clock.sleep(0.2)
    assert screen.playing_now() == DEFAULT_ANIMATION


def test_heartbeat_keeps_file_alive():
    screen, clock = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    for _ in range(3):                              # a 1Hz keep-alive
        talk(screen, commands.CMD_PLAY, b"img1.pak\x00")
        clock.sleep(1.2)
    assert screen.playing_now() == "img1.pak"


def test_resend_injection_once():
    """One injected "resend": the screen answers 04 first, then 01 for the same block."""
    screen, _ = make_screen()
    screen.resend_block_once = 0
    acks = talk(screen, commands.CMD_ANNOUNCE, announce_payload("img1.pak", 100))
    block = (0).to_bytes(2, "big") + b"C" * 100
    acks += talk(screen, commands.CMD_DATA, block)        # block 0, first send
    acks += talk(screen, commands.CMD_DATA, block)        # block 0, resent by the host
    statuses = [commands.parse_ack(d)[1] for _, d in acks]
    assert statuses == [commands.ACK_ACCEPT, commands.ACK_RESEND, commands.ACK_ACCEPT]
    assert listed_names(screen) == ["img1.pak"]


def test_notify_push_recorded_not_believed():
    """A list push is only recorded; a file the device never received cannot be talked into existence."""
    screen, _ = make_screen()
    upload_raw(screen, "img1.pak", b"A" * 100)
    entries = [("img1.pak", 100), ("img9.pak", 50)]
    body = b"".join(commands.encode_list_entry(n, s) for n, s in entries)
    replies = talk(screen, commands.CMD_LIST, body)
    assert replies == []                            # a push gets no reply
    assert listed_names(screen) == ["img1.pak"]     # img9 does not appear
    assert len(screen.notified_lists) == 1
    assert [name for name, _ in screen.notified_lists[0]] == ["img1.pak", "img9.pak"]


# ---- the fake screen behind a real client ----

def test_client_uploads_through_fake_link_first_generation():
    screen = FakeScreen()
    lcd = LcdClient(FakeLink(screen), sleep=lambda s: None)   # no is_lcd3: legacy announce
    lcd.upload(b"A" * 100, "img1.pak")
    assert lcd.list_files() == [("img1.pak", 100)]
    lcd.play("img1.pak")
    assert screen.playing_now() == "img1.pak"


def test_client_uploads_through_fake_link_second_generation():
    screen = FakeScreen()
    link = FakeLink(screen)
    link.is_lcd3 = True
    lcd = LcdClient(link, sleep=lambda s: None)
    lcd.upload(b"z" * 50, "img1.h264")
    assert lcd.list_files() == [("img1.h264", 50)]
    # The last 4 bytes of an EA15 reply are an opaque value on the first generation
    # (assumption 6 in docs/fake-screen-assumptions.md), so only "free" is meaningful here.
    assert lcd.query_space()[0] == TOTAL - 50
    assert screen.remaining_space() == TOTAL - 50


def test_client_resends_a_block_the_fake_screen_rejects():
    screen = FakeScreen()
    screen.resend_block_once = 0
    link = FakeLink(screen)
    link.is_lcd3 = True
    lcd = LcdClient(link, sleep=lambda s: None)
    lcd.upload(b"z" * 50, "img1.h264")
    assert lcd.list_files() == [("img1.h264", 50)]
    blocks = [w for w in link.write_sizes if w > 60]      # one real block plus its resend
    assert len(blocks) == 2


def test_state_query_reports_the_settings_and_the_current_file():
    """E01F: the layout seen on real hardware (20 bytes for the built-in animation)."""
    screen, _ = make_screen()
    [(cmd, data)] = talk(screen, commands.CMD_STATE)
    assert (cmd, len(data)) == (commands.CMD_STATE, 20)
    state = commands.parse_state_reply(data)
    assert state["bri"] == 10 and (state["major"], state["minor"]) == (1, 16)
    assert state["op_type"] == 255 and state["id"] == 1
    assert state["current_file"] == "default.h264"        # the built-in animation, by its real name


def test_state_query_names_the_file_being_kept_alive():
    screen, _ = make_screen()
    upload_raw(screen, "img1.h264", b"A" * 100, mode=True)
    talk(screen, commands.CMD_PLAY, b"img1.h264\x00")
    [(_, data)] = talk(screen, commands.CMD_STATE)
    assert commands.parse_state_reply(data)["current_file"] == "img1.h264"


def test_set_setting_is_reflected_in_the_state():
    screen, _ = make_screen()
    assert talk(screen, commands.CMD_SET_SETTING, bytes([42])) == []   # no reply
    [(_, data)] = talk(screen, commands.CMD_STATE)
    assert commands.parse_state_reply(data)["bri"] == 42
