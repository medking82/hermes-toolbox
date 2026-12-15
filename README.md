# Hermes Toolbox · 3.0.0-dev.1

Development branch, not a Marketplace release. The latest published package is still 2.4.0.

![Hermes Toolbox for Hermes Desktop](docs/hero.jpg)

One community plugin for **Hermes Desktop 1.0.4 or later**. All features start off. Only the local default profile is supported.

## Get started

1. In Hermes Market, search for **Hermes Toolbox** and check the listed version. If the catalog has not updated yet, use the [2.4.0 release](https://github.com/medking82/hermes-toolbox/releases/tag/v2.4.0). For a fresh manual install, unpack the `hermes-toolbox` folder into `~/.hermes/plugins/` with `plugin.yaml` directly inside the folder. Do not overwrite a managed installation or run a legacy predictor alongside it.
2. Run `hermes plugins enable hermes-toolbox` and enable the Desktop component in **Manage plugins**. No separate Neo installation is needed.
3. Open a local conversation, then **Settings → Plugins → Hermes Toolbox**. Turn on **Neo · Next prompt** and choose **Preview a local suggestion**. Return to the chat with an empty draft.

## Set up the first turn

![Desktop screenshot: Collaboration controls before the first message](docs/first.png)

Open **Collaboration** beside the composer before sending a message. Select local Neo suggestions, the manual advisor form or delegation guidance. Guidance does not route models or enable new tools. AI suggestions and automatic consultations each require separate consent after the chat exists.

**Auto · Risk guidance** is a separate, off-by-default switch. It checks the current user message locally for a small set of risk keywords. For a recognized short continuation such as “continue”, it checks the most recent non-continuation user message in the last 20 history rows, up to 4,000 characters. This is a heuristic, not a risk assessment: it can miss risks and trigger on harmless text. On a match it adds guidance to divide work with explicit boundaries, review consequential assumptions and verify against the original request. The main model decides whether to use tools, subject to existing permissions; any actual delegation can consume model resources. Risk guidance itself does not dispatch a worker, change a route or enable tools.

Auto also recognizes refactoring, porting and state-machine work. For example, “refactor these two modules” can trigger a reminder, while “write a poem” does not. Explicit requests to work locally take priority. Keyword detection is not a permission boundary.

On a guided turn, Settings shows the latest observed `delegate_task` spawn, model names if reported and tool elapsed time. Background dispatch is not completion: the time shown is for the call, not the background job. The plugin does not follow background workers or infer that their work was adopted.

**Optional dependencies.** Toolbox inspects native tool arguments and results locally. For a full synchronous batch with successful, non-truncated summaries, it adds a random `toolbox_receipt` to the model-facing result. To declare a dependency, start the next task’s context with `[toolbox-after:ID]` using that receipt, followed by the evidence you checked locally. The pre-tool hook rejects invalid or stale declarations. Unmarked tasks are unaffected. No receipt proves correctness: inspect the underlying evidence before relying on it. This is a workflow check, not a sandbox. If hooks are unavailable or another plugin replaces the result first, keep dependent work local.

The plugin keeps status, model names, elapsed time, call identifiers and up to 16 receipts for the current guided turn in memory. It does not retain task text or summaries in this record. Changing either guidance switch clears the record. Hermes itself may retain tool messages and receipt IDs in normal session history.

When you send with draft settings, the main model may see a random, single-use identifier. The plugin stores only its hash, creation time and selected switches in `handoff.sqlite3` in the profile's plugin data directory. The identifier expires after two minutes. The plugin deletes the record on use and clears expired records at the next handoff; unused records may remain on disk until then. A fresh chat starts with all switches off. The handoff cannot enable AI predictions or recent dialogue sharing.

## Development controls

All of the following are off by default. Select a local chat before using Settings → Plugins → Hermes Toolbox.

- **Adaptive worker limit** restricts `delegate_task` starts and continuations. The initial ceiling is zero for simple tasks, two for a recognized refactor and four for high-risk keywords. A successful patch/write or two consecutive reported errors raises the ceiling to at least two, except on restricted turns. A lower fixed limit always wins. Missing adaptive turn state blocks admission. The limit is not permission to delegate.
- **Check consecutive failures** needs both the advisor and auto-consult switches. Two consecutive failures with a structured result can trigger the same external advisor, using only a fixed category and checklist, not the tool name, arguments or output. It shares the single automatic consultation attempt per turn. A fixed suggestion may be added to the second result. Requests may cost money. **Reuse checklist choice** reuses only the last predefined check for the same session, category and preset for up to five minutes; no free text or account identifier is cached. Turn it off to clear local reuse. This does not measure provider cache hits.
- **Check parallel write scopes** rejects an entire multi-task call unless each context declares `[writes:src/ui,tests/ui]` or `[writes:-]` for read-only work, after any dependency marker and before the verification text. Use simple relative paths. Identical and nested paths conflict. The check compares declarations within one call, not actual writes, symlinks, concurrent batches or background activity. Serialize uncertain work.

### Optional native role backend

Use only on a profile where you authorize role selection. In Hermes, set `delegation.backends.hermes-toolbox.research`, `.implement`, `.analyze` and `.review` (each under the same backend prefix) to exact, provider-compatible model IDs or `inherit`. Select `hermes-toolbox` as the delegation backend for a new session; switch back to `default` before removal. These model mappings are profile settings, not chat switches. An absent or invalid role mapping refuses that task. Do not combine with explicit global delegation model, provider, endpoint, request or fallback overrides.

The main agent still decides whether to call `delegate_task`. Each task must specify `toolbox_role`. Hermes starts the children and manages their permissions. The backend supplies a model ID on the inherited provider with no alternate fallback list. Selecting another model can incur costs. A returned role is a task label, not evidence of which account was billed. With guidance on, synchronous complete batches record recent role labels; implementation results carry an independent verification reminder. No second worker is automatically launched by that reminder.

This plugin does not implement account-bound subscription advisors, account quota checks, model compression or inline ghost text. It is not a drop-in replacement for installations that rely on those features.

## Try a follow-up

![Think Ahead with Neo. Click a suggestion to fill your draft.](docs/02-neo.jpg)

After a reply, local rules look for a failure, an unverified claim, a choice or a pending check. Click the suggestion to fill an empty draft. Edit it before sending or dismiss it with ×. Toolbox never sends the message for you.

On Desktop 1.0.4 the suggestion sits above the focused docked composer. Typing hides it so native history completion can take over. Clearing the draft can bring the same suggestion back without another model request. It stays hidden while you scroll up or float the composer. Local rules look for unresolved testing, platform and review steps near the end of a reply. They can stay silent after a successful fix. This is an empty-draft suggestion, not inline completion as you type.

Open **Settings → Plugins → Hermes Toolbox → System check** to compare the Desktop plugin and backend versions, see the reported Hermes version and check for the input activity API. An explicit enable decision for the legacy Neo plugin triggers a warning. This is not an inventory of running plugins or a test of model access or compression.

**Desktop screenshot:** The preview uses a fixed example, not a live AI response.

![English preview above the composer: How can I reproduce the failure?](docs/strip.png)

## Check a claim

![A Second Opinion. Ask a question. Share the evidence.](docs/03-advisor.jpg)

Enable **Independent advisor** and enter a neutral question and observations. For example:

> **Question:** What would distinguish a cache issue from a missing file?
>
> **Observations:** A fresh profile loads the page. An existing profile receives a 404 for an older script name.

Click **Ask advisor** to send those two fields to the selected auxiliary model. It does not receive the full transcript. Avoid sensitive information.

**Ask A and B separately** sends the same question and evidence to both presets in sequence. The second request does not include the first answer. Review each answer separately. Either call may fail or incur charges. Presets can resolve to the same model. Toolbox does not send these replies to the main chat.

### Conditional auto-consult

In Hermes auxiliary model settings, configure **Toolbox · Advisor** (`toolbox_advisor`) and **Toolbox · Advisor B** (`toolbox_advisor_alt`). Select a preset per chat under **Independent advisor**. Single requests and automatic checks use that preset. Switching presets or disabling the advisor clears automatic consent. Editing the underlying Hermes model assignment does not reset the switch. Check your provider and billing settings first.

Turn on **Conditional auto-consult** separately from local Auto guidance. On a matching Desktop turn, Toolbox sends a fixed checklist and a broad category, not your message, history or tool results. The advisor selects one check: recovery, permissions, invariants, concurrency or evidence. Only the corresponding fixed suggestion goes to the main model. It is not an authorization, a worker dispatch or a review of your actual files. Unrecognized answers and failures add nothing.

Classification uses current-message keywords and can miss restrictions. Short continuations do not inherit consultation. For private work, leave this off. A request can incur charges and add latency even if another plugin later blocks the turn. To suppress repeats, the plugin stores a hash of the session and turn IDs and a timestamp in the local handoff database. Entries older than 24 hours are pruned on the next consultation.

## Choose features independently

![Your Tools, Your Choice. Turn on only what you need.](docs/04-choice.jpg)

- **Delegation guidance** adds a short instruction to the current turn. It does not enable tools or select a worker model.
- **Input diagnostics** measures the time from an input event to the next animation callback in the plugin's own test field, not the chat composer. No text is recorded. Closing the panel discards samples.

**Desktop screenshot:** Neo and the advisor are on, while AI suggestions are off.

![English settings with independent controls](docs/toolbox.png)

## Integrated controls in 2.4.0

In **Settings → Plugins → Hermes Toolbox**, select an existing local chat. These controls are independent and opt-in.

- **Pair roles** changes the two manual prompts: A investigates missing evidence, B looks for counterexamples. Neither gets tools or the other answer. This does not set native worker models.
- **Worker slots per turn** limits new `delegate_task` jobs and continuations seen by the pre-tool hook. Zero blocks them. A batch reserves all its slots or none. Attempts that later fail still count. List, stop and steer stay available. Reservations are not completed jobs or a spending limit. Other tools, sessions and calls outside this hook are not covered. The local database stores a session/turn digest, count and time; records expire after 24 hours and are pruned on the next budget check.
- **Local handoff notes** extracts short passages from up to four new question/reply pairs, favoring pending work. Click **View notes** to inspect and manually copy the result. Counts are characters, not tokens. Each excerpt expires after five minutes in plugin memory. Notes can omit constraints or include sensitive text. They are not automatically inserted, sent to a model or used to replace chat history. The existing Hermes compression engine stays in control.
- **Ghost preview field** under Neo adds a read-only field above the composer, not inside the native editor. Focus the preview and press Tab to fill an empty draft, or Esc to dismiss. The normal suggestion button remains the default. Nothing is submitted automatically.

## What stays local?

![Local by Default. AI suggestions are opt-in.](docs/05-local.jpg)

The pre- and post-call hooks receive turn data. Neo reads the completed assistant reply and checks whether the focused draft is empty through the composer SDK. It never forwards the draft.

**Optional AI suggestions** automatically send a filtered excerpt of the completed reply to the Hermes auxiliary model (`toolbox_neo`). This can incur charges. Suggestions can be short requests as well as questions. If the model responds `NONE`, Neo stays quiet. A service failure may fall back to local rules. Review every draft before sending it.

**Last four turns** is a separate opt-in, off by default. Starting next turn, Neo can also send excerpts of your submitted messages and the corresponding replies from this chat. It does not backfill earlier turns or read tool messages for this feature. The total excerpt budget is 512, 1024 or 2048 characters. Filtering cannot guarantee removal of sensitive data. Leave AI off for sensitive chats. Each pair expires from plugin memory after five minutes. Disabling AI or Neo clears the buffer and resets this permission. Same-turn suggestion reuse is a separate setting.

Each suggestion identifies its source: **Local**, **AI**, **Local fallback** or **Preview**. A fallback means the model was unavailable or an excerpt or result was filtered. It is not a model prediction.

Open **Suggestion activity** under Neo to see this chat’s insertions, dismissals and paused categories. Inserting a draft does not mean you sent it. Previews do not count. Two dismissals of the same kind pause it; an insertion resets the streak. **Reset feedback and resume** clears the counters and resumes paused categories on future replies without changing model or privacy settings. These counters live in Desktop memory only, for up to 64 chats. They are cleared when Neo is disabled for this chat or the plugin reloads. Hiding suggestions does not prevent AI requests.

Both model features use Hermes auxiliary routing. The configured provider may be external, may charge for requests and need not use the main subscription. Turning a switch off cannot recall an already dispatched request. Toolbox makes no direct HTTP calls and has no telemetry, external file reads, shell commands, credential access, persistent services, self-updater, core patches or private DOM adapter. It does not replace your compression engine or model router.

## Language and preferences

![Speak Your Language. Five interface languages.](docs/06-languages.jpg)

Follow the system language or choose English, Simplified Chinese, Traditional Chinese, Japanese or Korean. Language is a Desktop preference. Conversation preferences use hashed session keys in plugin state.

To uninstall, switch off the Desktop component, run `hermes plugins disable hermes-toolbox`, then `hermes plugins remove hermes-toolbox`. Turning off the UI alone does not disable backend hooks.

*The blue toolbox illustrations are AI-generated concept art. The Desktop screenshots show the actual plugin in an isolated test environment.*
