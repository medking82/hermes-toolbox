# Hermes Toolbox 5.7.0

Choose an advisor and four worker models in Hermes Desktop. Select each provider and model in **Models → Auxiliary models**, then confirm it in **Toolbox → Role models**. Turn on the features you want in a chat. For workers, select the **Subscription team** delegation backend and start a new chat. A Codex account is optional.

**Before enabling a role**, check who will receive the question or subtask. Providers can charge you. Hermes may retry a failed advisor call on a fallback or the main model, including a cloud model when you picked a local advisor. Toolbox discards an answer from a different route, but the request may already have left the machine. Review the host's retry policy before sharing private data.

## 首次使用

在 Hermes Market 安装并启用 `hermes-toolbox`。请核对版本号。Market 随上游目录更新，GitHub 发布后可能仍显示旧版本。插件要求 Hermes 1.0.7 或以上，5.7.0 在 Hermes 1.0.8 上验证。

1. 在 **设置 → 模型 → 辅助模型** 找到 `Toolbox · Advisor` 或需要的委派角色。核对当前智能体，为每个角色明确选择服务商和模型。可以用已在 Hermes 配置的 Claude、Codex、其他兼容服务或本地模型。委派使用服务商的凭据，请先在 Hermes 配好该服务商。
2. 返回 **Hermes Toolbox → 角色模型**，刷新并核对服务商和模型，点该行的 **使用所选**。每个智能体单独保存选择。改动或删除已确认的角色配置后，该角色暂停，重新确认即可。**恢复自动** 只解除绑定，保留 Hermes 中的选项。
3. 对话中按需开启 **单模型顾问** 或 **智能委派**。新安装时两项均关闭。要用分角色委派，还需在 **委派后端** 选 **Subscription team**，再开新对话。现有会话沿用原工具和后端。
4. **此智能体默认开启** 会影响没有独立开关的会话。重新加载插件后，工具可用于 Desktop 以外的平台，包括群聊和看板任务。升级会保留已保存的偏好。

![角色模型设置示例](docs/role-models.jpg)

图中顾问已选 Ollama，检索角色在 Hermes 选好了 Claude，还待确认。两张预览均使用示例数据。

| 用途 | Hermes 辅助模型 | 调用方式 |
| --- | --- | --- |
| 顾问 | Toolbox · Advisor | 主模型用 `subscription_team` 提交问题和可选上下文，获得一份无工具的独立意见 |
| 检索 | Toolbox · Research | `delegate_task` 子任务带 `team_role: research` |
| 实现 | Toolbox · Implement | `team_role: implement` |
| 分析 | Toolbox · Analyze | `team_role: analyze` |
| 复核 | Toolbox · Review | `team_role: review` |

## 授权与升级

- **手动指定**使用 Hermes 的辅助模型配置和委派接口。只在选用需要登录的服务时才需要相应账号。请避免给自定义端点取 `auto`、`main`、`moa`、`codex` 等 Hermes 保留名称。
- **自动选择**适用于支持的直连 Codex 和本机 Magpie 路由。自动顾问需要 `llm.model_override`，直连 Codex 还需要 `llm.provider_override`。这两项授权允许插件指定其他模型或服务商。请在 Hermes 中审阅权限。缺少授权时，自动顾问暂停，仍可手动选模或使用其他已启用的功能。
- 升级或重装后，旧开关可能还在，授权需要重新核对。以下命令以 `default` 为例。第一条查看权限，第二条在交互式终端重新进入启用和授权流程。由用户决定是否同意。

```sh
hermes -p default plugins capabilities hermes-toolbox
hermes -p default plugins enable hermes-toolbox
```

直连 Codex 的模型列表通过 Hermes 的 `credentialed_provider_request` 读取，按智能体缓存。清单中的 `requires_auth: [openai-codex]` 用于这个接口。直连 Codex 角色在调用前通过 Hermes 只读检查额度，额度未知或用尽会暂停调用。Toolbox 不读取登录文件，不更改订阅账号池。

## Hermes 原生功能与缓存

![Hermes 原生功能设置示例](docs/hermes-settings.jpg)

- **[多模型 MoA](https://hermesagent.com/docs/user-guide/features/mixture-of-agents)** 的按钮只把 `/moa ` 放进草稿。发送后由 Hermes 调用预设的参考模型和汇总模型，下一轮回到原模型。该轮暂停单模型顾问，避免重复咨询。
- **[委派](https://hermesagent.com/docs/user-guide/features/delegation)** 使用 Hermes 的 `DelegationProvider` 和 `delegate_task`。Toolbox 为标记了角色的子任务选路，Hermes 管理权限、执行、并发和结果回传。未指定角色的任务沿用原路由。后台任务编号表示任务已派发，完成结果随后送回原会话。
- **[预压缩、压缩与缓存](https://hermesagent.com/docs/developer-guide/context-compression-and-caching)** 由 Hermes 负责。面板读取 `context.engine`、`compression.prepare_ahead`、`auxiliary.compression` 和提示缓存策略。开启预压缩只代表配置允许，运行时机由 Hermes 决定。压缩次数和会话缓存命中率来自 Hermes，缺数据时显示“未上报”。
- 插件不改系统提示、压缩模型或缓存时长。角色选择和聊天开关不改当前工具定义。固定指引随用户消息追加，历史中仍有相同指引时跳过，压缩移除后按需补回。命中率还取决于服务商、模型、账号、前缀和间隔。

## 数据、费用与限制

- 顾问会收到经过敏感信息过滤的问题和所附上下文。委派模型会收到子任务及 Hermes 提供的上下文，能在 Hermes 允许的范围内使用工具。各提供方可能消耗额度或收费。过滤无法保证清除所有敏感信息。
- **本地顾问也可能触发云端请求。** 顾问遇到限流等错误时，Hermes 可能将内容发往备用模型或主模型重试。Toolbox 会丢弃与指定路由不符的回答，无法撤销已经发出的请求。需要严格本地处理时，请先核对 Hermes 的回退策略和网络限制。
- **下一句建议**默认用本地规则，点选只填入草稿。可选 AI 模式会把过滤后的消息和回答末尾片段交给 `Toolbox · Next prompt` 的模型。Hermes 自带建议已启用时，Toolbox 跳过生成。同一轮的多个窗口共用一次请求。
- **Jev 辅助判断**默认关闭。开启后将过滤、截短的消息送往本机 Magpie 的 `typesafe/jev-preview`。在插件设置填写 TypeSafe 密钥后改为直连 `api.typesafe.ai` 的 `jev-preview`。密钥由 Hermes 的智能体配置管理。**任务指引**默认关闭，开启后可向用户消息和工具结果添加提示。
- 协作依赖进程内的当前会话，`plugins.isolation: host` 模式无法使用。网关自动续跑的带角色子任务会被拒绝。嵌套委派按智能体默认设置判断。
- 插件运行时不启动维护脚本。`scripts/sync.sh` 是维护者手动或提交钩子使用的发布脚本，可推送 GitHub 和同步未托管的开发副本。Market 和 Git 安装由各自的更新机制管理。

## 本地验证

使用 Hermes 项目选中的 Python 环境和 Desktop 的 Node.js 依赖。按实际安装位置调整 `PYTHONPATH`。

```sh
(cd tests && PYTHONPATH="$HOME/.hermes/hermes-agent" python3 -m unittest test_team test_toolbox)
node tests/desktop.unit.mjs
hermes plugins validate .
```
