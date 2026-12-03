---
title: Sophie AI
icon: ✨
---

### Rainbow sparkles and shininess

> Sophie supports quite a few ways to use AI features. \
> From a simple chat-bot, to the automatic translator. Have fun. \
>   \
> By using AI features you agree to our Privacy Policy (/privacy) and third party AI services used. \
> Please note that each chat has a limited monthly AI quota. \
> Use /ai_usage to check your remaining quota.

## Available commands


### Commands

| Commands | Arguments | Description | Remarks |
| --- | --- | --- | --- |
| `/research` | `<Research topic>` | Research a topic using multistage web search and return a summary with sources. | *Disable-able* |
| `/ai_translate` `/translate` `/tr` | `<Text to translate>` | Translates the given (or replied) text to the chat's selected language. Also transcribes the replied voice message to text. | *Disable-able* |
| `/ai_usage` | - | Check AI quota and usage details. |  |
| `/ai` | `<Prompt>` | Ask Sophie a question. | *Disable-able* |
{.card-view-on-mobile}

### Memory

| Commands | Arguments | Description | Remarks |
| --- | --- | --- | --- |
| `/ai_memory` | `<?@username or search text>` | Browse your memories, search by text, or view a member's memories by mention or reply. Use --history, --sources, or --privacy to open those views. |  |
| `/ai_memory_delete` | `<Memory IDs separated by spaces>` | Delete saved memories by fact ID. Open Details on a memory to find its ID. |  |
{.card-view-on-mobile}

### PM-only

| Commands | Arguments | Description | Remarks |
| --- | --- | --- | --- |
| `/ai` | - | Start the AI ChatBot mode. |  |
{.card-view-on-mobile}

### Only admins

| Commands | Arguments | Description | Remarks |
| --- | --- | --- | --- |
| `/ai_mode` | - | Select what the AI does in this chat. |  |
| `/ai_moderator` | `<New state>` | Enable or disable the AI moderator in this chat. |  |
| `/ai_moderator` | - | Tune what the AI moderator detects in this chat. |  |
| `/ai_auto_translate` `/auto_translate` | `<?New status>` `<?Language code>` | Controls AI Auto translator. |  |
| `/ai_summaries` | `<?New status>` | Controls AI chat summaries. |  |
| `/ai_summaries_pin` | `<?New status>` | Controls automatic pinning of AI chat summaries. |  |
| `/ai_summaries_time` | `<UTC time (HH:MM)>` | Sets the daily AI chat summary generation time in UTC. |  |
| `/ai_note_titles` | `<?New status>` | Controls AI note title generation. |  |
| `/ai_add_filter` | `<Describe what the filter should catch>` | Suggests filter handlers from a natural language description. |  |
| `/ai_reset` | - | Reset the chat's AI context and AI memory. |  |
{.card-view-on-mobile}
## Pro image generation

Pro chats can ask Sophie in natural language, for example `/ai Draw a watercolor fox reading a book`,
or ask in a private AI conversation, a reply to Sophie, or a supported mention.
Sophie generates one photo per request and sends it as a Telegram photo in both streaming and
non-streaming chat modes. Generation happens only in response to the current user's explicit request;
proactive replies, scheduled tasks and research do not receive the image tool.

The sole entitlement is `AIUsageModel.pro`, which defaults to `false` for new chats, missing usage
records and legacy records without the field. There is no separate rollout flag. Operators can grant
or revoke it with `/op_ai_pro yes` or `/op_ai_pro no` in the target chat (or using the usual connected
chat). Only configured operators can change it; chat administrators cannot grant themselves Pro.
Entitlement is checked when exposing the tool and re-read on the server immediately before generation.
Existing chatbot enablement and quota checks still apply to the conversation.

Configure the existing catalog OpenRouter provider with `/op_ai_provider openrouter` (set its key
in a private operator chat using `^key=...`). Assign a dedicated image model for each enabled AI mode:

```
/op_ai_model bytedance-seed/seedream-4.5 ^provider=openrouter ^reasoning=no ^role=support:image_generation
```

Repeat with `entertainment:image_generation`, `moderation:image_generation`,
`sophie_pm:image_generation` or `sophie_help:image_generation` as needed. Only the highest-priority
image role is used, without automatic retries or provider failover. Image output is a separate purpose;
the catalog's `^images` option describes image **input** support for chat models.

The integration uses OpenRouter's documented [Image Generation API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation),
`POST /api/v1/images`, requesting one base64 raster image. The example model is
`bytedance-seed/seedream-4.5`; operators may select another compatible raster image model through the
catalog. Credentials are reused from the enabled catalog provider. Only a self-contained prompt is
sent, with no conversation history or input media. Returned image bytes are uploaded directly to
Telegram and never returned to the chat model or stored in model history. Tool history contains only
a textual delivery/failure status. Provider refusals, malformed responses, timeouts and Telegram
failures are reported without claiming delivery or automatically generating another image.

Generation incurs the selected provider's image charge under its configured account. There is no
separate image-credit debit in Sophie's token-based quota accounting; normal chatbot token charges
still apply. Limit use by granting Pro only to intended chats. No live paid generation is needed to
verify the feature: tests mock the image HTTP endpoint and Telegram delivery.
