# 假屏幕的假设清单：替真机"猜"了的行为

> 命令帧与真实抓包逐字节一致，这部分有硬证据。
> 但假屏幕（`src/vulcan_lcd/fake.py`）是设备端的模拟器，它必须
> 对一些抓包里看不到的行为做出选择。这里逐条列出"猜了什么、为什么这么猜"，
> 真机联调时逐条核实，猜错了改哪边一目了然。

## 列表

| # | 假设 | 假屏幕里的做法 | 核实方法 |
|---|---|---|---|
| 1 | 心跳停止后多久退回默认动画 | 超过 **1.5 秒** 没收到 E51A 就切回默认动画（官方心跳是 1 秒一次，给了 0.5 秒容差） | 停发心跳后掐表看屏幕几秒后变回官方动画 |
| 2 | 播放一个不存在的文件名会怎样 | 静默忽略，继续播当前的 | 发一条乱码文件名的 E51A，看屏幕有无反应 |
| 3 | 上传后推清单（E619 带条目）到底提交了什么 | 假屏幕**只记录不生效**：推送的条目不改变它自己登记的文件表 | 传完文件后推一条带假文件名的清单，再查询，看真机信不信 |
| 4 | E51A / E718 / E619推送 有没有应答 | 假设都**没有**应答，只有 EA15、E31C、E619查询 会回话 | 真机上传时用串口监听看有没有多出来的回复帧 |
| 5 | 推清单（E619 带条目）会不会顺带切换显示 | 假设**不会**，显示只听 E51A 的 | 推一条把 img1 排第一的清单，看屏幕是否切到 img1 |
| 6 | EA15 应答的后 4 字节是什么意思 | 不猜，原样保留（抓包值 `1E 3D C0 00`），解析时只取前 4 字节当剩余空间 | 装满/删空屏幕文件后再查空间，看这 4 字节变不变 |

## 一句话总结

协议的"怎么说"（帧格式、命令字节）有抓包铁证，逐字节对拍通过；
上表是"设备怎么想"，全是合理猜测。想亲手核实的话，参考应用
[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank)
里的 `tools/verify_hardware.py` 把上表六条连同三个实测项（切换延迟、
播完行为、中途再切）排成一次约 10 分钟的引导式流程，观察记录直接
落盘成 `verify-report-*.txt`。

## 核实进展（二代固件，18D1:D002 批次）

**2026-11-29 首轮：**

- 假设 3（推清单不生效）：**成立**（ghost.pak 未登记、显示不变）。
- 假设 4（E51A/E718 无应答）：E51A/E718 确实静默 ✓；但 E619 推清单
  **有应答**（1 帧 11 字节）——与假设不符，记录在案。
- 假设 6（EA15 尾 4 字节）：拿到两个数据点，两次均 `05 6f 00 00`，
  前 4 字节随剩余空间变化；继续攒样本。
- 假设 1/2/5 及三个实测项（切换延迟/播完行为/中途再切）：**在此批次
  无从测起**——E51A 完全失效（机器验证：当前播放文件纹丝不动），
  pak 素材无法切换显示。切换机制本身成为新的待解问题。
  （后来查明：二代屏的文件要先"模式注册"，见
  [PROTOCOL_LCD5A.md](PROTOCOL_LCD5A.md) §4。）

**后来的结论（详见 [PROTOCOL_LCD5A.md](PROTOCOL_LCD5A.md)）：**

| # | 结论 |
|---|---|
| 1 | 两代真机都是"静默约十几秒"才退回默认动画（§7）。假屏幕的 1.5 秒是故意从严，没有改 |
| 2 | 二代屏对没登记过的文件名静默忽略（§4） |
| 3 | 成立：推送不登记文件，假条目不会被采纳（§5） |
| 4 | E51A / E718 确实没有应答；E619 推送在一代没有应答，在二代回 1 帧（§9） |
| 5 | 还没有单独验证过 |
| 6 | 二代屏这 4 个字节就是总容量（§9） |

---

## English

# Fake-screen assumption list: behaviour "guessed" on the real device's behalf

