---
icon: 🚀
title: Self-hosting Sophie
---

This guide explains how to self-host Sophie Bot using Podman and Ansible, mirroring the official production environment.

## Architecture Overview

Sophie is designed to run as a set of microservices to ensure scalability and high availability:

- **Stable Instance**: The primary bot instance that handles most user interactions. It can also act as a proxy to the Beta instance.
- **Beta Instance**: A secondary instance used for testing new features.
- **Scheduler**: Handles background tasks, timed events, and scheduled operations.
- **REST API**: Provides an interface for the web dashboard and external integrations.

All components are containerized and typically run using **Podman**.

> **Note:** Prebuilt Docker containers are currently only available for x86_64 architecture. ARM-based systems will need
> to build the images locally.
> {.is-warning}

## Prerequisites

Before starting, ensure you have the following installed on your host system:

- **Podman**: For container management.
- **Ansible**: For automated deployment.
- **MongoDB**: Persistent data storage.
- **Redis / Valkey**: For caching and FSM (Finite State Machine) storage.

## Deployment with Ansible

The recommended way to deploy Sophie is using the provided Ansible playbooks in the `deploy/` directory.

### 1. Configuration

Copy `data/config.example.env` to `data/config.env` and fill in the required values. Key variables include:

- `TOKEN`: Your Telegram Bot API token.
- `MONGO_HOST`: Connection string for MongoDB.
- `REDIS_HOST`: Hostname for Redis.

### AI telemetry with Sentry

Set `SENTRY_URL` to a Sentry DSN to enable error reporting and performance traces. With
a DSN, Sophie traces every Telegram update by default (`SENTRY_TRACES_SAMPLE_RATE=1.0`);
lower this rate to reduce volume, or set it to `0` to disable traces while keeping
error reporting. Sampling is at the root span level and
applies to both AI and non-AI updates. The Pydantic AI integration records agent/model/tool spans,
token usage, prompts, replies, and tool inputs/outputs in captured traces. These can
contain personal data and produce high Sentry volume; set an appropriate retention policy.
For Ansible deployments, set `SENTRY_TRACES_SAMPLE_RATE` in the operator environment to
override the default in all bot, scheduler, and REST processes.

Sophie uses Sentry SDK 3 streamed spans, including spans for its own AI caches and state
transitions. Check existing dashboards for legacy transaction or integration span filters
when upgrading. AI request metrics still use the existing `METRICS_ENABLE` and `SENTRY_ENABLE_METRICS` settings.


### 2. Run the Playbook

To deploy the stable environment:

```bash
ansible-playbook -i your_inventory deploy/stable.yml
```

To deploy the beta environment (includes scheduler and REST API):

```bash
ansible-playbook -i your_inventory deploy/beta.yml
```

## Telegram Mini App authentication

Mini App login at `/auth/login/tma` validates Telegram init data with the bot token using
`init-data-py` v1. Init data has an explicit one-day lifetime; older credentials are rejected,
so clients must reopen the Mini App to obtain fresh init data rather than reuse it indefinitely.
Malformed init data (including missing required fields) or validated data without a user returns
HTTP 400. Invalid hashes and expired credentials return HTTP 401. A valid Telegram user not
registered in Sophie's database still receives HTTP 403. The successful token response is unchanged.

## Greetings and welcome security

Welcome messages go only to the members they greet, one message per member with their
own name. Nothing is posted to the chat, so clean-welcome cleanup has nothing to delete.

Captcha prompts also go to each new member as ephemeral messages, rather than into the
chat. Only new members see them, one prompt each; nothing is left to delete after
the captcha is passed.

If a member leaves before Telegram accepts their ephemeral welcome or captcha prompt,
`send_saveable` returns `None` and logs `outcome=skipped`, `reason=recipient_unavailable`,
the chat ID and the recipient ID. This applies to Rich messages, traditional text and
single-media saveables. A missing reply target is retried without the reply, but always
with the same ephemeral recipient; a departed recipient is never retried publicly.
Only the exact `USER_NOT_PARTICIPANT` failure on an ephemeral send is treated this way:
unrelated failures and this error on public sends are still surfaced.

