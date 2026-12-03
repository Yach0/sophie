---
name: db-references
description: Use when adding or changing Beanie document links, reference queries, DBRef handling, or linked-model migrations.
---

# Database References

## Rules

- Use Beanie `Link[Model]` for relationships. Assign model instances to link fields, not raw IDs.
- Query link fields by the linked document's database ID. For `Link[ChatModel]`, resolve the chat from its Telegram ID first and compare the link's `.id` with `chat.iid`.

## Lookup Pattern

```python
chat = await ChatModel.get_by_tid(chat_tid)
if not chat:
    return None
item = await SomeModel.find_one(SomeModel.chat.id == chat.iid)
```

## Link Resolution

- Use `fetch_links=True` for eager population or `await document.link_field.fetch()` for lazy resolution.
- If a fetched link returns an unresolved `Link` sentinel, handle it as a missing document.
- Raw `DBRef` comparisons and collection scans belong strictly in migrations or repair tools, not application code.
