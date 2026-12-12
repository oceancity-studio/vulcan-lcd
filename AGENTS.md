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
- **协议文档保持中文**：`docs/PROTOCOL_LCD5A.md` 是正本，不要零散翻译。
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