A prompt whose security note is an album is still posted to the chat: `sendMediaGroup` cannot
address one member, and splitting the album into separate ephemeral messages is no way around it —
Telegram accepts at most five ephemeral messages per user.

## USSR spam classifier

The runtime image bundles the pinned USSR precision classifier and its encoder
files. The build verifies each download against its SHA-256. For source checkouts,
run `make spam_model` to prepare `sophie_bot/spam_model_data/`. Set `SSL_CERT_FILE`
for the build if you use a custom CA bundle.

Scoring runs locally on CPU and includes embedded Telegram link destinations.
Sophie records spam matches from group message text and captions. Administrators
and group-whitelisted users are exempt.

## Anti-spam

Enable the `antispam` feature flag for the groups you want to protect. Anti-spam
defaults to `normal` mode with third-party sources enabled. Group admins can
manage settings with:

- `/antispam` to view the current mode and active services (built-in USSR model,
  CAS, and configured OFD servers).
- `/antispam <off|normal|strict>` to set the protection mode:
  - `off` disables anti-spam in the chat.
  - `normal` mutes flagged users and posts a notice with **Unmute** and **Ban**
    buttons.
  - `strict` bans flagged users (and declines + bans flagged join requests) and
    posts a notice with an **Unban** button.
- `/antispam_3party on|off` to toggle third-party sources while keeping the
  built-in USSR classifier active.
- `/antispam_trust <3d|30d|off>` to exempt long-standing chat members from
  anti-spam checks after the given membership age (default: `30d`).
- `/info` to check third-party anti-spam lookup verdicts alongside user details.

Tapping **Unmute** or **Unban** reverses the restriction, records the user in
`antispam_exclusions` (including the original message text when triggered by
USSR for post-training), and preserves the user's message. Otherwise, both
Sophie's notice and the flagged user message are tracked in `antispam_incidents`
and deleted by the scheduler after about 10 minutes
(`antispam_notice_delete_after_seconds`). Tapping **Ban** on a `normal`-mode
notice bans the user, removes the flagged message immediately, and saves the
message text and timestamps to `antispam_confirmed_spam` for post-training.

