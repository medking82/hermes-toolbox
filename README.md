# Hermes Toolbox · 3.4.2

Desktop-wide reading preferences default to the host layout. Optional 640, 768 and 960 px presets set the conversation and composer width variables. Compact diff wrapping targets chat diff rows only, depends on Desktop markup, and leaves virtualized file previews alone. Reset both controls or unload the plugin to restore host styling.

Manual advisor reuse is off by default. When enabled, the last complete result is kept in process memory for five minutes (up to 32 chats per registration). A hit requires the same chat, question, observations, role split, preset selection and consent generation. It returns the previous model label, not a fresh call. If you remap a preset outside Toolbox, turn reuse off before requesting a new opinion.

**Choose one installation.** The standard ZIP and Marketplace plugin do not modify Hermes. Each optional integration bundle includes the same plugin and a reversible patch for one exact Desktop build (Linux x64 or Apple Silicon). See [installation instructions](integration/INSTALL.md). Never install both. Live billing and performance parity remain unverified.

![Hermes Toolbox for Hermes Desktop](docs/hero.jpg)

One community plugin for **Hermes Desktop 1.0.4 or later**. Only the local default profile is supported.

New Desktop chats start with **Smart guidance, Auto depth and local next-prompt suggestions**. No setup is required. The first turn saves these preferences unless you already chose your own. Existing chats are not reset. Smart guidance can suggest splitting complex tasks; it does not authorize delegation. Advisor calls, direct delegation, AI predictions and history sharing remain opt-in. Click the toolbox icon beside the microphone before sending or use **Quick controls** later to adjust depth.

## Review depth

In an existing chat, open **Toolbox → Model collaboration**. Normal adds no review prompts. Deep asks for a check of the assumption that could change the outcome. Rigorous also asks for a counterexample or an independent check and a retest if evidence conflicts. Auto uses local task and risk cues, starts simple requests at Normal, and escalates within the turn on edits or repeated errors.

On non-Normal settings the first successful patch or file write and two consecutive tool failures can each add one local prompt to a structured tool result. The panel reports prompts issued, not proof that the model followed them. The setting applies to the next Desktop turn in this chat. It does not change provider reasoning effort, permissions, model routing or worker limits, and never starts another model by itself. Previously authorized collaboration remains separate under **Models and permissions**.

For supported foreground test commands (simple unittest, pytest, npm/pnpm test, cargo test or go test invocations), the panel distinguishes failure, an edit awaiting a rerun, and a matching zero exit. A rerun that still fails prompts a comparison with the original failure. Rigorous also prompts a boundary check after recovery. Only explicit command arguments and execution context are matched by a per-turn keyed digest. The plugin does not execute commands, inspect test contents or infer task completion from an exit code. Shell chains, missing observations, changing implicit working directories and skipped tests limit what this indicator can establish.

## Compression receipts (3.3 integration)

The last completed compression shows the model requested for a successful summary, not the main chat model. Direct subscriptions show a verified request binding; an account-matched relay result shows a matching receipt. Neither proves billing. A reused summary carries its original proof. No account identifier, prompt, or credential is included in the status response.

The hit rate divides committed reuses by completed compressions (manual and automatic). Failed, cancelled and preview operations do not count. No samples are shown as such, not as 0%. Counts are in memory, scoped to the profile and session, and can reset on eviction or restart. Unknown reasons and unsupported models stay unverified. The standard ZIP alone does not add host telemetry.

## Session activity

Open **Memory and compression** in the current local default-profile chat. With the integration patch, this shows preparation status, measured durations and committed summary reuses when available. Preparing a summary does not count as a compression. To compact manually, use **Context Usage → Compact conversation** in Hermes. A ready summary can be reused only if it still matches. Missing status is not proof that compression is off. Close this section to stop polling.

Expand **Session activity** to see active workers across up to 32 in-memory compression rotations. On 1.0.6, an eligible direct Codex Astra session with a fresh matching account catalog offers session-only reasoning levels. Persistent time is shown only during a turn with a verified deadline. Opening the panel never refreshes the account catalog. The stock plugin shows a patch notice instead.

## Get started

Choose **Standard** for solo work, **Smart** for local complexity prompts, **Deep review** for an extra verification instruction, or **Custom** for individual controls. Modes never grant AI calls or permission to share history. Standard turns off advisors. Existing custom choices are retained. Open **More settings** from a conversation for advanced options.

