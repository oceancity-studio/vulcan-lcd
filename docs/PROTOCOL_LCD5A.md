# 七彩虹 iGame 火神智屏（LCD5A）串口协议 · 全指令集

> 适用对象：RTX 50 系 iGame Vulcan 显卡的磁吸 LCD 智屏（内部型号 **LCD5A**，
> 官方软件称"智屏·维"），**第二代固件**（USB 身份 `VID_18D1 & PID_D002`，
> 2026 年批次）。
> 本文指令集来自对官方软件（iGame Center 2.0.0.84 的
> `iGameAPI.LCD.CSharp.dll`）的互操作性逆向分析，并经真机逐条实测验证，
> 可复现、可复核。
> 配套实现：本仓库的 `vulcan-lcd`（Python，只依赖 pyserial）。
> 本文档与该项目均为非官方作品，与七彩虹（Colorful）无关。
>
> ⚠️ 第一代批次（`VID_0C45 & PID_9830`）走另一套"pak/JPEG"流程，
> 见文末"两代差异"。本文未注明"未实测"的字段均为真机验证过的事实。

## 1. 设备与连接

- 插上电脑枚举为 **USB 虚拟串口**（设备管理器"USB 串行设备"，COM 号）。
  复合设备：MI_00 = 串口（协议通道），MI_01/MI_02 未探明。二代屏的厂商号
  `18D1` 在公共 USB 厂商表里登记的是 Google Inc.——这是这块屏自己的身份
  标识，并非笔误。
- 串口参数 **115200 8N1**。二代固件实测吞吐 ~50-70KB/s，与波特率档位
  基本无关（阶梯试到 2000000 无显著差异），波特率疑似虚设参数。
- **串口独占**：与官方服务 `iGameCenterService` 冲突，使用前须停掉它
  （`sc stop iGameCenterService`，停启需要管理员）。
- 供电完全走 USB 线；不插线纯黑屏。
- 面板物理 800×216，**倒装**（一代的 JPEG 画面需预先旋转 180°；二代的
  H.264 画面由屏幕自行处理，不要预转，见 §4）。

## 2. 帧格式

```
5A 9F A9 | LEN(2字节大端) | CMD(2字节大端) | 数据 | SUM16(2字节大端)
```

- `LEN` = 整帧长度 − 5（即 CMD+数据+SUM16 的字节数）。
- `SUM16` = 对 **帧头起至数据末尾**（不含校验和自身 2 字节）逐字节累加，
  取低 16 位，大端存放。**不是 CRC**（上游试遍 CRC16/32 均不符）。
- 金标准（查空间）：`5A 9F A9 00 04 EA 15 02 A5`。
- 串口写入按 **4KB 分片、间隔 2ms**（设备接收缓冲小，不分片连写会卡死）。

## 3. 指令集总表（12 条）

| CMD | 官方方法名 | 作用 | 应答 |
|---|---|---|---|
| `EA15` | GetSDSize | 查剩余/总容量 | 剩余(4B) + 总量(4B)，均大端 |
| `E31C` | ModeUpload | 模式注册/宣布上传 | 块序号(2B) + 状态(1B) |
| `E41B` | UploadFile | 发数据块 | 同上（以 E31C 帧回） |
| `E51A` | SetImg / PlayMov | 播放指定文件 | 无 |
| `E619` | GetImages | 查/推文件清单 | 条目序列（见 §5） |
| `E718` | DeleteMov | 删除文件 | 无 |
| `E01F` | GetID / GetSetting / GetCOMCheckID | 状态/设置查询 | 设置帧（见 §6） |
| `E11E` | SetSetting | 写亮度 | 无 |
| `EB14` | SetOP | 写 OPType | 无 |
| `EC13` | SetID | 写设备 ID | 无 |
| `E916` | SetStartIMG | 设开机默认画面（并立即播放） | 无 |
| `E21D` | PlayOp | 播放官方模式 | 无（op 0~15 真机扫描无状态变化，语义待官方软件抓包） |

## 4. 文件上传（LCD3 流程，两步缺一不可）

1. **模式注册**（官方 `ModeUpload`）：
   `E31C + [00 | 文件大小(4B大端) | sum16(文件全部字节) | 语言(实测 0 可过) | 文件名 + 00]`
   → 睡 1 秒 → 读确认帧（块序号 2B + 状态 1B，状态 `01` = 接受）。
   **没走这一步的文件不进屏幕的"模式表"，E51A 点名会被静默忽略**
   ——这是二代固件 E51A"看似失效"的真正原因。