- Set `ANTISPAM_CAS_API_KEY` to the Combot API key for online lookup and
  enrichment. Combot has retired its public CSV export, so
  `ANTISPAM_CAS_EXPORT_URL` defaults to unset (API-only). Optionally set
  `ANTISPAM_CAS_EXPORT_URL` to a trusted, compatible CSV mirror with the
  Telegram user ID in the first column; the scheduler refreshes that mirror
  every six hours. [CAS API documentation](https://cas.chat/api.html)
- Set `ANTISPAM_OFD_URL` (and optionally `ANTISPAM_OFD_API_KEY`,
  `ANTISPAM_OFD_NAME`, `ANTISPAM_OFD_WEB_URL`, and `ANTISPAM_OFD_ENTITY_HOST`,
  default `telegram.org`) to connect a single Open Federated Database server
  using plain CI/environment variables.
- For multiple OFD servers, set `ANTISPAM_OFD_SERVERS` to a JSON array of
  server objects (`id`, `name`, `url`, plus optional `access_token`, `web_url`,
  and `entity_host`). Keep each `id` stable because logs reference `ofd:<id>`.

This configuration uses the CAS API and one OFD server (and matches the Ansible
deployment templates in `deploy/templates/`):

```ini
ANTISPAM_CAS_API_KEY=your-cas-api-key
ANTISPAM_OFD_URL=https://ofd.example.org
ANTISPAM_OFD_API_KEY=your-ofd-token
ANTISPAM_OFD_NAME=Open Federation
```

When third-party sources are enabled, user lookup sends a Telegram user ID to
the selected service when it needs a remote verdict, and OFD content scanning
sends eligible message text or captions and the author's ID to that server
(capped to the first five observed messages per member by default, and gated by
the `antispam_ofd_content_scan` feature flag). The built-in USSR classifier runs
locally with no external network requests. Review providers' terms and privacy
practices before enabling third-party sources.

## Role-specific feature flags

Use `/op_ff ^role=beta <feature> <value>` to set an override on beta bot
instances. Use `^role=stable` for stable bot instances. Sophie matches the role
against the bot's `INSTANCE_NAME`. The deployment templates already set these names.

- `/op_ff ^role=beta` lists beta overrides.
- `/op_ff ^role=beta <feature>` shows the beta override for one flag.
- `/op_ff ^role=beta <feature> unset` removes that override.

The operator REST API exposes the same overrides under `/op/feature-flags`.
Use `GET /op/feature-flags/role-overrides` to list both roles, or add
`?role=beta` or `?role=stable` to filter the list. Use
`GET`, `PUT`, or `DELETE /op/feature-flags/{feature}/role/{role}` to read,
set, or remove one override. Send `{"value": true}` to set a boolean flag.
These endpoints require an operator bearer token.

Sophie checks per-chat overrides first, then the instance role, then the global
override, then the percentage rollout and built-in default. Per-chat overrides
include entries already saved by percentage rollouts. To enable a boolean flag
only on beta, keep its global value off and set its beta override to `true`.

## AI models and providers

Sophie's AI models, the endpoints they are served from and the API keys used to reach them live in
the database, not in the configuration file. They are managed at runtime with operator commands, so
adding a model or rotating a key never needs a redeploy.

### Seeding

The `seed_ai_catalog` migration creates catalog models and the `openrouter` provider; the
`seed_vendor_sdk_provider_keys` migration creates `mistral` and `openai` providers for
moderation and transcription. `seed_native_ai_services` adds native model entries and missing
vendor providers without overwriting existing rows. It keeps Mistral transcription selected and
uses the legacy global moderation-provider choice (Mistral by default) to seed moderation roles.
Provider keys start empty. Configure credentials in the
database before enabling AI, using `/op_ai_provider <name> ^key=<your-key>` in a private chat
with the bot or updating the provider through the operator API.

The initial catalog also includes a `qwencloud` model. To use it, create an OpenAI-compatible
provider named `qwencloud` with its endpoint and key via `/op_ai_provider` or the operator API.
No AI provider credentials are read from environment variables.

### Managing the catalog

| Command | Purpose |
| --- | --- |
| `/op_ai_providers` | List providers. API keys are always masked. |
| `/op_ai_provider <name> ^kind= ^base_url= ^key= ^enabled=` | Create or update a provider. Private chat only; the command message is deleted immediately. |
| `/op_ai_models` | List models and what each one is used for. |
| `/op_ai_model <name> ^provider= ^api_name= ^role= ^unrole= ^reasoning= ^context_window_tokens= ^enabled=` | Create or update a model. |

`kind` is `openrouter`, `openai_compatible`, or `moderation`. The last kind holds credentials
for native Mistral/OpenAI SDK services, including both transcription and moderation.
Chat models use the first two kinds. A role is `<mode>:<purpose>`, for example
`^role=support:chatbot`. The operator model matrix lists the purposes available in each mode.
Resolution is exact; an unconfigured cell fails instead of silently choosing another mode.
Changes invalidate the process catalog caches without a restart.

### Native transcription and moderation selection

Native services use catalog roles and vendor SDK endpoints. They do not use chat prompts or
Pydantic AI agents. The seed entries are:

| Catalog model | Provider | Initially assigned roles |
| --- | --- | --- |
| `mistral/voxtral-mini-latest` | `mistral` | `support:transcription` |
| `openai/gpt-transcribe` | `openai` | None |
| `mistral/mistral-moderation-latest` | `mistral` | All three moderation roles, preferred by default |
| `openai/omni-moderation-latest` | `openai` | All three moderation roles, preferred if the legacy global choice was OpenAI |

`support:transcription` is the shared selection for voice, audio, video and video notes in every
mode, including private chats. Moderation uses its chat's mode: `support:moderation`,
`moderation:moderation`, or `entertainment:moderation` when explicitly enabled there.
Select an endpoint through the existing model matrix, operator API or
commands. For example, prefer OpenAI for transcription and support-mode moderation:

```
/op_ai_provider openai ^key=<your-key>
/op_ai_model openai/gpt-transcribe ^role=support:transcription ^priority=-1
/op_ai_model openai/omni-moderation-latest ^role=support:moderation ^priority=-1
```

Configure keys in a private chat. To switch moderation mode too, assign
`^role=moderation:moderation`; for entertainment mode, assign `^role=entertainment:moderation`.
Lower priority numbers win, with catalog model name breaking ties.
Native services use only the first selected model and keep their existing SDK/error behavior;
they do not use chat-model fallback chains or switch classifier taxonomies after a failure.
`api_name` is sent upstream. Chat service tiers, reasoning settings and extra model parameters
are not forwarded to these endpoints. Native entries do not require chat context capacities.

The legacy global `ai_moderation_provider` choice is used only when seeding matrix priorities.
Existing per-chat and rollout provider overrides remain compatibility pins: a pinned chat uses
the first candidate belonging to that provider in its mode's moderation cell. Both seeded
classifiers carry these roles, with the alternate at priority 10. Clear a chat's legacy override
to let matrix priority select its provider. A pin with no matching enabled candidate fails
instead of silently changing that chat's policy. Moderation enablement, chat detection levels,
threshold overrides and level multipliers remain unchanged.
The migration never enables moderation. Rollback removes only unchanged seed-created rows and
keeps operator edits and configured keys. Stop catalog consumers and writers for this migration
or rollback, then restart them. Startup loads the catalog after migrations commit; this seed
does not invalidate Redis snapshots from inside the Mongo transaction.

Voice/audio download limits, the 600-second voice/audio duration limit, video extraction and
media budgets still apply before transcription. Both adapters return the native transcript,
removing one trailing newline. Provider failures retain the selected upstream model and request
origin in the existing AI error reporting. Native services retain their existing accounting;
this change does not synthesize chat-token usage or prices.

API references: [OpenAI file transcription](https://developers.openai.com/api/reference/resources/audio/subresources/transcriptions/methods/create/),
[Mistral file transcription](https://docs.mistral.ai/api/endpoint/audio/transcriptions),
[OpenAI moderation](https://developers.openai.com/api/docs/guides/moderation), and
[Mistral classifiers](https://docs.mistral.ai/api/endpoint/classifiers).

`context_window_tokens` is the model's authoritative positive integer context capacity.
The `add_ai_model_context_sizes` migration fetches the public OpenRouter models API once,
matching exact `api_name` first and exact catalog `name` second. Existing configured
capacities are preserved; unmatched models stay undefined and are reported. Set those
manually with `/op_ai_model <name> ^context_window_tokens=<tokens>` or the operator API.
Network or invalid-response errors stop the migration before it changes any capacities.
Rollback removes only unchanged migration-added values and preserves later operator edits.

Modern context requires a configured capacity for every possible chatbot candidate,
including the last-resort model. Missing capacities stop the request with an AI configuration
failure reply and are reported for diagnosis; no provider-profile or model-name estimate is used.
Legacy context can still use models with undefined capacities.


> **Warning:** AI requests require a configured catalog model and a key on its provider. Check
> `/op_ai_providers` and `/op_ai_models` after deploying; environment keys do not configure OpenRouter.
> {.is-warning}

### AI usage and research settings

Quota accounting and provider-debug output use Pydantic AI's native token counts.
Zero input or output tokens remain zero; pricing uses the actual input/output split
rather than estimating a missing side.

Research reads `ai_research_service_tier` with the other workflow settings once per
workflow. That tier is the default for every research model attempt; a tier configured
on the model's catalog role can override it.

### AI moderation availability

The existing `ai_moderation` flag and chat mode control moderation. Mistral and OpenAI
classifier requests retain their normal retry budget. If a supported transient provider
failure (including overload/rate limits, service outages or transport timeouts) exhausts
that budget, Sophie logs the failure without sending a chat message and stops processing
the current message across bot handlers. An unclassified message is not a
clean moderation result: it stays in the chat, and its author is not banned or restricted
because of the failed check. The message is not added to AI history. There is no deferred
classification or extra retry.

Failures are logged with operation, model and error type. When Sentry is configured,
the log includes a reference to a structured provider-failure event. Moderation retry
breadcrumbs and terminal events omit provider response text and SDK tracebacks,
which can contain the private classifier input. Persistent authentication/configuration
errors and unexpected programming errors still follow the normal error-reporting path;
they are not presented as temporary classifier unavailability.

### AI progress

Chatbot replies show an in-progress message while they stream. Manual translation
(`/tr`, `/translate`) and `/research` also show progress. All three use STFU Rich
rendering with a fixed animated AI emoji and a three-emoji footer; translation
and research edit the same Rich message for the result.
Automatic translation stays silent until its result is ready. The chatbot and manual
translation initially show a random working message after the animated AI emoji.
When reasoning or an activity begins, that space stays empty until answer text streams
in; progress appears below.
Streamed reasoning appears once as an italic “Reasoning...” activity below the
header, without revealing reasoning text. Later reasoning passes, including
those after tool calls, do not add another activity. Every tool invocation and
retry stays in the bottom activity list, including repeated calls and tools
hidden from the final header. New streamed answer text clears the activity list.
Later tool calls appear below the answer text already shown; the next text
update clears those entries in turn.

Manual `/tr` and `/translate` retain their current activity list until the final
translation replaces the progress message. A replied voice starts with “Transcribing
voice message...” before transcription, followed by “Translating...”. Replied images
and videos show processing stages (including video audio transcription) before
translation. Chatbot replies stack the same media stages during context preparation.

Video transcription reads the first audio stream even when the container lists a
video stream before it.

Completed replies replace the animation with a static AI emoji, eligible used-tool titles
without tool icons (Search first when used), and a battery footer in its own paragraph.
Each tool has its own `display_in_ai_header` setting in
`sophie_bot/modules/ai/utils/ai_tool.py`; set it to `False` to hide that tool from the
final header without hiding its in-progress activity. Custom emoji IDs remain in the
tool metadata but are not rendered in the progress activity or completed header.
The low, middle, and high battery icons correspond to 0–32%, 33–65%, and 66–100%.
`ai_chatbot_show_model_name` adds the model beside the battery reading.
Only the assistant's answer is stored in conversation history; the displayed header,
tool titles, and battery footer are not.
Legacy context replays recent tool calls and results, with each stored result capped by
`ai_chatbot_tool_history_max_chars`. Proactive replies use the same inline custom-emoji
header and bottom battery footer. Header styles are no longer configurable.

### Modern AI context

Modern history is opt-in. Run the model-context-size migration and configure every
unmatched model, including last-resort candidates, before enabling it:

```text
/op_ff ^chat=<chat_id> ai_chatbot_modern_context true
/op_ff ^chat=<chat_id> ai_chatbot_modern_context_tokens unset
```

`ModernContext` keeps one serialized session per chat, topic and AI mode. It appends
new chat messages and native assistant/tool exchanges once, rather than rebuilding
the complete recent-message block on every turn. When the budget is reached, it
deletes old background batches first, then whole completed turns. Tool calls and
returns stay paired. There is no generated summary or compaction message; an oversized
current request fails instead of being truncated.

Admission counts model-facing instructions, text and tool arguments/results with each
candidate's local tokenizer, not the serialized session JSON. Known OpenAI model names
use `tiktoken` (including `gpt-5.6-luna` / `openai/gpt-5.6-luna`, using the GPT-5
`o200k_base` mapping). GLM-5.3 and GLM-5.3-Flash use Hugging Face `tokenizers` with only
`zai-org/GLM-5.3`'s `tokenizer.json`, pinned to revision
`ba32f8c19c8738e2c57c71798c601d477a7bf844`; provider prefixes and routing suffixes
on both model names are accepted.
Unrecognized model names use the bundled OpenAI `cl100k_base` tokenizer as an
estimate. `UNKNOWN_TOKENIZER_CONTEXT_CAP=8192` and
`UNKNOWN_TOKENIZER_INPUT_PERCENT=80` in `ai_tokens.py` define an application policy:
limit exposure to estimation error by capping the registered capacity at 8192 and
keeping 80% of the input left after output and tool-schema reserves. These chosen
safety limits are not a measured tokenizer ratio or a provider context-window claim;
models with known tokenizers use their registered capacities. A smaller registered
window still wins, and exhausted reserves leave zero input capacity, so admission
rejects that candidate. This policy cannot guarantee a fit for an unknown tokenizer;
register a supported tokenizer to use a model's larger window confidently.
No model weights or remote token-counting API are used.

Persisted history is pruned with the primary model's tokenizer and capacity.
Each attempted candidate, including image-eligible fallbacks and the last-resort
model, gets an independently budgeted request projection; smaller fallback windows
never delete primary session history. Runtime snapshots are restored in the projection
if pruning removes the turn carrying them. An oversized current request fails before
it reaches that candidate's provider.

The default `ai_chatbot_modern_context_tokens=0` uses the registered model capacity
minus reserves. Positive values remain explicit input caps, including existing chat
and global overrides; clear these overrides with `/op_ff ... unset` to use the
model-aware default. This setting does not replace the registered capacities. Admission also
reserves the configured response limit (2048 tokens when unlimited), 4096 tokens of safety/tool-schema headroom, and
per-message/part framing allowances. Each image reserves 4096 estimated tokens,
independently of its transport size. These are conservative allowances, not a guarantee
of exact provider usage: chat templates, image handling and hidden provider additions
can differ. Stored event costs are recounted on each build, so changing models or
tokenizers does not reuse stale token estimates.

Cache retention is separate from these budgets: the shared message cache expires
after 48 hours, but retained native session events are pruned by tokens, not age.
The modern builder reads the eligible cache without a latest-10 seed cap;
legacy/count-limited seed policies do not control native session growth. Changes
to cold-start seed selection or 48-hour cache retention are deferred.

Admission budgets the history before a run; newly generated tool results can grow
beyond the reserved headroom. It does not impose a new per-tool-step truncation policy.

The runtime Docker image bundles the pinned GLM tokenizer and every OpenAI encoding
provided by its installed `tiktoken` version during the dependency build stage.
Loading a tokenizer never downloads assets at runtime and does not require writable
caches. Missing or invalid assets for a recognized model fail the request rather than
silently changing its token estimate.

For source-checkout development, prepare the same assets once with network access:

```sh
uv run python sophie_bot/utils/ai_tokenizer_assets.py
```

Generated files live in `sophie_bot/tokenizer_data/` and are excluded from Git and
the Docker build context. CI test setup runs the same generator and smoke-checks
the required tokenizers before running pytest. The image always generates its own
assets from the locked dependencies and pinned GLM revision. No model weights or
provider credentials are needed. Tokenizer instances load off the event loop and
are cached per process.

Stable instructions precede conversation history. Each request carries one current
runtime snapshot with the date, escaped XML chat notes and 1-based XML memory items;
earlier runtime blocks are removed structurally from replayed history. Previous-chat
summary context uses only the newest stored daily summary for that chat, with its
`summary_date` rendered in both runtime XML and chatbot instructions. An empty or
missing latest summary clears that context without generating a replacement. Current/replied
speakers and memory references can appear in the entertainment roster; old private
alias maps do not grow the roster forever.
Group and channel titles are included as escaped XML in runtime snapshots, never in
stable instructions. Private-chat names are omitted from the conversation-title field.

Speakers use session-local alphabetic labels starting at `AA`, then `AB` through
`AZ`, `BA` through `ZZ`, and continuing with `AAA`, `AAB`, and longer labels as needed.
Repeated speakers keep the same label; message references use `mN`. Existing saved
sessions retain their legacy `uN`/`UN` speaker labels until reset. Typed builders
select these labels instead of real handles or Telegram IDs for attribution fields.
Entertainment alone includes literal first-name attribution. Its outgoing first-name
mentions resolve to usernames only when the session identity lookup is unambiguous;
known ambiguous names remain plain. Other modern modes keep alias-only attribution.
Authored messages, notes, summaries, configuration prompts and arbitrary native tool
data are not scanned or redacted. Only XML syntax is escaped. Native provider message
parts and signatures replay unchanged; there is no generic sanitization processor.
Memory-tool input and displayed memory facts use explicit alphabetic identity anchors
such as `[AA]` and `[AB]`, stored as internal links and re-aliased for a new session,
so first-name jokes do not attach to a different person after reset. Bare uppercase
words (including known aliases such as `AI`) remain literal memory text. XML
`speaker_id` values stay bare (`AA`, `AB`, ...). Legacy bare `uN`/`UN` anchors and
saved internal identity links remain supported; saved plain text is left unchanged.

Supported providers receive caching options: Anthropic-compatible OpenRouter models
use explicit cache markers, native Anthropic uses its cache controls, and native
OpenAI uses an opaque session cache key. Generic compatible endpoints receive no
unsupported OpenAI cache fields. Actual cache reads/writes are recorded from provider
usage; cache hits remain provider-dependent.

`/ai_reset` clears the shared message cache and native sessions in one epoch-fenced
transaction. Pre-reset incoming messages and modern deliveries cannot repopulate it
after their handler or generation finishes. Tool history and memory are also cleared.
Switching the flag off uses `OldContext`; it does not reinterpret the modern session.
After a deployment that retires old display headers, reset affected histories if
previously decorated cache entries remain.


## AI moderation

The AI moderator uses the native classifier selected in the model matrix above. The `mistral`
and `openai` catalog providers hold the respective vendor keys; an OpenRouter key cannot serve
these native endpoints. Moderation enablement still depends on the existing chat mode, feature
flag and chat settings.

The two providers report different categories, and Sophie normalises them onto its own nine.
`health`, `financial`, `law` and `pii` have no OpenAI equivalent and never trigger on that backend.

### Per-chat detection levels

Chat admins run `/ai_moderator` to get a table of the nine categories and a button for each one.
Pressing a button walks that category through Off → Low → Medium → High.

The level multiplies the classifier's score before it is compared to the threshold, so a chat can be
made more or less sensitive without an operator retuning anything. The factors are feature flags:

| Level | Flag | Default |
| --- | --- | --- |
| Low | `ai_moderation_level_low_multiplier` | `0.7` |
| Medium | `ai_moderation_level_normal_multiplier` | `1.0` |
| High | `ai_moderation_level_high_multiplier` | `1.3` |

Off skips the category entirely rather than scaling it to zero.

### Tuning thresholds

Every threshold is a feature flag, so it can be changed per chat with no redeploy:

```
/op_ff ai_moderation_threshold_openai_sexual_minors 0.1
/op_ff ai_moderation_threshold_mistral_sexual unset
```

Flags are named `ai_moderation_threshold_<provider>_<the provider's own category>`, because
categories that Sophie groups together do not score alike: `sexual/minors` needs a much lower
cut-off than `sexual`. These are the operator-level tuning; per-chat sensitivity is the detection
level above.

> **Note:** thresholds are floats, so write `1.0` rather than `1` — a bare `1` parses as `true`.
> {.is-info}

The "message deleted" notice removes itself after `ai_moderation_notice_delete_after_seconds`
(30 by default); set it to `0` to keep the notices in the chat.

### Source inspection

The Sophie-help assistant can start a sub-agent that reads Sophie's own source code
when the documentation cannot answer a question. It costs several model requests
per question, so usage is limited per chat.

Groups do not get it from their AI mode. `ai_sophie_inspect_chats` is a space or comma separated list of
group IDs allowed to use it anyway, for the chats where people ask how Sophie works.

Every run is bounded: `ai_sophie_inspect_request_limit`, `ai_sophie_inspect_tool_calls_limit` and
`ai_sophie_inspect_output_tokens_limit` cap one run, `ai_sophie_inspect_daily_chat_limit` caps how many runs
one chat may start per day, and the tokens are charged to that chat's AI quota like any other
feature.

The model it uses is the catalog model holding the `sophie_inspect` role, so it is swapped like
any other: `/op_ai_model <name> ^role=sophie_inspect`. Prefer a cheap one — the daily cap is what bounds the
damage, not the price per run.

The sub-agent can only read `.py` files inside the `sophie_bot` package, and only through search and
bounded reads — it never executes anything and never sees configuration or data.

## Running with Podman (Manual)

If you prefer to run containers manually, you can use the following logic (based on the Quadlet templates):

### Stable Instance

```bash
podman run -d \
  --name sophie-stable \
  --env-file /var/sophie/stable.env \
  -p 8071:8071 \
  registry.gitlab.com/sophiebot/sophie:main-runtime
```

### Scheduler

The scheduler is the same image but runs with `MODE=scheduler`.

```bash
podman run -d \
  --name sophie-scheduler \
  -e MODE=scheduler \
  --env-file /var/sophie/scheduler.env \
  registry.gitlab.com/sophiebot/sophie:main-runtime
```

### REST API

The REST API is the same image but runs with `MODE=rest`.

```bash
podman run -d \
  --name sophie-rest \
  -e MODE=rest \
  --env-file /var/sophie/rest.env \
  -p 8075:8075 \
  registry.gitlab.com/sophiebot/sophie:main-runtime
```

## Proxy System (Stable + Beta)

Sophie implements a unique proxying system where the Stable instance can redirect traffic to the Beta instance. This allows seamless transitions and testing of new features.

- `PROXY_ENABLE`: Set to `True` to enable proxying.
- `PROXY_STABLE_INSTANCE_URL`: URL of the stable instance.
- `PROXY_BETA_INSTANCE_URL`: URL of the beta instance.

When enabled, the bot can route requests between instances based on configuration, allowing for "canary" style deployments or easy beta testing for specific users/chats.
Button clicks on group messages follow the group's beta or stable assignment. Callbacks from inline messages that provide no chat follow the user's assignment.
For an HTTPS beta endpoint, install its issuing CA in the stable instance's system trust store.

## Environment Variables Reference

| Variable | Description |
| :--- | :--- |
| `TOKEN` | Telegram Bot Token |
| `MONGO_DB` | MongoDB Database Name |
| `REDIS_DB_FSM` | Redis Database index for FSM |
| `OWNER_ID` | Telegram User ID of the bot owner |
| `GITLAB_PROJECT_ID` | Numeric project ID or current URL-encoded project path for `/op_task`. GitLab redirects are rejected to protect the API token. |
| `ENVIRONMENT` | Name of the environment (e.g., `production-stable`) |
| `MODE` | Set to `scheduler` for the scheduler service |

---
> For advanced configuration, refer to the `deploy/templates/` directory in the repository.
> {.is-info}
