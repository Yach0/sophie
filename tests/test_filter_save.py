from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from beanie import PydanticObjectId

from sophie_bot.db.models.filters import FiltersModel
from src.telegram.modules.filters.filter_wizard import FilterDraft, _save_filter
from src.telegram.modules.filters.utils_.filter_handler_rules import InvalidFilterHandler, validate_filter_handler


@pytest.mark.asyncio
async def test_filter_draft_round_trip_preserves_handler_and_silent_mode() -> None:
    draft = FilterDraft(handler="spam", actions={"kick_user": None}, silent=True)
    restored = FilterDraft.model_validate(draft.model_dump(mode="json"))
    assert restored == draft


@pytest.mark.asyncio
async def test_filter_save_revalidates_before_persisting() -> None:
    chat_iid = PydanticObjectId()
    draft = FilterDraft(handler="spam", actions={"kick_user": None})
    callback = SimpleNamespace(from_user=None)
    connection = SimpleNamespace(tid=-100)
    with (
        patch(
            "src.telegram.modules.filters.filter_wizard.validate_filter_handler",
            AsyncMock(side_effect=InvalidFilterHandler("duplicate")),
        ) as validate,
        pytest.raises(InvalidFilterHandler, match="duplicate"),
    ):
        await _save_filter(chat_iid, draft, callback, connection)

    validate.assert_awaited_once_with(chat_iid, "spam", None)


async def test_filter_save_rejects_empty_actions_before_persisting() -> None:
    with (
        patch("src.telegram.modules.filters.filter_wizard.validate_filter_handler", AsyncMock()) as validate,
        patch.object(FiltersModel, "save", AsyncMock()) as save,
        pytest.raises(ValueError, match="No actions configured"),
    ):
        await _save_filter(
            PydanticObjectId(), FilterDraft(handler="spam"), SimpleNamespace(from_user=None), SimpleNamespace(tid=-100)
        )
    validate.assert_not_awaited()
    save.assert_not_awaited()


@pytest.mark.usefixtures("db_init")
@pytest.mark.asyncio
async def test_invalid_filter_id_is_rejected_without_loading_model() -> None:
    draft = FilterDraft(filter_id="invalid", handler="spam", actions={"kick_user": None})
    with (
        patch("src.telegram.modules.filters.filter_wizard.validate_filter_handler", AsyncMock()),
        patch.object(FiltersModel, "find_one", AsyncMock()) as find_one_mock,
        pytest.raises(ValueError, match="could not be found"),
    ):
        await _save_filter(PydanticObjectId(), draft, SimpleNamespace(from_user=None), SimpleNamespace(tid=-100))
    find_one_mock.assert_not_called()

    non_existent_id = str(PydanticObjectId())
    draft_non_existent = FilterDraft(filter_id=non_existent_id, handler="spam", actions={"kick_user": None})
    with (
        patch("src.telegram.modules.filters.filter_wizard.validate_filter_handler", AsyncMock()),
        patch.object(FiltersModel, "find_one", AsyncMock(return_value=None)) as find_one_mock,
        pytest.raises(ValueError, match="could not be found"),
    ):
        await _save_filter(
            PydanticObjectId(), draft_non_existent, SimpleNamespace(from_user=None), SimpleNamespace(tid=-100)
        )
    find_one_mock.assert_awaited_once()


@pytest.mark.asyncio
async def test_validate_filter_handler_translates_early_lock_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.telegram.modules.filters.utils_.filter_handler_rules.is_supported_lock_type",
        lambda keyword: keyword == "lock",
    )
    monkeypatch.setattr(
        "src.telegram.modules.filters.utils_.filter_handler_rules.get_lock_type_owner",
        AsyncMock(return_value="locks"),
    )

    with pytest.raises(InvalidFilterHandler, match="already enforced"):
        await validate_filter_handler(PydanticObjectId(), "lock")


@pytest.mark.asyncio
async def test_validate_filter_handler_checks_invalid_regex(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "src.telegram.modules.filters.utils_.filter_handler_rules.FiltersModel.get_all_by_keyword",
        AsyncMock(return_value=[]),
    )

    with pytest.raises(InvalidFilterHandler, match="regex pattern is invalid"):
        await validate_filter_handler(PydanticObjectId(), "re:(")