1. Check the version shown in Marketplace or use the release ZIP `hermes-toolbox-3.4.2.zip`. For a fresh manual install, unpack the `hermes-toolbox` folder into `~/.hermes/plugins/` with `plugin.yaml` directly inside the folder. Do not overwrite a managed installation or run a legacy predictor alongside it.
2. Run `hermes plugins enable hermes-toolbox` and enable the Desktop component in **Manage plugins**. No separate Neo installation is needed.
3. Open a local conversation, then **Settings → Plugins → Hermes Toolbox**. Turn on **Neo · Next prompt**, expand **Suggestion options**, and choose **Preview a local suggestion**. Return to the chat with an empty draft.

## Toolbox beside the composer

**Model collaboration · integrated hosts only.** Direct OpenAI Codex and Anthropic OAuth sessions can opt into two independent controls after the first send. Both default off. Smart MoA asks one tool-free advisor about the current message on a risk match; Always does so on each eligible turn. Restricted, sensitive and continuation messages are skipped. The main model retains execution. Smart delegation prompts for complex work; Always prompts every eligible turn. Neither grants permission, guarantees a spawn or changes the main model. Auto slots leave the host ceiling in place. Numeric slots cap total starts per turn, not simultaneous threads.

Smart routing chooses the latest eligible family in the current account catalog. Codex research and implementation use Terra, analysis uses Sol. Anthropic research uses Haiku, implementation and analysis use Sonnet. Review follows the main model. Advisors move up one tier; Astra asks Astra separately, and Mythos and Fable prefer each other. Follow main pins the exact main ID. Custom accepts `smart`, `main` or a supported exact ID per role. Changing a mapping turns both controls off. Native tasks need one `[role:research]`, `[role:implement]`, `[role:analyze]` or `[role:review]` in context. Conflicting global routes, unknown accounts, missing roles, images and continuation of direct workers are refused. No paid fallback is configured. The current route is checked before dispatch; this does not attest final billing or guarantee that the next main response uses that route. Legacy preset consultations use a separate path.

In a local chat, use **Quick controls** to star shortcuts, drag them or move them with arrows, and choose whether to expand the list. Save, update or duplicate a named preset under **My presets**. The layout is local to this Desktop. Presets carry local guidance and Neo display options, never consent, worker limits or account settings.

**Model collaboration** uses the same per-chat switches as Settings. The two advisor slots use the two existing Hermes auxiliary presets; swapping them turns automatic consultation off. **Session activity** shows compression receipts and workers when supported by the integrated host. The standard plugin cannot supply those host fields.

## Set up the first turn

![Desktop screenshot: Collaboration controls before the first message](docs/first.png)

Open **Toolbox** beside the composer before sending a message. Select local Neo suggestions, the manual advisor form or delegation guidance. Guidance does not route models or enable new tools. AI suggestions and automatic consultations each require separate consent after the chat exists.

**Auto · Risk guidance** is on in Smart mode, independently of review depth. It checks the current user message locally for a small set of risk keywords. For a recognized short continuation such as “continue”, it checks the most recent non-continuation user message in the last 20 history rows, up to 4,000 characters. This is a heuristic, not a risk assessment: it can miss risks and trigger on harmless text. On a match it adds guidance to divide work with explicit boundaries, review consequential assumptions and verify against the original request. The main model decides whether to use tools, subject to existing permissions; any actual delegation can consume model resources. Risk guidance itself does not dispatch a worker, change a route or enable tools.

Auto also recognizes refactoring, porting and state-machine work. For example, “refactor these two modules” can trigger a reminder, while “write a poem” does not. Explicit requests to work locally take priority. Keyword detection is not a permission boundary.

On a guided turn, Settings shows the latest observed `delegate_task` spawn, model names if reported and tool elapsed time. Background dispatch is not completion: the time shown is for the call, not the background job. The plugin does not follow background workers or infer that their work was adopted.

**Optional dependencies.** Toolbox inspects native tool arguments and results locally. For a full synchronous batch with successful, non-truncated summaries, it adds a random `toolbox_receipt` to the model-facing result. To declare a dependency, start the next task’s context with `[toolbox-after:ID]` using that receipt, followed by the evidence you checked locally. The pre-tool hook rejects invalid or stale declarations. Unmarked tasks are unaffected. No receipt proves correctness: inspect the underlying evidence before relying on it. This is a workflow check, not a sandbox. If hooks are unavailable or another plugin replaces the result first, keep dependent work local.

