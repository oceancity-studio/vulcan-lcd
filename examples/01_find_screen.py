"""Find the screen and print what it reports.

    python examples/01_find_screen.py

The vendor's Windows service holds the serial port while it runs, so stop it
first (administrator shell):  sc stop iGameCenterService
"""

from vulcan_lcd import LcdClient, LcdError, find_port


def main() -> None:
    port = find_port()
    if port is None:
        raise SystemExit("No LCD screen found. Is it plugged in?")

    print(f"screen found on {port}")
    with LcdClient.find(port) as lcd:
        print("generation:  ", "LCD3 (second)" if lcd.is_lcd3 else "LCD2 (first)")
        print("state:       ", lcd.query_state())
        print("files:       ", lcd.list_files())
        free, total = lcd.query_space()
        print(f"space:        {free} of {total} bytes free")


if __name__ == "__main__":
    try:
        main()
    except LcdError as exc:
        raise SystemExit(f"{exc}\nIs the vendor's service still holding the port?")