2. **数据块**（官方 `UploadFile`）：`E41B + 块序号(2B，从 0 起) + 数据`，
   每块 ≤16384 字节，每块等 E31C 确认（`01` 接受 / `04` 重发）。
3. 文件登记是**异步的**（秒级延迟）：传完立即查清单会扑空，须轮询等待。
4. 素材格式：**H.264 Annex B 裸流**（无容器）。实测 800×216、2 秒、
   30fps、libx264 crf28 仅 4112 字节即可播放。**方向注意**：h264 帧
   设备按原样上屏（视频路径自行处理面板倒装），**不要**像 JPEG 路径
   那样预转 180°——预转会上下颠倒（2026-11-30 用户目视实测确认）。
5. 槽位：`imgN.h264` 连续编号（跳号被静默丢弃）；官方上传占 img1。

## 5. 文件清单

- **查询**：`E619` 空负载 → 设备回 **E619 帧**，payload = 条目序列：
  `标志(2B，实测恒 0000) + 大小(3B 大端) + 文件名 + 00`，逐条连排。
- **推送**：`E619` 带条目（同上格式连排）= 上传后的"提交/生效"动作。
  推送有应答（二代实测回 1 帧），且**推送不登记文件**（假条目不会被采纳）。
- 大小字段精确等于文件字节数（四段素材逐一核对无误）。

## 6. 状态/设置查询（E01F）

`E01F` 空负载 → 设备回 **E01F 帧**。实测 payload（20 字节）：

```
0a 00 | 01 10 | 00 xx | 01 | 当前播放文件名 + 00
```

官方 `GetSetting` 按"集合下标"解析：**item0 = 亮度，item2/3 = 固件版本
主/次号（实测 1.16），item5 = OPType，item6 = 设备 ID**；尾部 ASCII =
当前播放文件名（可机器验证播放切换结果）。实测样本：亮度 10、
ID 1、OPType 255（未设置态）；写 EB14 后该字节随之变化。

## 7. 播放与心跳

- `E51A + 文件名 + 00` 立即切换播放。
- **1Hz 重发维持**：静默约十几秒后回退内置 `default.h264`（官方默认
  动画，不在清单里）。两代固件此机制一致。
- **播放模型 = 选中即循环（对照官方程序集确认，2026-12-10）**：
  设备对选中文件只有一种行为——循环播放，没有任何"顺序播放/播完
  停帧"开关。`E51A` 负载除文件名外无任何方式字节；`E21D PlayOp`/
  `EB14 SetOP` 的 OpType 是**产品族选择**（枚举只有 Vulcan/Kudan 两值，
  切换官方主题用），与播放语义无关；官方 App 自己也是应用层定时轮换
  （LCD5A.BackTimer/TimerChanged）+ 监控数据推帧。**推论**：有限长度
  的自定义素材播完会绕回帧 0（例如片头是全白画面，就会再闪一次）——
  播放端必须在片尾前留足提前量切走。**2026-12-10 真屏双向夹逼定档**
  （vulcan-fishtank 仓库的 tools/probe_play_semantics.py，由屏幕持有者
  逐档确认）：白闪→提前量调大、跳帧→调小。切换指令含 0.55~0.65s 的
  执行延迟（7.35s 发出无白闪、7.45s 发出白闪夹出）；白天 7.35s 干净但
  夜间实测骑在 8.0s 绕回边界上（±0.05s 浮动决定闪不闪）——**安全定档
  7.30s 切回**（执行时刻 7.85~7.95 稳落片内）。参考应用 vulcan-fishtank
  的喂食片长 8.0s，在 7.30s 切回（提前量 0.70s）。
- `E916 + 文件名 + 00`（SetStartIMG）：设开机默认画面，**且立即切换播放**，
  可用 E01F 读回验证。

## 8. 已知的坑

- 串口独占（iGameCenterService）；官方"清理"功能会删 img2 及之后全部。
- 屏幕偶发卡死（写入有确认但清单不更新）：断电 10 秒恢复。
- E619 查询偶发回空清单（命令连发后）：重试即可。
- 蓝牙串口可能抢占相同 COM 号（上游记录）。
- `EC13 SetID` 会改设备 ID——多设备组网场景才需要，单设备**不要写**。

## 9. 两代差异（LCD2 ↔ LCD3）