> The command frames match real packet captures byte for byte; that part
> rests on hard evidence. But the fake screen (`src/vulcan_lcd/fake.py`)
> is a simulator of the device side, and it has to make choices about
> behaviours that captures cannot show. This document lists, item by
> item, what was guessed and why. When real hardware is available, verify
> the items one by one — if a guess was wrong, it will be obvious which
> side needs fixing.

## The list

| # | Assumption | What the fake screen does | How to verify |
|---|---|---|---|
| 1 | How long after the heartbeat stops does it fall back to the default animation | If no E51A arrives for more than **1.5 seconds**, it switches back to the default animation (the vendor heartbeat fires once per second, so this leaves a 0.5 s tolerance) | Stop sending the heartbeat and time how many seconds pass before the screen returns to the vendor animation |
| 2 | What happens when you play a file name that does not exist | Ignored silently; the current file keeps playing | Send an E51A with a garbage file name and see whether the screen reacts |
| 3 | What exactly does the post-upload list push (E619 with entries) commit | The fake screen **records it but does not act on it**: pushed entries do not change its own registered file table | After uploading a file, push a list containing a bogus file name, then query and see whether the real device accepts it |
| 4 | Do E51A / E718 / an E619 push get a reply | All assumed to have **no** reply; only EA15, E31C and the E619 query answer back | Watch the serial port during a real upload to see whether any extra reply frames appear |
| 5 | Does the list push (E619 with entries) also switch what is displayed | Assumed **no**; what is displayed only obeys E51A | Push a list that puts img1 first and see whether the screen switches to img1 |
| 6 | What do the last 4 bytes of the EA15 reply mean | Not guessed; kept as-is (capture value `1E 3D C0 00`), and the parser only takes the first 4 bytes as free space | Fill the screen with files / delete them all, query the space again, and see whether these 4 bytes change |

## In one sentence

The protocol's "how to speak" (frame format, command bytes) has iron-clad
capture evidence and passed byte-for-byte comparison; the table above is
about "how the device thinks", and all of it is reasonable guessing. To
verify it yourself, `tools/verify_hardware.py` in the reference
application
[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank)
walks through the six table entries plus three measured items (switch
delay, end-of-clip behaviour, switching mid-play) in a guided session of
about 10 minutes, and writes the observations straight to disk as
`verify-report-*.txt`.

## Verification progress (second-generation firmware, 18D1:D002 batch)

**2026-11-29, first round:**

- Assumption 3 (a list push has no effect): **held up** (ghost.pak was
  not registered, the display did not change).
- Assumption 4 (no reply for E51A/E718): E51A/E718 were indeed silent ✓;
  but the E619 list push **does get a reply** (1 frame, 11 bytes) — this
  contradicts the assumption and is on record here.
- Assumption 6 (the last 4 bytes of EA15): two data points so far, both
  `05 6f 00 00`; the first 4 bytes track the free space. Sample
  collection continues.
- Assumptions 1/2/5 and the three measured items (switch delay /
  end-of-clip behaviour / switching mid-play): **nothing to test them on
  in this batch** — E51A was completely ineffective (machine-verified:
  the file reported as currently playing never changed) and pak media
  could not switch the display. The switching mechanism itself became a
  new open question. (Figured out later: on the second-generation screen,
  files must be "mode-registered" first, see
  [PROTOCOL_LCD5A.md](PROTOCOL_LCD5A.md) §4.)

**Later conclusions (details in [PROTOCOL_LCD5A.md](PROTOCOL_LCD5A.md)):**

| # | Conclusion |
|---|---|
| 1 | On real hardware of both generations the screen stays silent for "roughly ten-odd seconds" before falling back to the default animation (§7). The fake screen's 1.5 s is deliberately stricter and has been left as is |
| 2 | The second-generation screen silently ignores file names that were never registered (§4) |
| 3 | Held up: pushing does not register files, and bogus entries are not adopted (§5) |
| 4 | E51A / E718 really have no reply; an E619 push gets no reply on the first generation and 1 frame on the second (§9) |
| 5 | Not verified separately yet |
| 6 | On the second-generation screen these 4 bytes are simply the total capacity (§9) |