The plugin keeps status, model names, elapsed time, call identifiers and up to 16 receipts for the current guided turn in memory. It does not retain task text or summaries in this record. Changing either guidance switch clears the record. Hermes itself may retain tool messages and receipt IDs in normal session history.

When you customize a draft, the main model may see a random, single-use identifier. The plugin stores only its hash, creation time and selected preferences in `handoff.sqlite3` in the profile's plugin data directory. The identifier expires after two minutes. The plugin deletes the record on use and clears expired records at the next handoff; unused records may remain on disk until then. Untouched drafts need no identifier. The handoff cannot enable AI predictions or recent dialogue sharing.

## Toolbox 3.0 controls

All of the following are off by default. Select a local chat before using Settings → Plugins → Hermes Toolbox.

- **Adaptive worker limit** restricts `delegate_task` starts and continuations. Every turn starts at zero. A successful patch/write or two consecutive reported errors raises the ceiling to two (four for high-risk keywords), except on restricted turns. A lower fixed limit always wins. Missing adaptive turn state blocks admission. The limit is not permission to delegate.
- **Check consecutive failures** needs both the advisor and auto-consult switches. Two consecutive failures with a structured result can trigger the same external advisor, using only a fixed category and checklist, not the tool name, arguments or output. It shares the single automatic consultation attempt per turn. A fixed suggestion may be added to the second result. Requests may cost money. **Reuse checklist choice** reuses only the last predefined check for the same session, category and preset for up to five minutes; no free text or account identifier is cached. Turn it off to clear local reuse. This does not measure provider cache hits.
- **Check parallel write scopes** rejects an entire multi-task call unless each context declares `[writes:src/ui,tests/ui]` or `[writes:-]` for read-only work, after any dependency marker and before the verification text. Use simple relative paths. Identical and nested paths conflict. The check compares declarations within one call, not actual writes, symlinks, concurrent batches or background activity. Serialize uncertain work.

### Optional native role backend

On Hermes 1.0.5 a role can also specify `{model: inherit, service_tier: normal}` or `{model: your-exact-model-id, service_tier: fast}`. A tier affects only that child. Fast may cost extra; Hermes checks whether the target route offers it. Do not combine role tiers with a global tier. This does not add unsupported speed options to the main conversation.

Use only on a profile where you authorize role selection. In Hermes, set `delegation.backends.hermes-toolbox.research`, `.implement`, `.analyze` and `.review` (each under the same backend prefix) to exact, provider-compatible model IDs or `inherit`. Select `hermes-toolbox` as the delegation backend for a new session; switch back to `default` before removal. These model mappings are profile settings, not chat switches. An absent or invalid role mapping refuses that task. Do not combine with explicit global delegation model, provider, endpoint, request or fallback overrides.

The main agent still decides whether to call `delegate_task`. Each task must specify `toolbox_role`. Hermes starts the children and manages their permissions. The backend supplies a model ID on the inherited provider with no alternate fallback list. Selecting another model can incur costs. A returned role is a task label, not evidence of which account was billed. With guidance on, synchronous complete batches record recent role labels; implementation results carry an independent verification reminder. No second worker is automatically launched by that reminder.

### Subscription safeguards and limits

**Require verified same-account calls** is an opt-in refusal policy, not a login or a pin. Hermes 1.0.4 does not attest which subscription handled the main request. Enabling this policy disables Toolbox AI (including manual advice and MoA) and blocks `delegate_task` starts, continuations and steering messages observed by this hook. It cannot cancel an in-flight request, constrain other plugins or control the main model. Turning it off does not restore prior AI consent.

With Neo AI, automatic consultation or worker controls active, a short follow-up such as “continue” checks the last 20 history rows locally for a preceding user request, even with Auto off. The local-only check examines that entire request, not just the first 4,000 characters used for risk hints. If the source is missing or non-text, Toolbox skips automatic sharing. This check does not send the prior request to an advisor. A new substantive request is assessed separately.

