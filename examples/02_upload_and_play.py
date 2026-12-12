"""Upload an H.264 clip and keep it on screen until Ctrl-C.

    python examples/02_upload_and_play.py loop.h264 [N]

The clip must be an H.264 Annex B raw stream (a ``.h264`` file, no container)
at 800x216. One way to make one:

    ffmpeg -i loop.mp4 -an -vf "scale=800:216" -c:v libx264 -pix_fmt yuv420p -f h264 loop.h264

The file name on the screen has to be ``img<N>.h264`` with consecutive
numbers: a gap in the numbering is dropped silently. Without ``N`` the clip
goes to the number right after the highest one already on the screen. Give
``N`` to pick the slot yourself (an existing number is overwritten).
"""

import re
import sys

from vulcan_lcd import LcdClient, LcdError, UploadError, commands


def next_slot(files: list[tuple[str, int]]) -> int:
    """One higher than the highest ``img<N>`` on the screen (1 when it is empty)."""
    numbers = [commands.slot_number(name) or 0 for name, _ in files]
    return max(numbers, default=0) + 1


def main(argv: list[str]) -> None:
    if len(argv) < 2 or (len(argv) > 2 and not re.fullmatch(r"\d+", argv[2])):
        raise SystemExit(__doc__)
    path = argv[1]

    with open(path, "rb") as f:
        clip = f.read()

    def show(sent: int, total: int) -> None:
        print(f"\ruploading: {sent}/{total} bytes", end="", flush=True)

    with LcdClient.find() as lcd:
        before = lcd.list_files()
        number = int(argv[2]) if len(argv) > 2 else next_slot(before)
        name = f"img{number}.h264"
        print("before:      ", before)
        print(f"uploading {len(clip)} bytes as {name}")
        try:
            lcd.upload(clip, name, progress=show)
        except UploadError as exc:
            raise SystemExit(f"\nupload failed: {exc}")
        print()
        print("after:       ", lcd.list_files())
        print(f"playing {name}; press Ctrl-C to stop")
        lcd.play_loop(name)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except KeyboardInterrupt:
        pass
    except LcdError as exc:
        raise SystemExit(f"{exc}\nIs the vendor's service still holding the port?")
