"""Play a file that is already on the screen and keep it there.

    python examples/03_keep_alive.py img2.h264 [seconds]

Without ``seconds`` it plays until Ctrl-C. With ``seconds`` it stops by
itself after that long, which shows the ``stop_event`` form of
``play_loop`` (handy when the keep-alive runs inside a larger program).

The screen falls back to its built-in animation a few seconds after the
last play command, so nothing has to be "switched back" on exit.
"""

import sys
import threading

from vulcan_lcd import LcdClient, LcdError


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        raise SystemExit(__doc__)
    name = argv[1]
    seconds = float(argv[2]) if len(argv) > 2 else None

    with LcdClient.find() as lcd:
        on_screen = dict(lcd.list_files())
        if name not in on_screen:
            raise SystemExit(f"{name} is not on the screen. Upload it first "
                             "(see 02_upload_and_play.py).")

        stop = threading.Event()
        if seconds is not None:
            threading.Timer(seconds, stop.set).start()
            print(f"playing {name} for {seconds:g}s")
        else:
            print(f"playing {name}; press Ctrl-C to stop")
        lcd.play_loop(name, stop_event=stop)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except KeyboardInterrupt:
        pass
    except LcdError as exc:
        raise SystemExit(f"{exc}\nIs the vendor's service still holding the port?")
