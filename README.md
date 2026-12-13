# vulcan-lcd

[![PyPI](https://img.shields.io/pypi/v/vulcan-lcd)](https://pypi.org/project/vulcan-lcd/)
[![CI](https://github.com/oceancity-studio/vulcan-lcd/actions/workflows/ci.yml/badge.svg)](https://github.com/oceancity-studio/vulcan-lcd/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

[English](#english)

非官方的 Python 驱动，用来控制七彩虹 iGame 火神显卡（RTX 50 系）侧面的
LCD 智屏（内部型号 **LCD5A**）。

> **本项目与七彩虹（Colorful）无关，未获其认可或授权。**"七彩虹""iGame"
> "Vulcan" 是其各自所有者的商标，这里只是用来说明这块屏是什么。
> 协议来自对官方软件的互操作性逆向分析和真机实测，详见
> [协议文档](docs/PROTOCOL_LCD5A.md)。使用风险自担：个别命令会改写设备
> 状态，见下文「危险操作」。

## 它能做什么

- 按 USB 身份自动找到屏幕的串口。
- 上传 H.264 裸流（二代固件）并播放；一代批次走 pak 兼容层。
- 查剩余空间、文件清单、设备状态；删除文件；调亮度。
- **保活**：屏幕收不到播放命令十几秒后会退回官方动画，
  `play_loop()` 帮你每秒重发一次。
- **假屏幕**：软件模拟的屏幕，没有硬件也能开发和写测试。

想看一个完整的应用？[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank)
（把这块屏做成电子鱼缸的游戏）就是用这个库做的。

## 安装

需要 Python 3.11 以上。

```bash
pip install vulcan-lcd
```

## 30 秒上手

```python
from vulcan_lcd import LcdClient

with LcdClient.find() as lcd:          # 按 USB 身份自动找串口
    print(lcd.query_state())           # 亮度、固件版本、当前播放的文件
    print(lcd.list_files())            # [('img1.h264', 241080)]
    print(lcd.query_space())           # (剩余字节, 总字节)
```

上传一段动画并一直播放：

```python
with open("loop.h264", "rb") as f:
    clip = f.read()

lcd.upload(clip, "img2.h264",
           progress=lambda sent, total: print(f"{sent}/{total}"))
lcd.play_loop("img2.h264")             # 一直播，按 Ctrl-C 退出
```

## 开始之前：先把串口让出来（Windows）

七彩虹官方软件的后台服务 `iGameCenterService` 会一直占着屏幕的串口。
用这个库之前要先停掉它，**需要管理员权限**：

```bat
sc stop iGameCenterService
```

想恢复官方画面时再启动它：

```bat
sc start iGameCenterService
```

串口被占用时，`LcdClient.find()` 会抛出 `serial.SerialException`
（拒绝访问）。

## 素材格式和文件名

| 屏幕批次 | USB 身份 | 素材 | 验证情况 |
|---|---|---|---|
| 二代固件（LCD3，2026 年批次） | `18D1:D002` | H.264 Annex B 裸流，800×216 | 真机验证过 |
| 一代批次（LCD2） | `0C45:9830` | pak（一串 JPEG） | 按上游抓包实现，只用假屏幕测过 |

- **找 USB 身份**：Windows 设备管理器 → 「USB 串行设备」→ 详细信息 →
  硬件 ID。二代屏的厂商号 `18D1` 在公共 USB 厂商表里登记的是 Google，
  这是这块屏自己的做法，不是写错了。
- **压一段能上屏的 H.264**（等效于参考应用里的做法）：

  ```bash
  ffmpeg -i loop.mp4 -an -vf "scale=800:216" -c:v libx264 -pix_fmt yuv420p -f h264 loop.h264
  ```

  面板是倒装的，但 H.264 路径由屏幕自己处理，**不要**预先旋转画面。
- **文件名**必须是 `img<编号>.h264`（一代是 `.pak`），编号要连续，
  跳号会被屏幕悄悄丢弃；已存在的编号可以直接覆盖。二代屏出厂自带
  `img1.h264`（官方动画）。

## 危险操作

下面这几个接口要么会改设备状态，要么语义还没摸清。看懂
[协议文档](docs/PROTOCOL_LCD5A.md)之前别调用：

| 接口 | 风险 |
|---|---|
| `set_id()` | 改设备 ID，只在你确实需要区分多块屏时才有用 |
| `set_op()`、`play_op()` | 写 OPType / 播放官方模式，操作码的含义还没摸清 |
| `commands.build_file_list([])` | 库会直接拒绝推空清单：误推空清单可能清空屏幕的文件表 |
| 官方软件的「清理」功能 | 会删掉 `img2` 及之后的所有文件 |

## 接口一览

```python
lcd.list_files()                 # [(文件名, 大小)]
lcd.query_space()                # (剩余, 总量)
lcd.query_state()                # dict：bri / major / minor / op_type / id / current_file
lcd.upload(content, "img2.h264", play_after=False, progress=None)
lcd.play("img2.h264")            # 发一次播放命令
lcd.play_loop("img2.h264", interval=1.0, stop_event=None)   # 保活直到 Ctrl-C
lcd.delete("img2.h264")
lcd.set_brightness(10)
lcd.set_start_image("img2.h264")
```

`upload` 会自动按屏幕批次选注册方式，每块数据都要等屏幕确认，
传完会核实文件确实登记上了。

## 没有硬件：假屏幕

```python
from vulcan_lcd import LcdClient
from vulcan_lcd.fake import FakeLink, FakeScreen

screen = FakeScreen()
link = FakeLink(screen)
link.is_lcd3 = True                # 不写这一行 = 模拟一代屏
lcd = LcdClient(link, sleep=lambda s: None)

lcd.upload(b"...", "img1.h264")    # 不碰串口
assert screen.playing_now() == "__default__"
```

假屏幕的行为是照协议笔记模拟出来的，不是测量出来的；哪些已经和真机
对过、哪些还是猜测，见 [假设清单](docs/fake-screen-assumptions.md)。
它对「多久不保活就退回官方动画」故意设得比真机严格（1.5 秒）。

## 出问题时

- **找不到屏幕**：确认设备管理器里有对应的 USB 串行设备；USB 线要插在
  屏幕上（屏幕完全靠 USB 供电）。
- **拒绝访问**：官方服务还占着串口，见「开始之前」。
- **上传被拒 / 传完找不到文件**：检查文件名和编号是否连续。
- **屏幕卡死**（写入有确认但清单不更新）：断电 10 秒再插。

欢迎到 [Issues](https://github.com/oceancity-studio/vulcan-lcd/issues)
报告，尤其是别的显卡型号或固件版本上的结果。

## 从源码运行

```bash
git clone https://github.com/oceancity-studio/vulcan-lcd
cd vulcan-lcd
uv sync
uv run pytest
```

测试全部跑在假屏幕上，不需要插屏。目前只在 Windows 上开发和测试过；
库本身只用 pyserial，Linux / macOS 上的结果欢迎反馈。

`examples/` 里有几个可以直接跑的小例子：

```bash
uv run python examples/01_find_screen.py              # 读屏幕状态
uv run python examples/02_upload_and_play.py loop.h264   # 传到下一个空槽位并一直播
uv run python examples/03_keep_alive.py img2.h264 10     # 把已有的文件播 10 秒
```

## 许可证

[MIT](LICENSE)。协议文档（`docs/`）同样以 MIT 发布。

## 致谢

二代屏（LCD5A）的协议来自本项目自己的逆向分析和真机实测。一代屏的协议
事实、以及本项目对照过的资料来自下面这些公开成果，一并致谢
（详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）：

- [ChangLe2002/vulcan-lcd-uploader](https://github.com/ChangLe2002/vulcan-lcd-uploader)（MIT）
- whgjjim 的公开逆向分析文章《iGame七彩虹Vulcan火神小屏幕通信协议》
  （CSDN，2025-06，CC BY-SA 4.0；仅引用了事实性参数）
- [zhehaosun717/igame-vulcan-lcd-tool](https://github.com/zhehaosun717/igame-vulcan-lcd-tool)（MIT）
- [wiselike/LCD](https://github.com/wiselike/LCD)（Apache-2.0）

---

## English

An unofficial Python driver for the LCD smart screen on the side of
Colorful iGame Vulcan GPUs (RTX 50 series). The screen's internal model name
is **LCD5A**.

> **This project is not affiliated with, endorsed by, or authorized by
> Colorful.** "Colorful", "iGame" and "Vulcan" are trademarks of their
> respective owners and are used here only to describe the hardware.
> The protocol was recovered by reverse engineering the vendor software for
> interoperability and by testing on real hardware; see the
> [protocol document](docs/PROTOCOL_LCD5A.md) (Chinese). Use at your own
> risk: a few commands rewrite device state, see "Dangerous operations".

## What it does

- Finds the screen's serial port automatically by USB identity.
- Uploads H.264 raw streams (second-generation firmware) and plays them;
  the first batch of screens is supported through a pak compatibility layer.
- Queries free space, the file list and device state; deletes files; sets
  brightness.
- **Keep-alive**: the screen falls back to its built-in animation about ten
  seconds after the last play command. `play_loop()` resends it every second
  for you.
- **Fake screen**: a software model of the device, so you can develop and
  test without any hardware.

Looking for a complete application?
[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank) (a
game that turns the screen into a virtual fish tank) is built on this
library.

## Installation

Python 3.11 or newer is required.

```bash
pip install vulcan-lcd
```

## 30-second start

```python
from vulcan_lcd import LcdClient

with LcdClient.find() as lcd:          # finds the serial port by USB identity
    print(lcd.query_state())           # brightness, firmware version, current file
    print(lcd.list_files())            # [('img1.h264', 241080)]
    print(lcd.query_space())           # (free bytes, total bytes)
```

Upload a clip and keep it playing:

```python
with open("loop.h264", "rb") as f:
    clip = f.read()

lcd.upload(clip, "img2.h264",
           progress=lambda sent, total: print(f"{sent}/{total}"))
lcd.play_loop("img2.h264")             # plays until Ctrl-C
```

## Before you start: free the serial port (Windows)

The background service of the vendor software, `iGameCenterService`, holds
the screen's serial port all the time. Stop it before using this library.
**This needs administrator rights:**

```bat
sc stop iGameCenterService
```

Start it again to get the vendor's own content back:

```bat
sc start iGameCenterService
```

While the service holds the port, `LcdClient.find()` raises
`serial.SerialException` (access denied).

## Media format and file names

| Screen batch | USB identity | Media | Verification |
|---|---|---|---|
| Second-generation firmware (LCD3, 2026 batch) | `18D1:D002` | H.264 Annex B raw stream, 800×216 | Verified on hardware |
| First batch (LCD2) | `0C45:9830` | pak (a sequence of JPEGs) | Implemented from upstream captures, tested on the fake screen only |

- **Finding the USB identity**: Windows Device Manager → "USB Serial
  Device" → Details → Hardware Ids. The vendor ID `18D1` reported by the
  second-generation screen is registered to Google Inc. in the public USB
  vendor list. That is how this device identifies itself; it is not a typo.
- **Encoding a clip that plays** (equivalent to what the reference
  application does):

  ```bash
  ffmpeg -i loop.mp4 -an -vf "scale=800:216" -c:v libx264 -pix_fmt yuv420p -f h264 loop.h264
  ```

  The panel is mounted upside down, but on the H.264 path the screen
  handles that itself. Do **not** rotate the picture in advance.
- **File names** must look like `img<N>.h264` (`.pak` on the first
  generation) with consecutive numbers. A gap in the numbering is dropped
  silently; an existing number can be overwritten. Second-generation screens
  ship with `img1.h264` (the vendor's own animation).

## The protocol in one table

Frame: `5A 9F A9 | LEN (2B, big-endian, = total length − 5) | CMD (2B,
big-endian) | data | SUM16 (2B, big-endian)`. `SUM16` is the byte sum of
every frame byte except the two checksum bytes themselves. Multi-byte numbers
are big-endian; file names are ASCII with a `00` terminator.

| Code | Vendor method | Data | Reply |
|---|---|---|---|
| `EA15` | GetSDSize | empty | free (4B) + total (4B) |
| `E31C` | ModeUpload | `00` + size (4B) + sum16 of the file + language (1B) + name + `00` | block number (2B) + status (1B): `01` accepted, `04` resend |
| `E41B` | UploadFile | block number (2B, from 0) + up to 16384 bytes | same as above |
| `E51A` | SetImg / PlayMov | name + `00` | none |
| `E619` | GetImages | empty = query; a sequence of entries = push the whole list | entries: flags (2B) + size (3B) + name + `00` (query only) |
| `E718` | DeleteMov | `00` + name + `00` | none |
| `E01F` | GetID / GetSetting / GetCOMCheckID | empty | settings frame: brightness, firmware version, OPType, device ID, current file name |
| `E11E` | SetSetting | brightness (1B) | none |
| `EB14` | SetOP | OPType (1B) | none |
| `EC13` | SetID | device ID (1B) | none |
| `E916` | SetStartIMG | name + `00` | none |
| `E21D` | PlayOp | opcode (1B) | none |

Writes are sliced to 4KB with a 2ms gap (the device's receive buffer is
small). The full document, including the differences between the two screen
generations, is [`docs/PROTOCOL_LCD5A.md`](docs/PROTOCOL_LCD5A.md) (Chinese).

## Dangerous operations

The calls below either change device state or are not fully understood yet.
Do not use them until you have read the
[protocol document](docs/PROTOCOL_LCD5A.md).

| Call | Risk |
|---|---|
| `set_id()` | Rewrites the device ID. Only useful to tell several screens apart. |
| `set_op()`, `play_op()` | Write OPType / play an official mode. The meaning of the opcodes is not mapped yet. |
| `commands.build_file_list([])` | The library refuses to push an empty list: a stray empty push may wipe the screen's file table. |
| The "clean up" button in the vendor software | Deletes `img2` and everything after it. |

## API at a glance

```python
lcd.list_files()                 # [(name, size)]
lcd.query_space()                # (free, total)
lcd.query_state()                # dict: bri / major / minor / op_type / id / current_file
lcd.upload(content, "img2.h264", play_after=False, progress=None)
lcd.play("img2.h264")            # send one play command
lcd.play_loop("img2.h264", interval=1.0, stop_event=None)   # keep alive until Ctrl-C
lcd.delete("img2.h264")
lcd.set_brightness(10)
lcd.set_start_image("img2.h264")
```

`upload` picks the registration step for the screen generation, waits for an
acknowledgement of every block, and checks at the end that the file is
really registered.

## No hardware: the fake screen

```python
from vulcan_lcd import LcdClient
from vulcan_lcd.fake import FakeLink, FakeScreen

screen = FakeScreen()
link = FakeLink(screen)
link.is_lcd3 = True                # leave this out to model a first-generation screen
lcd = LcdClient(link, sleep=lambda s: None)

lcd.upload(b"...", "img1.h264")    # no serial port involved
assert screen.playing_now() == "__default__"
```

The fake screen is modelled on the protocol notes, not measured. Which of
its behaviours have been checked against real hardware and which are still
guesses is listed in the
[assumptions document](docs/fake-screen-assumptions.md). Its keep-alive
window is deliberately stricter than real hardware (1.5 seconds).

## Troubleshooting

- **Screen not found**: make sure the USB serial device shows up in Device
  Manager. The USB cable must be plugged into the screen (the screen is
  powered entirely over USB).
- **Access denied**: the vendor service still holds the port, see "Before
  you start".
- **Upload rejected / file missing after upload**: check the file name and
  that the slot numbers are consecutive.
- **Screen stuck** (writes are acknowledged but the list never updates):
  unplug it for 10 seconds.

Reports are welcome on the
[issue tracker](https://github.com/oceancity-studio/vulcan-lcd/issues),
especially results from other GPU models or firmware versions.

## Running from source

```bash
git clone https://github.com/oceancity-studio/vulcan-lcd
cd vulcan-lcd
uv sync
uv run pytest
```

All tests run against the fake screen; no hardware is needed. The library
has been developed and tested on Windows only. It uses nothing but pyserial,
so results from Linux and macOS are welcome.

`examples/` has a few runnable scripts:

```bash
uv run python examples/01_find_screen.py                 # read the screen state
uv run python examples/02_upload_and_play.py loop.h264      # upload to the next free slot, keep playing
uv run python examples/03_keep_alive.py img2.h264 10        # play an existing file for 10 seconds
```

## License

[MIT](LICENSE). The protocol documents in `docs/` are MIT-licensed too.

## Acknowledgements

The second-generation (LCD5A) protocol comes from this project's own reverse
engineering and hardware tests. The first-generation protocol facts, and the
material this project was checked against, come from the public work below
(details in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)):

- [ChangLe2002/vulcan-lcd-uploader](https://github.com/ChangLe2002/vulcan-lcd-uploader) (MIT)
- whgjjim's public reverse-engineering article《iGame七彩虹Vulcan火神小屏幕通信协议》
  (CSDN, 2025-06, CC BY-SA 4.0; only factual parameters were used)
- [zhehaosun717/igame-vulcan-lcd-tool](https://github.com/zhehaosun717/igame-vulcan-lcd-tool) (MIT)
- [wiselike/LCD](https://github.com/wiselike/LCD) (Apache-2.0)
