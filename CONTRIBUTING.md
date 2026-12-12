# Contributing

Thanks for helping. This document covers how to set the project up, what the
rules are, and how a release is made.

## Set up

You need [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer. You do not
need the screen.

```bash
git clone https://github.com/oceancity-studio/vulcan-lcd
cd vulcan-lcd
uv sync
uv run pytest
```

Every test runs against `vulcan_lcd.fake.FakeScreen`, a software model of the
device, so the whole suite passes with nothing plugged in.

## Project layout

```
src/vulcan_lcd/frames.py     frame format: build, parse, streaming reader
src/vulcan_lcd/commands.py   the 12 commands: build requests, parse replies
src/vulcan_lcd/device.py     LcdClient: connection, upload, play, keep-alive
src/vulcan_lcd/fake.py       the simulated screen
tests/                       everything above, tested without hardware
examples/                    short runnable scripts (also run in the tests)
docs/PROTOCOL_LCD5A.md       the protocol, in Chinese
```

The dependency goes one way: `frames` <- `commands` <- `device`. `fake.py`
builds on `frames` and `commands` and must not import `device`.

## Rules

1. **A protocol change is a measurement, not an opinion.** If you change what
   the library sends or expects, say which screen and firmware you tried it
   on (GPU model, USB identity, the firmware version from `query_state()`),
   and what you observed. Pull requests that change the bytes on the wire
   without a hardware observation will be asked for one.
2. **The byte layouts are pinned by tests.** `tests/test_commands.py` and
   `tests/test_frames.py` compare frames against captures byte for byte. Do
   not edit an expected value to make a failing test pass unless you have
   measured the new value on hardware.
3. **Keep the library free of business logic.** vulcan-lcd moves files and
   sends commands. Playlists, schedules and games belong in the application
   that uses it.
4. **Never add vendor binaries, decompiled code, or firmware dumps** to the
   repository, in any form. Facts about the protocol are fine; copies of
   someone else's program are not.
5. **Dangerous commands stay behind clear names.** `set_id`, `set_op` and
   `play_op` change device state or are not fully understood. Do not call
   them from examples, and do not make them easier to trigger by accident.
6. **Never push an empty file list.** `commands.build_file_list([])` raises on
   purpose.

## Style

- Code comments, docstrings, commit messages and anything written in a source
  file are in English.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
  `fix: ...`, `feat: ...`, `docs: ...`, `test: ...`.
- Type hints on public functions. `src/vulcan_lcd/py.typed` ships with the
  package, so keep the annotations honest.
- The README is bilingual. If you change behaviour, update both halves (the
  Chinese half comes first, the English half starts at `## English`). A
  maintainer will happily fix wording in the language you are less
  comfortable with.
- `docs/PROTOCOL_LCD5A.md` is written in Chinese and is the canonical
  protocol description. Please do not translate it piecemeal: a subtly wrong
  translation of a byte layout is worse than no translation. The README has a
  one-table summary in English.

## Before you open a pull request

```bash
uv run pytest            # all green, no hardware
uv lock --check          # uv.lock matches pyproject.toml
uv build                 # the wheel and sdist still build
```

Describe what you changed and, for protocol changes, the screen you tested on.
The pull request template lists the rest.

## Reporting what works on your hardware

There is no test lab here: the second-generation path was verified on one
screen. If you try vulcan-lcd on another GPU model or firmware version, open a
"Hardware report" issue and say what worked and what did not. That is one of
the most useful contributions you can make.

## How a release is made (maintainers)

1. Update `CHANGELOG.md`, and put the new version in both `pyproject.toml`
   and `src/vulcan_lcd/__init__.py`.
2. `uv run pytest`, `uv build`.
3. Commit, then push a tag named `v<version>` (for example `v0.1.0`).
4. The `Release` workflow runs the tests, builds, publishes to PyPI through
   Trusted Publishing (no tokens are stored anywhere), and creates the GitHub
   release with the built files attached.