| | LCD2（0C45:9830，一代） | LCD3（18D1:D002，二代） |
|---|---|---|
| 素材格式 | pak（JPEG 序列 + 长度前缀，单帧 ≤32KB） | H.264 Annex B 裸流 |
| 上传 | E31C 宣布（`00 00|大小3B|和|01|名`）→ 块 | **ModeUpload**（`00|大小4B|和|语言|名`）→ 块 |
| E51A | 直接生效 | 需先 ModeUpload 注册 |
| E619 推送 | 无应答 | 有应答（1 帧） |
| 空间 | ~61MB，EA15 应答只解析前 4B | ~87MB，EA15 = 剩余+总量各 4B |
| 吞吐 | 锁 115200（~11KB/s，29MB≈43 分钟） | ~50-70KB/s，与波特率无关，秒级 |

## 10. 来源与致谢

- 本代（LCD3/18D1:D002）协议：对 iGame Center 2.0.0.84 官方软件的互操作性
  逆向分析 + 真机实测（2026-11-30），实现见本仓库 `src/vulcan_lcd/`。
- 一代（0C45:9830）协议主体：
  [ChangLe2002/vulcan-lcd-uploader](https://github.com/ChangLe2002/vulcan-lcd-uploader)
  （`docs/PROTOCOL.md`，MIT；其事实性参数出自 whgjjim 的公开逆向文章
  《iGame七彩虹Vulcan火神小屏幕通信协议》，CSDN，2025-06，CC BY-SA 4.0）。
- 串口现象、VID:PID：
  [zhehaosun717/igame-vulcan-lcd-tool](https://github.com/zhehaosun717/igame-vulcan-lcd-tool)（MIT）。
- 遥测推送通道（E01F 旧格式、LCD1/2 族）：
  [wiselike/LCD](https://github.com/wiselike/LCD)（Apache-2.0）。

> 分享/转载本文请注明上述来源。实测数据（应答十六进制样本）欢迎直接引用。

---

## English

# Colorful iGame Vulcan smart screen (LCD5A) serial protocol · Full command set

> Applies to: the magnetically attached LCD smart screen of RTX 50 series
> iGame Vulcan GPUs (internal model **LCD5A**, called "智屏·维" in the
> vendor software), **second-generation firmware** (USB identity
> `VID_18D1 & PID_D002`, 2026 batch).
> The command set in this document was recovered by interoperability
> reverse engineering of the vendor software (`iGameAPI.LCD.CSharp.dll`
> of iGame Center 2.0.0.84) and verified command by command on real
> hardware; it is reproducible and re-checkable.
> Companion implementation: `vulcan-lcd` in this repository (Python,
> depends only on pyserial).
> Both this document and the project are unofficial works, not affiliated
> with Colorful.
>
> ⚠️ The first-generation batch (`VID_0C45 & PID_9830`) uses a different
> "pak/JPEG" flow — see "Differences between the two generations" at the
> end. Unless a field is explicitly marked "not verified on hardware",
> it is a fact verified on real hardware.

## 1. Device and connection

- Plugged into a PC, the screen enumerates as a **USB virtual serial
  port** ("USB Serial Device" in Device Manager, with a COM number). It
  is a composite device: MI_00 = the serial port (the protocol channel);
  MI_01/MI_02 are unmapped. The vendor ID `18D1` of the second-generation
  screen is registered to Google Inc. in the public USB vendor list —
  that is this screen's own identity, not a typo.
- Serial parameters are **115200 8N1**. Measured throughput on the
  second-generation firmware is ~50-70 KB/s and is essentially
  independent of the baud-rate setting (stepping the rate up to 2000000
  made no significant difference); the baud rate is most likely a dummy
  parameter.
- **The serial port is exclusive**: it conflicts with the vendor service
  `iGameCenterService`; stop that service before use
  (`sc stop iGameCenterService`; stopping and starting it requires
  administrator rights).
- Power comes entirely over the USB cable; with no cable the screen is
  completely black.
- The panel is physically 800×216 and **mounted upside down** (the
  first-generation JPEG images must be rotated 180° in advance; for
  second-generation H.264 the screen handles that itself — do not
  pre-rotate, see §4).

## 2. Frame format

```
5A 9F A9 | LEN(2字节大端) | CMD(2字节大端) | 数据 | SUM16(2字节大端)
```

- `LEN` = total frame length − 5 (i.e. the byte count of CMD + data +
  SUM16).
- `SUM16` = a byte-wise sum over **everything from the frame header to
  the end of the data** (not counting the 2 checksum bytes themselves),
  taking the low 16 bits, stored big-endian. **It is not a CRC** (the
  upstream project tried every CRC16/32 variant and none matched).
- Golden reference frame (the space query): `5A 9F A9 00 04 EA 15 02 A5`.
- Serial writes go out in **4 KB chunks with a 2 ms gap** (the device's
  receive buffer is small; writing everything in one unbroken run hangs
  the device).

## 3. Command table (12 commands)

| CMD | Vendor method | Purpose | Reply |
|---|---|---|---|
| `EA15` | GetSDSize | Query free/total capacity | free (4B) + total (4B), both big-endian |
| `E31C` | ModeUpload | Mode registration / announce an upload | block number (2B) + status (1B) |
| `E41B` | UploadFile | Send a data block | same as above (replied with an E31C frame) |
| `E51A` | SetImg / PlayMov | Play the named file | none |
| `E619` | GetImages | Query / push the file list | a sequence of entries (see §5) |
| `E718` | DeleteMov | Delete a file | none |
| `E01F` | GetID / GetSetting / GetCOMCheckID | State/settings query | settings frame (see §6) |
| `E11E` | SetSetting | Write brightness | none |
| `EB14` | SetOP | Write OPType | none |
| `EC13` | SetID | Write the device ID | none |
| `E916` | SetStartIMG | Set the boot-time default image (and play it immediately) | none |
| `E21D` | PlayOp | Play an official mode | none (ops 0-15 produced no state change when scanned on hardware; semantics await captures of the vendor software) |

## 4. File upload (the LCD3 flow; both steps are required)

1. **Mode registration** (vendor `ModeUpload`):
   `E31C + [00 | file size (4B, big-endian) | sum16 (over all file bytes) | language (measured: 0 works) | file name + 00]`
   → sleep 1 second → read the acknowledgement frame (block number 2B +
   status 1B; status `01` = accepted).
   **A file that skips this step never enters the screen's "mode table",
   and naming it in an E51A is silently ignored**
   — this is the real reason E51A "seems to do nothing" on the
   second-generation firmware.
2. **Data blocks** (vendor `UploadFile`): `E41B + block number (2B,
   starting at 0) + data`, at most 16384 bytes per block; wait for the
   E31C acknowledgement after each block (`01` accepted / `04` resend).
3. File registration is **asynchronous** (a delay on the order of
   seconds): querying the list immediately after the upload finishes
   comes up empty; poll and wait.
4. Media format: a **raw H.264 Annex B stream** (no container). Verified
   on hardware: 800×216, 2 seconds, 30 fps, libx264 crf28 — as small as
   4112 bytes plays fine. **Orientation warning**: the device puts H.264
   frames on the panel exactly as they are (the video path handles the
   upside-down panel itself); do **not** pre-rotate 180° the way the JPEG
   path requires — pre-rotating turns the picture upside down (confirmed
   visually on hardware, 2026-11-30).
5. Slots: `imgN.h264` with consecutive numbers (gaps are dropped
   silently); the vendor's own upload occupies img1.

## 5. File list

- **Query**: `E619` with an empty payload → the device replies with an
  **E619 frame** whose payload is a sequence of entries:
  `flags (2B, measured constant 0000) + size (3B, big-endian) + file name + 00`,
  concatenated entry by entry.
- **Push**: `E619` carrying entries (concatenated in the same format) is
  the "commit/activate" step after an upload. A push is acknowledged
  (measured on the second generation: 1 reply frame), and **pushing does
  not register files** (bogus entries are not adopted).
- The size field equals the file's byte count exactly (checked one by one
  against four clips; no discrepancy).

## 6. State/settings query (E01F)

`E01F` with an empty payload → the device replies with an **E01F frame**.
Payload measured on hardware (20 bytes):

```
0a 00 | 01 10 | 00 xx | 01 | 当前播放文件名 + 00
```

The vendor's `GetSetting` parses it by "collection index": **item0 =
brightness, item2/3 = firmware version major/minor (1.16 measured),
item5 = OPType, item6 = device ID**; the trailing ASCII is the name of
the file currently playing (which makes playback switches
machine-verifiable). Measured sample: brightness 10, ID 1, OPType 255
(the unset state); after writing EB14 the corresponding byte follows.

## 7. Playback and keep-alive

- `E51A + name + 00` switches playback immediately.
- **Resend at 1 Hz to keep it alive**: after roughly ten-odd seconds of
  silence the screen falls back to the built-in `default.h264` (the
  vendor's default animation; it is not in the file list). Both firmware
  generations share this mechanism.
- **Playback model = selected means looping (confirmed against the vendor
  assembly, 2026-12-10)**: for a selected file the device has exactly one
  behaviour — play it in a loop. There is no "play in sequence / freeze
  on the last frame" switch of any kind. The `E51A` payload carries no
  mode byte besides the file name; the OpType of `E21D PlayOp` /
  `EB14 SetOP` is a **product-family selector** (the enum has exactly two
  values, Vulcan/Kudan, used to switch the vendor's own themes) and has
  nothing to do with playback semantics; the vendor app itself merely
  rotates clips on an application-level timer
  (LCD5A.BackTimer/TimerChanged) plus pushes frames of monitoring data.
  **Corollary**: a custom clip of finite length wraps around to frame 0
  when it finishes (if the clip opens on plain white, it flashes white
  once more) — the player side must leave enough lead time and switch
  away before the clip ends. **Pinned down on a real screen by bracketing
  from both sides, 2026-12-10** (tools/probe_play_semantics.py in the
  vulcan-fishtank repo, confirmed step by step by the screen's owner):
  white flash → increase the lead time; dropped frames → decrease it.
  The switch command carries an execution delay of 0.55~0.65 s (issued at
  7.35 s → no white flash, issued at 7.45 s → white flash; that brackets
  it). In daytime 7.35 s was clean, but at night the same timing rode
  right on the 8.0 s wrap-around boundary (±0.05 s of drift decided
  whether it flashed) — **the safe setting is to switch back at 7.30 s**
  (execution then lands at 7.85~7.95 s, safely inside the clip). The
  reference application vulcan-fishtank uses an 8.0 s feeding clip and
  switches back at 7.30 s (0.70 s of lead time).
- `E916 + name + 00` (SetStartIMG): sets the boot-time default image
  **and switches playback to it immediately**; verify by reading back
  with E01F.

## 8. Known pitfalls

- Exclusive serial port (iGameCenterService); the vendor software's
  "clean up" feature deletes img2 and everything after it.
- The screen occasionally hangs (writes are acknowledged but the list
  never updates): unplug it for 10 seconds to recover.
- An E619 query occasionally returns an empty list (after commands were
  sent back to back): just retry.
- A Bluetooth serial port may grab the same COM number (recorded
  upstream).
- `EC13 SetID` rewrites the device ID — only needed in multi-device
  setups; with a single device, do **not** write it.

## 9. Differences between the two generations (LCD2 ↔ LCD3)

| | LCD2 (0C45:9830, first generation) | LCD3 (18D1:D002, second generation) |
|---|---|---|
| Media format | pak (a sequence of JPEGs + length prefix, single frame ≤ 32 KB) | raw H.264 Annex B stream |
| Upload | E31C announce (`00 00|size 3B|sum|01|name`) → blocks | **ModeUpload** (`00|size 4B|sum|language|name`) → blocks |
| E51A | takes effect directly | must be registered with ModeUpload first |
| E619 push | no reply | acknowledged (1 frame) |
| Space | ~61 MB; only the first 4 bytes of the EA15 reply are parsed | ~87 MB; EA15 = free + total, 4 bytes each |
| Throughput | locked at 115200 (~11 KB/s; 29 MB ≈ 43 minutes) | ~50-70 KB/s, independent of the baud rate — a matter of seconds |

## 10. Sources and acknowledgements

- This generation's protocol (LCD3/18D1:D002): interoperability reverse
  engineering of the vendor software iGame Center 2.0.0.84 plus tests on
  real hardware (2026-11-30); implementation in this repository under
  `src/vulcan_lcd/`.
- The body of the first-generation (0C45:9830) protocol:
  [ChangLe2002/vulcan-lcd-uploader](https://github.com/ChangLe2002/vulcan-lcd-uploader)
  (`docs/PROTOCOL.md`, MIT; its factual parameters come from whgjjim's
  public reverse-engineering article《iGame七彩虹Vulcan火神小屏幕通信协议》,
  CSDN, 2025-06, CC BY-SA 4.0).
- Serial-port phenomena, VID:PID:
  [zhehaosun717/igame-vulcan-lcd-tool](https://github.com/zhehaosun717/igame-vulcan-lcd-tool) (MIT).
- The telemetry push channel (old E01F format, LCD1/2 family):
  [wiselike/LCD](https://github.com/wiselike/LCD) (Apache-2.0).

> If you share or republish this document, please credit the sources
> above. You are welcome to quote the measured data (hex samples of the
> replies) directly.
