# Hermes Toolbox · 2.0.0-beta.1

Hermes Toolbox is a community plugin for Hermes Desktop 1.0.3 or later. Get a suggested follow-up below the composer or ask a second model to check a claim against observations you choose. Both are optional. Local default profile only. No separate Neo install. Do not run legacy predictors alongside it.

For isolated testing, unpack the `hermes-toolbox` directory under a fresh profile's `plugins/`, enable `hermes-toolbox` in Hermes, then enable its Desktop component in Manage plugins. Open a local conversation, then Settings → Plugins → Hermes Toolbox. All modules start off. Switch off the Desktop component and disable the plugin before removing the directory with `hermes plugins remove hermes-toolbox`. Disabling the UI alone does not disable backend hooks.

- Neo: local rules identify failure, verification, comparison or review prompts. The suggestion is below the composer. Click to insert into an empty draft; it never sends. Preview is a fixed example, not a model response.
- Optional AI: after a completed reply, a filtered excerpt of up to 512, 1024 or 2048 characters can be sent to the configured `toolbox_neo` auxiliary model. Filters are not guaranteed to remove sensitive data. Leave AI off for sensitive chats. Requests can cost money and are not guaranteed to use the main subscription. Suggestions are held in memory for at most five minutes for same-turn reuse. Closing a switch cannot recall an already dispatched request.
- Advisor: click to send the question and observations you entered to `toolbox_advisor`. No automatic MoA or full transcript. Both auxiliary tasks follow Hermes permissions and provider configuration. No credentials are handled by the plugin.
- Delegation guidance adds a short instruction; it does not enable tools or select a worker model.
- Diagnostics time input events until the next animation callback only in the plugin test box. No text is recorded. Closing the panel discards samples.

## Data and permissions

The pre- and post-call hooks receive Hermes turn data. Neo reads the completed assistant reply and checks whether the focused draft is empty via the composer SDK. It never forwards the draft. A one-shot cleanup timer expires the in-memory turn after five minutes. Module preferences are stored via plugin state under hashed session keys; language is a Desktop preference. The UI uses English, Simplified or Traditional Chinese, Japanese or Korean.

Only the optional model features use the network through Hermes. The configured provider may be external and charge for requests. No direct HTTP requests, telemetry, shell commands, external files, credential access, persistent workers, self-updates, core patches or private DOM access. This beta does not replace an existing compression engine or model router.