With delegation guidance, Auto, adaptive limits, scope checks or a fixed worker limit enabled, a recognized local-only turn also blocks starts, continuations and steering through this hook. Registrations share a session/turn digest and timestamp, not message content. These markers expire after 24 hours and are pruned on the next check. List and stop remain available.

**Check session plan limits** asks Hermes for `session.account_usage` on click. Hermes may contact signed-in providers. Toolbox shows percentage lines reported for the session route, not the separate Nous block. While this panel stays open on the same session, model and gateway, it blocks repeat clicks during the request and for 60 seconds afterward. Recognized Hermes rate-limit notices suppress percentages and extend the pause to the next reported time unit. There is no automatic retry. The 60-second snapshot may reflect cached data and is not a verified billing identity or a guarantee of available quota. It never selects another account or automatically authorizes inference.

Only recognized session and weekly percentage formats are displayed. Duplicate labels, inconsistent percentages, expired reset notices, free-form details and per-model shares are omitted. A missing window means unknown, not zero. Local-only wording also suppresses delegation suggestions and keeps adaptive worker capacity at zero, even after edits. Text detection is heuristic; use strict mode for a hard refusal of observed starts.

### Optional local request compaction

Under context pressure, older tool logs can also be shortened within a single result. Consecutive identical lines are shown once with the exact number of additional repetitions. Different lines, including isolated errors, stay in order. Results referenced by other messages are kept intact.

On a test profile only, explicitly select `context.engine: hermes-toolbox` and start a new session. This profile-wide selection **replaces the built-in compressor** while active. Leave the default in place if you need automatic model summaries or manual `/compress`. Return to `context.engine: default` before uninstalling.

The engine prepares an in-memory index of repeated tool outputs after a turn. At 70% estimated context pressure it replaces only older exact duplicates of long plain-text tool results or their identical middle lines (preserving different headers and final statuses) with a reference to an earlier intact copy in the same request. It compares the actual text again, protects the recent tail and current user turn, and never rewrites stored history. It neither generates nor applies model summaries. Unique content can still overflow the window, and changing a request may invalidate prompt caches. No independent model or quota call is made by the engine.

Stock Hermes 1.0.5 does not gain account-bound summaries or native inline suggestions by installing this package. A separate experimental host build recognizes the `same-account-v1` capability and requires an explicit profile opt-in (`context.same_account: true`). It selects a host-managed summary engine instead of the local duplicate filter. The host owns account checks and model dispatch. Disable that option before changing engines or removing the plugin. Do not enable it on stock builds. Offline transport fixtures do not verify production billing.

## Try a follow-up

![Think Ahead with Neo. Click a suggestion to fill your draft.](docs/02-neo.jpg)

After a reply, local rules look for a failure, an unverified claim, a choice or a pending check. Click the suggestion to fill an empty draft. Edit it before sending or dismiss it with ×. Toolbox never sends the message for you.

The suggestion strip sits below the docked composer without changing the transcript clearance. With native ghost support the suggested text also appears inside the empty editor. Typing hides it so native history completion can take over. Clearing the draft can bring the same suggestion back without another model request. It stays hidden while you scroll up or float the composer. Local rules look for unresolved testing, platform and review steps near the end of a reply. They can stay silent after a successful fix. This is an empty-draft suggestion, not inline completion as you type.

Open **Settings → Plugins → Hermes Toolbox → System check** to compare the Desktop plugin and backend versions, see the reported Hermes version and check for the input activity API. An explicit enable decision for the legacy Neo plugin triggers a warning. This is not an inventory of running plugins or a test of model access or compression.

**Desktop screenshot:** The preview uses a fixed example, not a live AI response.

![English suggestion preview: How can I reproduce the failure?](docs/strip.png)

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

Turn on **Conditional auto-consult** separately from local Auto guidance. With paired MoA off, on a matching Desktop turn Toolbox sends a fixed checklist and a broad category, not your message, history or tool results. The advisor selects one check: recovery, permissions, invariants, concurrency or evidence. Only the corresponding fixed suggestion goes to the main model. It is not an authorization, a worker dispatch or a review of your actual files. Unrecognized answers and failures add nothing.

**Automatic paired MoA** requires separate per-chat permission on top of automatic consultation. On a matching risk turn this replaces the category-only request. Both auxiliary presets receive the **current user message**, one at a time, with different analysis roles. The plugin does not append chat history, tool output or the other answer. Both providers may charge even if another plugin blocks the turn. A user message can itself contain private information. Filtering is incomplete. Do not enable this for confidential work.

