# Hermes Toolbox 5.6

回到自用版 direct-team 1.0.2 的设计：**给主模型加能力，由主模型决定何时用**，Toolbox 不替它判断、不限制它。5.6 起所有模型调用都走 Hermes 公开的插件接口，插件本身不读取、不持有、不转发任何凭据，也不改动上下文压缩器。

## 同订阅协作（核心）

每个对话两个开关，默认关闭：**MoA 顾问**、**智能委派**。每个开关另有“此智能体默认开启”：没有单独设置过的对话（含群聊成员会话、看板任务）按它取值；任一默认开启时，工具在重启后改注册到独立工具集 `subscription_team`，所有平台可用，否则只在 Desktop。关闭时不往对话加任何内容。

| 角色 | Codex | Magpie Claude | 怎么调用 |
| --- | --- | --- | --- |
| advise | 上一级（Terra→Sol→Astra，Astra→新上下文 Astra） | 上一级（Haiku→Sonnet→Opus→Mythos/Fable） | 工具 `subscription_team`（一个问题 + 可选上下文） |
| research | Terra | Haiku | `delegate_task` 任务里写 `team_role: research` |
| implement | Terra | Sonnet | `team_role: implement` |
| analyze | Sol | Sonnet | `team_role: analyze` |
| review | 主模型 | 主模型 | `team_role: review` |

- **顾问**：`ctx.llm.complete(model=…)`。Hermes 在本对话当前的 provider 上用它自己的凭据发请求，插件只给模型名；结果若来自别的 provider 就报错，不采用。需要运营方授权：`plugins.entries.hermes-toolbox.llm.allow_model_override: true`。
- **委派**：Toolbox 注册委派后端 `subscription_team`（`delegation.backend: subscription_team`，新对话生效）。它给 `delegate_task` 加一个 `team_role` 参数；带角色的任务路由只含模型名，子代理继承父对话的 provider、地址、凭据和 `/fast` 选择；不带角色的任务走默认路线。面板在后端不是它时会提示并提供切换按钮。
- **模型目录**：Codex 经 `credentialed_provider_request`（`requires_auth: [openai-codex]`）读取，按 profile 缓存 1 小时；每次真正调用前用 Hermes 的 `fetch_account_usage(read_only=True)` 查额度（缓存 90 秒），额度未知或用尽就不调用；Magpie 读 `providers.magpie.models`（仅本机回环地址）。每个角色选该系列最新合格版本，上一级不可用就停止，不越级、不回退、不换账号。
- **不支持的路线**：直连 Claude（Hermes 目前没有给插件读 Claude 模型目录的接口），面板会写明原因；经 Magpie 的 `claude/*`、`group/themis` 照常可用。
- `custom` 路线只有在地址等于 `providers.magpie.base_url` 时才按 Magpie 处理。
- 失败原因返回给主模型并记在面板，不重试、不换路由。
- **限制**：只能在 Hermes 主进程里运行（`plugins.isolation: host` 下拿不到当前对话的 agent，所有协作都会拒绝）；网关自动续跑的带角色子代理会被拒绝；子代理再委派时按 profile 默认开关判断。顾问请求遇到容量错误时，Hermes 可能先回到主模型重试一次，Toolbox 会拒收这个结果，但那次请求已经计费。

## 其他

- **Jev 辅助门控**（可选）：用 Jev（`jev-preview`）判断要不要建议顾问或委派。在 设置 → 插件 → Hermes Toolbox → Agent settings 填 **Jev API key**（`TYPESAFE_API_KEY`，遮蔽保存到 `.env`）就直连 `https://api.typesafe.ai/v1/systemone`；不填则经本机 Magpie 的 `/v1/systemone`，网关密钥 `MAGPIE_API_KEY` 可选。两个密钥都只用 `agent.secret_scope.get_secret` 读取。面板的 Jev 开关下显示当前走哪条路，并有按钮直达输入框。
- **下一句建议**：回复结束后在输入框下方给一句后续建议，点击填入，不自动发送。Hermes 自带的下一句建议（`display.prompt_suggestions`）开着时，Toolbox 不再重复给。默认本地规则；可开 AI 生成（辅助模型 `Toolbox · Next prompt`）。
- **任务指引**（可选，默认关闭）：调试、改代码、高风险、大任务时附一句做法提示；连续失败、改文件后给一次性提醒。只给做法，不限制工具、权限或回答长度。
- **官方功能面板**：官方 MoA 预设与“本条用 MoA”（插入 `/moa `）、`delegation.backend` 切换（新会话生效，不打断当前提示缓存）、压缩引擎 / 预压缩 / 压缩模型 / 提示缓存 TTL。压缩模型由 Hermes 的 `auxiliary.compression` 决定，Toolbox 不再改它。
- **阅读宽度、界面语言**。5.5 的“长 diff 行自动换行”依赖 Desktop 内部标记，已移除。

## 缓存

协作提示是固定文本，只在开关打开时追加在用户消息末尾，并且每段对话只说一次：对话记录里已经有同一句时不再追加，开关变化或压缩把它带走后才重说；工具和委派参数始终注册，开关不改变工具表，不打断提示缓存。

## 测试

```sh
cd tests && PYTHONPATH=~/.hermes/hermes-agent python3 -m unittest test_team test_toolbox
node tests/desktop.unit.mjs   # 需要 ~/.hermes/hermes-agent/apps/desktop 的 node_modules
hermes plugins validate .
```
