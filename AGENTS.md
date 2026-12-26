# Hermes Toolbox

- 改 `desktop/` 里的界面文件前，先完整读 [DESIGN.md](DESIGN.md)，改完按其中「检查」一节验证。
- 测试命令见 [README.md](README.md) 的「本地验证」。改 `desktop/plugin.js` 至少跑 `node tests/desktop.unit.mjs`，它需要 Hermes Desktop 源码目录里已装好的 `esbuild`、`react`、`react-dom` 和 `jsdom`，目录不在默认位置时用 `DESKTOP_ROOT` 指定。
- `scripts/sync.sh` 在 `feature/toolbox-4.0` 分支上会推送 GitHub、在 `VERSION` 没有对应标签时发布版本，并覆盖未托管的安装副本。它也可能由提交钩子触发。不要把它当测试命令运行。