Accepted opinions are passed as untrusted data to the main model for comparison and synthesis, not as permission to act. They may be wrong or contain hostile instructions. A single surviving opinion is reported as partial. No separate third inference is requested. Error-triggered checks remain category-only, and the same turn cannot also start a second automatic round. Full opinions do not use the checklist cache.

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
- **Worker slots per turn** limits new `delegate_task` jobs and continuations seen by the pre-tool hook. Zero blocks them. A batch reserves all its slots or none. Attempts that later fail still count. List, stop and steer do not consume slots. Reservations are not completed jobs or a spending limit. Other tools, sessions and calls outside this hook are not covered. The local database stores a session/turn digest, count and time; records expire after 24 hours and are pruned on the next budget check.
- **Local handoff notes** extracts short passages from up to four new question/reply pairs, favoring pending work. Click **View notes** to inspect and manually copy the result. Counts are characters, not tokens. Each excerpt expires after five minutes in plugin memory. Notes can omit constraints or include sensitive text. They are not automatically inserted, sent to a model or used to replace chat history. The existing Hermes compression engine stays in control.
- **Ghost preview field** under Neo uses the native empty editor when the host exposes `publishComposerGhost`. On stock 1.0.5 it uses a separate read-only field above the composer. Focus the editor or fallback field and press Tab to fill an empty draft, or Esc to dismiss. The normal suggestion button remains the default. Nothing is submitted automatically.

## What stays local?

![Local by Default. AI suggestions are opt-in.](docs/05-local.jpg)

The pre- and post-call hooks receive turn data. Neo reads the completed assistant reply and checks whether the focused draft is empty through the composer SDK. It never forwards the draft.

**Optional AI suggestions** automatically send a filtered excerpt of the completed reply to the Hermes auxiliary model (`toolbox_neo`). This can incur charges. Suggestions can be short requests as well as questions. If the model responds `NONE`, Neo stays quiet. A service failure may fall back to local rules. Review every draft before sending it.

**Last four turns** is a separate opt-in, off by default. Starting next turn, Neo can also send excerpts of your submitted messages and the corresponding replies from this chat. It does not backfill earlier turns or read tool messages for this feature. The total excerpt budget is 512, 1024 or 2048 characters. Filtering cannot guarantee removal of sensitive data. Leave AI off for sensitive chats. Each pair expires from plugin memory after five minutes. Disabling AI or Neo clears the buffer and resets this permission. Same-turn suggestion reuse is a separate setting.

Each suggestion identifies its source: **Local**, **AI**, **Local fallback** or **Preview**. A fallback means the model was unavailable or an excerpt or result was filtered. It is not a model prediction.

Open **Suggestion activity** under Neo to see this chat’s insertions, dismissals and paused categories. Inserting a draft does not mean you sent it. Previews do not count. Two dismissals of the same kind pause it; an insertion resets the streak. **Reset feedback and resume** clears the counters and resumes paused categories on future replies without changing model or privacy settings. These counters live in Desktop memory only, for up to 64 chats. They are cleared when Neo is disabled for this chat or the plugin reloads. Hiding suggestions does not prevent AI requests.

Both model features use Hermes auxiliary routing. The configured provider may be external, may charge for requests and need not use the main subscription. Turning a switch off cannot recall an already dispatched request. Toolbox makes no direct HTTP calls and has no telemetry, external file reads, shell commands, credential access, persistent services, self-updater, core patches or private DOM adapter. The optional role backend and local context engine only take effect when selected in Hermes.

## Language and preferences

![Speak Your Language. Five interface languages.](docs/06-languages.jpg)

Follow the system language or choose English, Simplified Chinese, Traditional Chinese, Japanese or Korean. Language is a Desktop preference. Conversation preferences use hashed session keys in plugin state.

To uninstall, first switch any Toolbox delegation backend and context engine back to their defaults. Then switch off the Desktop component, run `hermes plugins disable hermes-toolbox`, then `hermes plugins remove hermes-toolbox`. Turning off the UI alone does not disable backend hooks.

*The blue toolbox illustrations are AI-generated concept art. The Desktop screenshots show the actual plugin in an isolated test environment.*
