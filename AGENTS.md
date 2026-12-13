# vulcan-lcd · 代理工作约定

七彩虹 iGame 火神显卡（RTX 50 系）LCD 智屏（内部型号 LCD5A）的非官方
Python 驱动。配套的示例应用是
[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank)。

## 工作约定

- **说大白话**：和用户沟通、更新项目文档一律用大白话，不堆术语。
- **先方案后代码**：任何功能或重构，先讲清楚打算怎么改，得到明确同意
  再动手。
- **协议是测出来的**：改线上字节的任何改动，必须说明在哪块屏、哪个
  固件版本上实测过。测试里钉死的字节期望值，没在真机上量过不许改。
- **库只做库的事**：这里只管传文件、发命令。播放列表、定时、游戏逻辑
  属于用它的应用。
- **永远不加七彩虹的程序文件、反编译结果或固件**。
- **测试不插屏**：`uv run pytest` 全部跑在假屏幕上，必须随时全绿。
- **双语 README**：改了对外行为，中文和英文两半都要改（英文从
  `## English` 开始）。
- **全文档双语（2026-12-13 组织规范）**：所有对外文档都用「中文在前
  + `## English` 段」双语形式，不能只有中文；改内容时两半同步改
  （`STATE.md` 内部工作日志豁免）。
- commit message 用英文、Conventional Commits；代码注释用英文。
- **状态入口**：每个会话开工先读 `STATE.md`，收工前更新它。

## 文档地图

| 文档 | 内容 | 何时读 |
|---|---|---|
| `STATE.md` | 当前状态、下一步、待决事项 | **每个会话开工先读，收工前更新** |
| `README.md` | 给使用者的说明（中英双语） | 改对外行为、接口或安装方式时 |
| `docs/PROTOCOL_LCD5A.md` | 协议全指令集（中文正本） | 碰任何线上字节之前 |
| `docs/fake-screen-assumptions.md` | 假屏幕哪些行为是猜的、哪些核实过 | 改假屏幕、核对真机行为时 |
| `CONTRIBUTING.md` | 开发流程、规矩、发版步骤 | 提交 PR 或发版前 |
| `SECURITY.md` | 什么算安全问题、怎么私下报告 | 收到疑似会伤设备的报告时 |
| `CHANGELOG.md` | 每个版本的改动 | 发版前 |

跨仓库依赖：`vulcan-fishtank`（游戏）通过 PyPI 依赖本库。本库改了对外
接口，要同步到那边。

## 发布

打 `v<版本号>` 标签即自动发布到 PyPI 并建 GitHub Release，步骤见
`CONTRIBUTING.md`。

---

## English

# vulcan-lcd · Agent working agreements

An unofficial Python driver for the LCD smart screen (internal model
LCD5A) on the side of Colorful iGame Vulcan GPUs (RTX 50 series). The
companion sample application is
[vulcan-fishtank](https://github.com/oceancity-studio/vulcan-fishtank).

## Working agreements

- **Plain language**: communication with the user and updates to project
  documents are always written in plain, everyday language, without
  piling up jargon.
- **Plan before code**: for any feature or refactor, first explain how
  you intend to change things, and start only after explicit agreement.
- **The protocol is measured**: any change that touches bytes on the wire
  must state on which screen and which firmware version it was verified.
  Pinned byte expectations in tests must not be changed unless they were
  measured on real hardware.
- **The library only does library things**: this repository handles file
  transfer and commands. Playlists, scheduling and game logic belong to
  the applications built on it.
- **Never add Colorful's program files, decompiled output or firmware**.
- **Tests run without hardware**: `uv run pytest` runs entirely against
  the fake screen and must be green at all times.
- **Bilingual README**: whenever externally visible behaviour changes,
  update both the Chinese and the English halves (the English half starts
  at `## English`).
- **The protocol document stays Chinese**: `docs/PROTOCOL_LCD5A.md` is
  the authoritative copy; do not translate it piecemeal.
- Commit messages in English following Conventional Commits; code
  comments in English.
- **State entry point**: read `STATE.md` at the start of every session
  and update it before wrapping up.

## Document map

| Document | Content | When to read |
|---|---|---|
| `STATE.md` | Current state, next steps, open questions | **Read at the start of every session; update before wrapping up** |
| `README.md` | User-facing documentation (Chinese and English) | When externally visible behaviour, APIs or installation steps change |
| `docs/PROTOCOL_LCD5A.md` | Full command set of the protocol (authoritative Chinese copy) | Before touching any bytes on the wire |
| `docs/fake-screen-assumptions.md` | Which fake-screen behaviours are guesses and which are verified | When changing the fake screen or cross-checking real-device behaviour |
| `CONTRIBUTING.md` | Development process, rules, release steps | Before opening a PR or making a release |
| `SECURITY.md` | What counts as a security issue and how to report it privately | When a report arrives that might involve harming devices |
| `CHANGELOG.md` | What changed in each version | Before making a release |

Cross-repo dependency: `vulcan-fishtank` (the game) depends on this
library through PyPI. When this library's public interface changes, sync
the change over there.

## Release

Pushing a `v<version>` tag automatically publishes to PyPI and creates a
GitHub Release; see `CONTRIBUTING.md` for the steps.
