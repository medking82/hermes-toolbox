# Hermes Toolbox 5.4

回到自用版 direct-team 1.0.2 的设计：**给主模型加能力，由主模型决定何时用**，Toolbox 不替它判断、不限制它。

## 同订阅协作（核心）

每个对话两个开关，默认关闭：**MoA 顾问**、**智能委派**。每个开关另有“此智能体默认开启”：没有单独设置过的对话（含群聊成员会话、看板任务）按它取值；任一默认开启时，工具在重启后改注册到独立工具集 `subscription_team`，所有平台可用，否则只在 Desktop。关闭时不往对话加任何内容。打开后主模型多一个工具 `subscription_team`，简单的事仍自己做，需要时按角色调用：

| 角色 | Codex | Claude | 用途 |
| --- | --- | --- | --- |
| advise | 上一级（Terra→Sol→Astra，Astra→新上下文 Astra） | 上一级（Haiku→Sonnet→Opus→Mythos/Fable） | 卡住、证据冲突、难取舍时的第二意见，不带工具 |
| research | Terra | Haiku | 检索、查找 |
| implement | Terra | Sonnet | 有边界的修改 |
| analyze | Sol | Sonnet | 诊断、移植、重构分析 |
| review | 主模型 | 主模型 | 独立验收复杂改动 |

- 每次调用都从**当前账号的实时目录**选该系列最新的合格版本；Codex 支持时用 Fast。上一级不可用就停止，不越级。
- **只用主请求同一个订阅账号**：不换账号、不转付费 API、不回退。直连 Codex 先查额度；直连 Claude 要求订阅登录且额外用量已关。
- 支持直连 Codex / Claude，以及本机 Magpie 的 `codex/*`、`claude/*`、`agy-cli/*`、`group/athena`、`group/themis`。
- 执行复用 Hermes 官方组件：顾问用 MoA 的参考提示词与辅助请求通道；路由先经 Advanced Delegation 的 model_map 校验；子代理用官方 `delegate_task`，保留其工具范围与审批。
- 失败时返回原因给主模型并记在面板，不重试、不换路由。面板显示本对话每个角色实际解析到的模型（来自账号的实时模型目录）和最近一次调用。

## 其他

- **下一句建议**：回复结束后在输入框下方给一句后续建议，点击填入，不自动发送。Hermes 自带的下一句建议（`display.prompt_suggestions`）开着时，Toolbox 不再重复给。默认本地规则；可开 AI 生成（辅助模型 `Toolbox · Next prompt`）。
- **任务指引**（可选，默认关闭）：调试、改代码、高风险、大任务时附一句做法提示；连续失败、改文件后给一次性提醒。只给做法，不限制工具、权限或回答长度。
- **官方功能面板**：官方 MoA 预设与“本条用 MoA”（插入 `/moa `）、`delegation.backend` 切换（新会话生效，不打断当前提示缓存）、压缩引擎 / 预压缩 / 压缩模型 / 提示缓存 TTL，宿主提供时显示预压缩复用率。
- **压缩用同订阅便宜模型**：压缩由官方 `ContextCompressor` 负责（预压缩、原地压缩、手动压缩都保留）。Toolbox 每轮给该会话的压缩器设 `summary_model`：Claude → Haiku，Codex → Terra（账号目录支持时用 Fast/priority 档，预压缩与手动压缩都生效），AGY → Helium，Magpie → 同前缀对应模型；请求仍走主请求的同一 provider、地址和 key。目录在后台读取并缓存 30 分钟，首轮不阻塞（下一轮生效）。用户在 `auxiliary.compression.model` 指定了模型、或官方已回退主模型时不覆盖。面板显示本对话的压缩模型。官方 1.0.7 的手动 `/compress` 会直接复用已准备好的预压缩摘要（`/compress here N`、带主题或溢出抢救时才重新生成）。
- **不再提供上下文引擎**：5.0 的 `compact.py` 在 Hermes 1.0.7 下会接管压缩且从不生成摘要，已删除。`context.engine` 请设为 `compressor`；残留的 `hermes-toolbox` 也会自动回退官方压缩器，面板会提示。

## 缓存

协作提示是固定文本，只在开关打开时追加在用户消息末尾，并且每段对话只说一次：对话记录里已经有同一句时不再追加，开关变化或压缩把它带走后才重说；工具始终注册，开关不改变工具表，不打断提示缓存。

## 测试

```sh
cd tests && PYTHONPATH=~/.hermes/hermes-agent python3 -m unittest test_team test_toolbox
node tests/desktop.unit.mjs   # 需要 ~/.hermes/hermes-agent/apps/desktop 的 node_modules
```
