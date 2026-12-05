---
name: deep-source-issue-fixer
description: Use to evaluate suspected DeepSource false positives and apply issue-specific suppressions.
---

# DeepSource Issue Fixer

## Known False Positives

- **Static method suggestions.** Check callers, subclass overrides, and Beanie or Pydantic binding before changing a method that does not use `self` or `cls`. Keep it bound when the public API, an override, or model behavior depends on it.
- **Beanie async queries.** Keep `await` on `find_one()`, `save()`, `insert()`, and document `delete()`. Keep `async for` when iterating over a Beanie query.

## Suppression Syntax

Verify the finding against the runtime behavior. For a confirmed false positive, put `# skipcq: ISSUE-CODE` on the reported line or immediately above it. Use the exact issue code and explain the reason in a nearby comment when needed. See [DeepSource's suppression reference](https://docs.deepsource.com/docs/platform/dashboard/repository/issues#silencing-issues-in-code).

The repo already uses `# skipcq: PYL-E1133` for Beanie async iteration in [note title generation](../../../src/telegram/modules/notes/schedules/generate_ai_titles.py#L67) and [welcome security cleanup](../../../src/telegram/modules/welcomesecurity/schedules/kick_unpassed_users.py#L157).
