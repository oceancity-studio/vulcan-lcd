# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Nothing yet.

## [0.1.0] - Unreleased

First public release.

### Added

- `LcdClient`: find the screen by USB identity, upload a file, play it, keep
  it on screen, delete it, list files, query free space and device state, set
  the brightness and the power-on picture.
- `LcdClient.play_loop()`: resends the play command once per second so a file
  stays on screen, until Ctrl-C or a `stop_event`.
- `vulcan_lcd.fake`: `FakeScreen` and `FakeLink`, a software model of the
  device for developing and testing without hardware.
- Protocol documentation (Chinese): `docs/PROTOCOL_LCD5A.md`.

[Unreleased]: https://github.com/oceancity-studio/vulcan-lcd/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/oceancity-studio/vulcan-lcd/releases/tag/v0.1.0
