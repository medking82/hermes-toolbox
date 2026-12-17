# Hermes Toolbox 3.4.0 · Linux x64 / macOS arm64 实验性集成补丁

构建候选宿主时还需应用 `integration/team.patch`，将 `integration/toolbox_team.py` 复制到候选宿主的 `agent/toolbox_team.py`。该补丁为直接订阅会话提供独立顾问与原生委派选模。两项默认关闭，仅在当前会话授权后使用，消耗订阅额度。普通 ZIP 不含宿主接口。切换自定义模型或调度策略会撤销两项授权。离线测试入口：在隔离宿主的 Python 环境中执行 `python -m unittest discover -s integration -p test_team.py`。

仅用于停止运行的隔离副本。Linux x64 或 macOS arm64，每包只支持一个版本及匹配的 Desktop 构建：1.0.5 (`e84079c39520fd83a678a41cbeaab2c01dc4c114`) 或 1.0.6 (`bfc3c81caa2837c53baa6930c3c9a458b1c0acc0`)。先回滚旧包再升级。Marketplace 不会安装补丁。

先核对压缩包 SHA-256。只在停止运行的独立副本上执行，不要用 sudo。源码和 workspace 的变更会影响共享它们的所有配置，不能仅靠新建 profile 隔离。安装器不会检测运行中的会话。使用 Python 3.11+ 和 Git，将 SOURCE、WORKSPACE、PROFILE 预设为各自的真实绝对目录，PROFILE 是空测试目录。不需要安装自用插件。

确认 Python 实际加载路径。只有在运行时直接从 SOURCE 导入 Hermes 时，才将下方 `--workspace "${WORKSPACE:?}"` 改成 `--source-runtime`，所有操作保持一致。不要对旧环境或无关 workspace 打补丁。macOS 仅适用于匹配的源码构建，不修改签名应用。

可选的本地 Magpie 分组默认关闭。只在对应进程显式设置 `HERMES_TOOLBOX_FAST_GROUP` 或 `HERMES_TOOLBOX_CLAUDE_GROUP`，值为本机已配置的完整 `group/<id>`。前者仍检查 Codex 成员白名单，后者仍要求回环地址、唯一的 Claude 订阅回执及禁用额外用量。安装器不设置这些变量。

默认拒绝与旧插件共存。仅在停机的测试副本中，先核对要归档的插件目录，再用 `toolbox check --archive-legacy` 和 `toolbox apply --archive-legacy` 替代普通检查与安装。归档包括后端的 same-account-compression、compression-panel、direct-team 和桌面的 compression-panel、direct-team、neo-next-prompt、chat-reading-width、typing-guard。目录原样移到该配置的 `.toolbox-overlay-v1/legacy`，回滚时原路恢复；遇同名冲突则停止。不会迁移授权、编辑配置、启用插件或更改会话数据。Desktop 自行维护的同源副本由 Desktop 在重启时同步和清理。

在解压后的 bundle 目录执行：

```sh
toolbox() { python3 -I -B install.py "$@" --source "${SOURCE:?}" --workspace "${WORKSPACE:?}" --home "${PROFILE:?}"; }
toolbox check && toolbox apply && toolbox verify
```

安装器核对清单、备份原文件并写入插件、宿主和 Desktop 构建。不编辑配置或凭据，不启动服务。保留本包及 PROFILE 下的 .toolbox-overlay-v1。若文件不匹配，停止并核对版本，不要跳过校验。

仅在确认 Hermes 命令指向该隔离副本且 HERMES_HOME 指向 PROFILE 后，使用 `hermes plugins enable hermes-toolbox`，并在 Desktop 插件管理启用界面。不要同时启用旧组件。严格压缩需显式选择 `context.same_account=true`、`context.engine=hermes-toolbox`，按需设置 `compression.enabled=true`、`compression.prepare_ahead=true`、`compression.codex_responses_native=false`。使用 `hermes config set` 逐项设置。证明不足时保留原文。顾问和预测默认保持关闭。离线测试不证明真实订阅计费或性能对等。

预压缩交接仅限同一进程、同一配置和同一会话。恢复时核对保存内容，采用前再次核对生成时的订阅绑定。交接证明只在内存中保留，最多 256 条；保存记录只增加随机标记，不写入账号指纹或凭据。进程重启、证明失效、切换账号或历史不匹配时不复用。未核实当前主请求的账号时保留原文。

回滚：先恢复原配置选择、停用插件并退出隔离副本，再在同一 shell 执行 `toolbox rollback`。核对原文件后才升级 Hermes。遇到未知修改会拒绝覆盖；保留安装包和备份排查。只回滚清单内文件，不删除用户数据或缓存。
