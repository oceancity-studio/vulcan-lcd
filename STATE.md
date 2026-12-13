# vulcan-lcd · 状态入口

> 每个会话开工先读这个文件恢复状态；收工前更新它。

## 项目是什么

七彩虹 iGame 火神显卡（RTX 50 系）LCD 智屏的非官方 Python 驱动。前身是
vulcan-fishtank 游戏仓库里的 `igame_lcd` 包，2026-12-12 独立成库并改名。

## 当前状态

- **v0.1.0 已推送 GitHub，PyPI 未发（2026-12-13）**：79 个测试
  全绿（帧 17、命令 21、假屏幕 20、客户端流程 12、示例 9；2026-12-13
  复跑确认）；CI 的五步在本机走通（锁文件检查、安装、测试、打包、
  对打包结果再跑一遍测试）。GitHub 公开仓
  `oceancity-studio/vulcan-lcd` 已完成首次推送（2026-12-13）。

## 下一步

- **对外发布**（每一步都要用户点头）：配 PyPI Trusted Publisher → 打
  `v0.1.0` 标签发到 PyPI → 干净环境里验证 `pip install vulcan-lcd`。
- 发布后：README 加徽章；CHANGELOG 里 0.1.0 补上日期。

## 待决事项

- `protocol-notes.md`（前身项目的协议开发日志）暂未公开，去向等用户定：
  留私有 / 放这里 / 放游戏仓库。
- LICENSE 的版权署名暂写 "OceanCity Studio"，等用户确认。

## 已确认的关键事实

- 协议细节以 `docs/PROTOCOL_LCD5A.md` 为准。
- 假屏幕对真机的假设与核实情况见 `docs/fake-screen-assumptions.md`。
- E21D PlayOp 的操作码语义仍未摸清。
