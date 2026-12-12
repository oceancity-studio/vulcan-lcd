# Security policy

## What counts as a security issue here

vulcan-lcd sends commands to a piece of hardware, so the problems we most want
to hear about privately are the ones that can hurt someone's device or data:

- a sequence of calls made through this library that wipes the screen's file
  table, corrupts stored files, or leaves the screen unusable;
- a way for a crafted file name or file content to do the same;
- a flaw in the GitHub workflows of this repository (for example, a way to
  publish to PyPI without going through the release process).

Ordinary bugs (an upload that fails, a wrong value in a reply) go to the normal
[issue tracker](https://github.com/oceancity-studio/vulcan-lcd/issues).

## How to report

Use GitHub's private reporting: open the **Security** tab of this repository
and choose **Report a vulnerability**. The report is visible only to the
maintainers until a fix is published.

Please include:

- the version of vulcan-lcd (`python -c "import vulcan_lcd; print(vulcan_lcd.__version__)"`);
- your screen generation and firmware version (from `query_state()`);
- the exact sequence of calls, and what the screen did afterwards;
- whether the vendor software can still see and play the files on the screen.

You will get a first reply within a week. If the report is confirmed, the fix
is released as a new version and the problem is described in `CHANGELOG.md`.
If you want to be credited, say so; otherwise the report stays anonymous.

## What this library does on your machine

So you can judge the risk for yourself:

- It looks through the list of serial ports for the one whose USB identity is
  `18D1:D002` or `0C45:9830` and opens only that port. (You can also hand it
  a port name yourself.) It never reads from or writes to any other port.
- It does not touch the network, does not read or write files on its own
  (uploading sends the bytes you hand it), and does not start or stop any
  Windows service. Stopping the vendor service is left to you.
- It has one dependency, pyserial.

## Supported versions

Only the latest release of the 0.x series receives fixes.
