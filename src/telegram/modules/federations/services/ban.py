from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import TypeVar, cast

from aiogram import Bot
from beanie import PydanticObjectId
from beanie.odm.fields import Link as BeanieLink
from beanie.odm.operators.find.comparison import In
from redis.asyncio import Redis

from sophie_bot.db.models.chat import ChatModel, ChatType, UserInGroupModel
from sophie_bot.db.models.federations import Federation, FederationBan, FederationTask
from sophie_bot.db.models.federations_enums import FederationTaskType, TaskStatus
from src.shared.config import CONFIG
from src.telegram.metrics.federation import track_federation_ban
from src.telegram.modules.federations.exceptions import FederationBanValidationError
from src.telegram.modules.federations.services.common import normalize_chat_iids
from src.telegram.modules.federations.services.manage import FederationManageService
from src.telegram.modules.federations.utils.cache_service import FederationCacheService
from src.telegram.modules.restrictions.utils.restrictions import (
    execute_restriction,
)
from src.telegram.shared.actions import RestrictionAction

ChatActionResultT = TypeVar("ChatActionResultT")


class FederationBanService:
    """Ban operations for federations."""

    @staticmethod
    async def ban_user(
        federation: Federation,
        user_tid: int,
        by_user_iid: PydanticObjectId,
        reason: str | None = None,
        original_message_text: str | None = None,
        *,
        redis: Redis,
    ) -> FederationBan:
        existing_ban = await FederationBan.find_one(
            FederationBan.fed_id == federation.fed_id, FederationBan.user_id == user_tid
        )
        if existing_ban:
            if existing_ban.reason != reason or existing_ban.original_message_text != original_message_text:
                existing_ban.reason = reason
                existing_ban.original_message_text = original_message_text
                await existing_ban.save()
            return existing_ban

        by_user = await ChatModel.get_by_iid(by_user_iid)
        if not by_user:
            raise FederationBanValidationError("Banner user not found")
        await FederationBanService.validate_ban_eligibility(federation, user_tid, by_user.tid)

        ban = FederationBan(
            fed_id=federation.fed_id,
            user_id=user_tid,
            time=datetime.now(UTC),
            by=by_user_iid,
            reason=reason,
            original_message_text=original_message_text,
        )
        await ban.insert()
        await FederationCacheService.incr_ban_count(federation.fed_id, 1, redis=redis)
        track_federation_ban()

        await FederationBanService._invalidate_export_tasks(federation.fed_id)
        await FederationCacheService.set_user_ban_status(
            federation.fed_id,
            user_tid,
            True,
            redis=redis,
        )
        return ban

    @staticmethod
    async def lazy_ban_in_subscribing_federations(
        origin_federation: Federation,
        user_tid: int,
        by_user_iid: PydanticObjectId,
        reason: str | None = None,
        original_message_text: str | None = None,
        *,
        redis: Redis,
    ) -> list[tuple[Federation, FederationBan]]:
        """Ban a user in federations that subscribe to the origin federation.

        This is called "lazy-ban" because it only bans the user in subscribing federations
        if the user is actually present in one of those federation's chats (tracked via
        UserInGroupModel).

        Returns a list of tuples (federation, ban_record) for each federation where
        the user was banned.
        """
        results: list[tuple[Federation, FederationBan]] = []

        # Find federations that subscribe TO this federation (transitive reverse lookup)
        # This includes direct subscribers and their subscribers (full chain)
        subscribing_feds = await FederationManageService.get_subscribed_by_chain(origin_federation.fed_id)
        if not subscribing_feds:
            return results

        # Get the user model
        user = await ChatModel.get_by_tid(user_tid)
        if not user:
            return results

        for sub_fed in subscribing_feds:
            # Skip if user is already banned in this federation
            existing_ban = await FederationBanService.is_user_banned(sub_fed.fed_id, user_tid)
            if existing_ban:
                continue

            # Check if federation has any chats
            if not sub_fed.chats:
                continue

            # Get chat IIDs for this federation
            sub_chat_iids = normalize_chat_iids([chat.to_ref() for chat in sub_fed.chats])
            if not sub_chat_iids:
                continue

            member_chats = [
                chat
                for chat in await ChatModel.find(In(ChatModel.iid, sub_chat_iids)).to_list()
                if chat.type != ChatType.channel
            ]
            member_chat_iids = [chat.iid for chat in member_chats]
            if not member_chat_iids:
                continue

            # Check if user is in any of this federation's chats via UserInGroupModel
            user_in_group = await UserInGroupModel.find(
                UserInGroupModel.user.id == user.iid,
                In(UserInGroupModel.group.id, member_chat_iids),
            ).first_or_none()

            if user_in_group:
                # User is present in this federation's chat, create a ban record
                ban = FederationBan(
                    fed_id=sub_fed.fed_id,
                    user_id=user_tid,
                    time=datetime.now(UTC),
                    by=by_user_iid,
                    reason=reason,
                    original_message_text=original_message_text,
                    origin_fed=origin_federation.fed_id,
                )
                await ban.insert()
                await FederationCacheService.incr_ban_count(sub_fed.fed_id, 1, redis=redis)
                await FederationCacheService.set_user_ban_status(
                    sub_fed.fed_id,
                    user_tid,
                    True,
                    redis=redis,
                )
                results.append((sub_fed, ban))

        return results

    @staticmethod
    async def ban_user_in_federation_chats(
        federation: Federation,
        ban: FederationBan,
        user_tid: int,
        current_chat_iid: PydanticObjectId | None = None,
        *,
        bot: Bot,
    ) -> int:
        if not federation.chats and not current_chat_iid:
            return 0

        chat_iids = normalize_chat_iids([chat.to_ref() for chat in federation.chats])
        if current_chat_iid and current_chat_iid not in chat_iids:
            chat_iids.append(current_chat_iid)

        chats = [
            chat
            for chat in await ChatModel.find(In(ChatModel.iid, chat_iids)).to_list()
            if chat.type != ChatType.channel
        ]
        chat_iids = [chat.iid for chat in chats]
        if not chat_iids:
            return 0
        user = await ChatModel.get_by_tid(user_tid)
        if not user:
            return 0

        user_in_groups = await UserInGroupModel.find(
            UserInGroupModel.user.id == user.iid,
            In(UserInGroupModel.group.id, chat_iids),
        ).to_list()
        detected_chat_iids = set(
            normalize_chat_iids([user_in_group.group.to_ref() for user_in_group in user_in_groups])
        )
        if current_chat_iid:
            detected_chat_iids.add(current_chat_iid)

        async def ban_chat(chat: ChatModel) -> PydanticObjectId | None:
            if chat.iid not in detected_chat_iids:
                return None
            result = await execute_restriction(
                bot,
                RestrictionAction.BAN,
                chat.tid,
                user_tid,
            )
            return chat.iid if result.applied else None

        banned_chat_iids = await FederationBanService._run_limited_chat_actions(chats, ban_chat)

        if banned_chat_iids:
            if not ban.banned_chats:
                ban.banned_chats = []
            existing_chat_iids = set(normalize_chat_iids([chat.to_ref() for chat in ban.banned_chats]))
            for chat in chats:
                if chat.iid in banned_chat_iids and chat.iid not in existing_chat_iids:
                    ban.banned_chats.append(chat)
            await ban.save()

        return len(banned_chat_iids)

    @staticmethod
    async def unban_user(fed_id: str, user_tid: int, *, redis: Redis) -> tuple[bool, FederationBan | None]:
        result = await FederationBan.find_one(FederationBan.fed_id == fed_id, FederationBan.user_id == user_tid)
        if not result:
            return False, None

        if result.origin_fed and await FederationBanService._is_inherited_ban_enforced(
            fed_id, result.origin_fed, user_tid
        ):
            return False, result

        await result.delete()
        await FederationCacheService.incr_ban_count(fed_id, -1, redis=redis)
        await FederationBanService._invalidate_export_tasks(fed_id)
        await FederationCacheService.set_user_ban_status(fed_id, user_tid, False, redis=redis)
        return True, None

    @staticmethod
    async def _is_inherited_ban_enforced(fed_id: str, origin_fed_id: str, user_tid: int) -> bool:
        """Whether the origin federation's ban still propagates into ``fed_id``.

        ``origin_fed`` is a snapshot taken at lazy-ban time and is never rewritten when the
        subscription is dropped or the origin ban is lifted, so it is resolved against live
        state instead of being trusted on its own. Rows written before this check existed may
        still carry a stale ``origin_fed``; resolving live makes them removable regardless.
        """
        if origin_fed_id not in await FederationManageService.get_subscription_chain(fed_id):
            return False
        return await FederationBanService.is_user_banned(origin_fed_id, user_tid) is not None

    @staticmethod
    async def unban_user_in_federation_chats(federation: Federation, user_tid: int, *, bot: Bot) -> int:
        return await FederationBanService.unban_user_in_federation_chats_with_subscribers(federation, user_tid, bot=bot)

    @staticmethod
    async def unban_user_in_federation_chats_with_subscribers(
        federation: Federation, user_tid: int, *, bot: Bot
    ) -> int:
        chat_iids: set[PydanticObjectId] = set()
        if federation.chats:
            chat_iids.update(normalize_chat_iids([chat.to_ref() for chat in federation.chats]))
        subscribing_feds = await Federation.find(Federation.subscribed == federation.fed_id).to_list()
        for sub_fed in subscribing_feds:
            if sub_fed.chats:
                chat_iids.update(normalize_chat_iids([chat.to_ref() for chat in sub_fed.chats]))
        if not chat_iids:
            return 0
        chats = [
            chat
            for chat in await ChatModel.find(In(ChatModel.iid, list(chat_iids))).to_list()
            if chat.type != ChatType.channel
        ]

        async def unban_chat(chat: ChatModel) -> bool:
            return (
                await execute_restriction(
                    bot,
                    RestrictionAction.UNBAN,
                    chat.tid,
                    user_tid,
                )
            ).applied

        results = await FederationBanService._run_limited_chat_actions(chats, unban_chat)
        return sum(1 for result in results if result)

    @staticmethod
    async def unban_user_in_chat_iids(chat_iids: list[object], user_tid: int, *, bot: Bot) -> int:
        normalized_chat_iids = normalize_chat_iids(chat_iids)
        if not normalized_chat_iids:
            return 0
        chats = [
            chat
            for chat in await ChatModel.find(In(ChatModel.iid, normalized_chat_iids)).to_list()
            if chat.type != ChatType.channel
        ]

        async def unban_chat(chat: ChatModel) -> bool:
            return (
                await execute_restriction(
                    bot,
                    RestrictionAction.UNBAN,
                    chat.tid,
                    user_tid,
                )
            ).applied

        results = await FederationBanService._run_limited_chat_actions(chats, unban_chat)
        return sum(1 for result in results if result)

    @staticmethod
    async def _run_limited_chat_actions(
        chats: list[ChatModel],
        action: Callable[[ChatModel], Awaitable[ChatActionResultT | None]],
        limit: int = 15,
    ) -> list[ChatActionResultT]:
        semaphore = asyncio.Semaphore(limit)

        async def run_action(chat: ChatModel) -> ChatActionResultT | None:
            async with semaphore:
                return await action(chat)

        results = await asyncio.gather(*(run_action(chat) for chat in chats))
        return [result for result in results if result is not None]

    @staticmethod
    async def get_federation_bans(
        fed_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[FederationBan]:
        return (
            await FederationBan.find(FederationBan.fed_id == fed_id)
            .sort("-time", "-_id")
            .skip(offset)
            .limit(limit)
            .to_list()
        )

    @staticmethod
    async def is_user_banned(fed_id: str, user_tid: int) -> FederationBan | None:
        return await FederationBan.find_one(FederationBan.fed_id == fed_id, FederationBan.user_id == user_tid)

    @staticmethod
    async def validate_ban_eligibility(federation: Federation, target_user_tid: int, banner_user_tid: int) -> None:
        if target_user_tid in CONFIG.operators:
            raise FederationBanValidationError("Cannot ban bot operators")
        if target_user_tid == banner_user_tid:
            raise FederationBanValidationError("You cannot ban yourself")
        if target_user_tid == CONFIG.bot_id:
            raise FederationBanValidationError("Cannot ban the bot")
        creator = await federation.creator.fetch()
        if not isinstance(creator, BeanieLink) and creator and target_user_tid == creator.tid:
            raise FederationBanValidationError("Cannot ban the federation owner")
        if federation.admins:
            for admin_link in federation.admins:
                admin = await admin_link.fetch()
                if not isinstance(admin, BeanieLink) and admin and target_user_tid == admin.tid:
                    raise FederationBanValidationError("Cannot ban federation administrators")

    @staticmethod
    async def _invalidate_export_tasks(fed_id: str) -> None:
        query = FederationTask.find(
            FederationTask.task_type == FederationTaskType.EXPORT,
            FederationTask.fed_id == fed_id,
            FederationTask.status == TaskStatus.PENDING,
        ).update(
            {
                "$set": {
                    "status": TaskStatus.FAILED,
                    "error_message": "Ban list changed during export",
                    "completed_at": datetime.now(UTC),
                }
            }
        )
        await cast(Awaitable[object], query)

    @staticmethod
    async def is_user_banned_in_chain(
        fed_id: str, user_tid: int, *, redis: Redis
    ) -> tuple[FederationBan, Federation] | None:
        cached_status = await FederationCacheService.get_user_ban_status(fed_id, user_tid, redis=redis)
        if cached_status is False:
            return None

        chain_ids = await FederationManageService.get_subscription_chain(fed_id)
        chain_ids.append(fed_id)

        ban = await FederationBan.find(
            In(FederationBan.fed_id, chain_ids), FederationBan.user_id == user_tid
        ).first_or_none()

        if ban:
            await FederationCacheService.set_user_ban_status(fed_id, user_tid, True, redis=redis)
            banning_fed = await FederationManageService.get_federation_by_id(ban.fed_id)
            if banning_fed:
                return ban, banning_fed
        else:
            await FederationCacheService.set_user_ban_status(fed_id, user_tid, False, redis=redis)

        return None

    @staticmethod
    async def count_user_fed_bans(user_tid: int) -> int:
        fed_ids: set[str] = set()
        async for ban in FederationBan.find(FederationBan.user_id == user_tid):  # pylint: disable=not-an-iterable
            fed_ids.add(ban.fed_id)
        return len(fed_ids)

    @staticmethod
    async def get_user_fed_bans(
        user_tid: int,
        only_with_banned_chats: bool = True,
    ) -> list[tuple[FederationBan, Federation]]:
        bans = await FederationBan.find(FederationBan.user_id == user_tid).to_list()
        results: list[tuple[FederationBan, Federation]] = []
        for ban in bans:
            if only_with_banned_chats and not ban.banned_chats:
                continue
            federation = await FederationManageService.get_federation_by_id(ban.fed_id)
            if federation:
                results.append((ban, federation))
        return results

    @staticmethod
    async def get_federation_ban_count(fed_id: str, *, redis: Redis) -> int:
        cached = await FederationCacheService.get_ban_count(fed_id, redis=redis)
        if cached is not None:
            return cached
        count = await FederationBan.find(FederationBan.fed_id == fed_id).count()
        await FederationCacheService.set_ban_count(fed_id, count, redis=redis)
        return count
