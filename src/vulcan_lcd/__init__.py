"""vulcan-lcd: an unofficial Python driver for the LCD smart screen on
Colorful iGame Vulcan RTX 50-series GPUs (internal model LCD5A).

It talks to the screen over the USB virtual serial port and can upload clips,
play them, keep them on screen, and read the device state. A software model
of the screen (:mod:`vulcan_lcd.fake`) lets you develop and test without any
hardware attached.

Quick start::

    from vulcan_lcd import LcdClient

    with LcdClient.find() as lcd:            # finds the serial port by USB identity
        print(lcd.query_state())             # brightness, firmware version, current file
        lcd.upload(open("loop.h264", "rb").read(), "img2.h264")
        lcd.play_loop("img2.h264")           # plays until Ctrl-C

The full protocol is documented in ``docs/PROTOCOL_LCD5A.md``.

This project is not affiliated with Colorful. "Colorful", "iGame" and
"Vulcan" are trademarks of their owner and are used here only to describe the
hardware this driver talks to.
"""

from vulcan_lcd import fake
from vulcan_lcd.commands import (
    ACK_ACCEPT, ACK_RESEND, CMD_ANNOUNCE, CMD_DATA, CMD_DELETE, CMD_LIST,
    CMD_PLAY, CMD_PLAY_OP, CMD_QUERY_SPACE, CMD_SET_ID, CMD_SET_OP,
    CMD_SET_SETTING, CMD_SET_START_IMG, CMD_STATE,
)
from vulcan_lcd.device import (
    LcdClient, LcdError, LcdTimeout, SerialTransport, UploadError, find_port,
)

__version__ = "0.1.0"

__all__ = [
    "LcdClient", "SerialTransport", "LcdError", "LcdTimeout", "UploadError",
    "find_port", "fake",
    "ACK_ACCEPT", "ACK_RESEND",
    "CMD_QUERY_SPACE", "CMD_ANNOUNCE", "CMD_DATA", "CMD_PLAY", "CMD_LIST",
    "CMD_DELETE", "CMD_STATE", "CMD_SET_SETTING", "CMD_SET_OP", "CMD_SET_ID",
    "CMD_SET_START_IMG", "CMD_PLAY_OP",
]
