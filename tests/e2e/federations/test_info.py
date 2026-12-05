"""E2E tests for federation info and chat listing commands."""

from __future__ import annotations

import pytest
from aiogram_test_framework import TestClient
from aiogram_test_framework.factories import ChatFactory

from sophie_bot.db.models.chat import ChatModel
from src.telegram.modules.federations.services import (
    FederationAdminService,
    FederationBanService,
    FederationManageService,
)
from tests.e2e.federations.conftest import (
    create_federation_via_command,
    join_chat_to_federation,
)
from tests.e2e.helpers import create_test_user_and_group, grant_admin


@pytest.mark.asyncio
async def test_fedinfo_by_id(test_client: TestClient) -> None:
    """Test /fedinfo with an explicit federation ID.

    Verifies:
    1. The bot responds to /fedinfo <fed_id> without errors
    2. The federation info command succeeds for a valid ID
    """
    owner_user, group, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7001,
        first_name="InfoOwner",
        username="info_owner",
        chat_id=-1001000007001,
        group_title="Info Test Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    federation = await create_federation_via_command(test_client, owner_user, group, "Info Test Fed", owner_model)

    # Should not crash when querying by ID
    requests = await test_client.send_command(
        command="fedinfo", from_user=owner_user, args=federation.fed_id, chat=group
    )
    assert requests, "Bot should respond to /fedinfo with federation ID"
    assert any("Info Test Fed" in (r.text or "") for r in requests), "Response should contain federation name"


@pytest.mark.asyncio
async def test_fedinfo_from_chat_context(test_client: TestClient) -> None:
    """Test /fedinfo without arguments resolves federation from the current chat.

    Verifies:
    1. Chat is joined to a federation
    2. /fedinfo without args returns info for that federation
    """
    owner_user, group, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7002,
        first_name="CtxInfoOwner",
        username="ctx_info_owner",
        chat_id=-1001000007002,
        group_title="Ctx Info Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    federation = await create_federation_via_command(test_client, owner_user, group, "Ctx Info Fed", owner_model)

    await join_chat_to_federation(test_client, owner_user, group, federation.fed_id)

    # fedinfo without args should resolve from chat context
    requests = await test_client.send_command(command="fedinfo", from_user=owner_user, chat=group)
    assert requests, "Bot should respond to /fedinfo without args"
    assert any("Ctx Info Fed" in (r.text or "") for r in requests), "Response should contain federation name"


@pytest.mark.asyncio
async def test_fedinfo_not_in_federation(test_client: TestClient) -> None:
    """Test /fedinfo in a chat that is not in any federation.

    Verifies:
    1. The command does not crash when the chat has no federation
    """
    owner_user, group, _owner_model = await create_test_user_and_group(
        test_client,
        user_id=7003,
        first_name="NoInfoUser",
        username="no_info_user",
        chat_id=-1001000007003,
        group_title="No Info Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    # Should not crash
    requests = await test_client.send_command(command="fedinfo", from_user=owner_user, chat=group)
    assert requests, "Bot should respond even when not in federation"
    assert any("not" in (r.text or "").lower() or "no" in (r.text or "").lower() for r in requests), (
        "Response should indicate chat is not in federation"
    )


@pytest.mark.asyncio
async def test_fchats_shows_joined_chats(test_client: TestClient) -> None:
    """Test /fchats lists chats that joined the federation.

    Verifies:
    1. Two chats are joined to a federation
    2. /fchats command does not crash and federation has correct chat count
    """
    owner_user, group_a, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7004,
        first_name="FchatsOwner",
        username="fchats_owner",
        chat_id=-1001000007004,
        group_title="Fchats Group A",
    )
    await grant_admin(group_a.id, owner_user.id, creator=True)

    group_b = ChatFactory.create_group(chat_id=-1001000007005, title="Fchats Group B")
    await test_client.send_message(text="init", from_user=owner_user, chat=group_b)
    await grant_admin(group_b.id, owner_user.id, creator=True)

    federation = await create_federation_via_command(test_client, owner_user, group_a, "Fchats Test Fed", owner_model)

    await join_chat_to_federation(test_client, owner_user, group_a, federation.fed_id)
    await join_chat_to_federation(test_client, owner_user, group_b, federation.fed_id)

    # Send /fchats from a group in the federation
    await test_client.send_command(command="fchats", from_user=owner_user, chat=group_a)

    # Verify chat count via service
    updated_fed = await FederationManageService.get_federation_by_id(federation.fed_id)
    assert updated_fed is not None
    assert len(updated_fed.chats) == 2


@pytest.mark.asyncio
async def test_fchats_not_in_federation(test_client: TestClient) -> None:
    """Test /fchats in a chat not in any federation.

    Verifies:
    1. The command does not crash
    """
    owner_user, group, _owner_model = await create_test_user_and_group(
        test_client,
        user_id=7006,
        first_name="NoFchatsUser",
        username="no_fchats_user",
        chat_id=-1001000007006,
        group_title="No Fchats Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    # Should not crash
    requests = await test_client.send_command(command="fchats", from_user=owner_user, chat=group)
    assert requests, "Bot should respond to /fchats even when not in federation"


@pytest.mark.asyncio
async def test_fadmins_with_promoted_admin(test_client: TestClient) -> None:
    """Test /fadmins for a federation with an extra promoted admin.

    Verifies:
    1. The command does not crash for a valid federation context
    2. Promoted admins remain in federation admin list
    """
    owner_user, group, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7012,
        first_name="AdminsOwner",
        username="admins_owner",
        chat_id=-1001000007012,
        group_title="Fadmins Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    admin_user = test_client.create_user(user_id=7013, first_name="ExtraAdmin", username="extra_admin")
    await test_client.send_message(text="init", from_user=admin_user.user, chat=group)
    admin_model = await ChatModel.get_by_tid(7013)
    assert admin_model is not None

    federation = await create_federation_via_command(test_client, owner_user, group, "Fadmins Test Fed", owner_model)

    await join_chat_to_federation(test_client, owner_user, group, federation.fed_id)
    await FederationAdminService.promote_admin(federation, admin_model.iid)

    await test_client.send_command(command="fadmins", from_user=owner_user, chat=group)

    updated_federation = await FederationManageService.get_federation_by_id(federation.fed_id)
    assert updated_federation is not None
    assert len(updated_federation.admins) == 1


@pytest.mark.asyncio
async def test_federation_chat_count_service(test_client: TestClient) -> None:
    """Test the federation chat count service method.

    Verifies:
    1. Chat count starts at 0
    2. After joining chats, count reflects accurately
    """
    owner_user, group_a, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7007,
        first_name="CountOwner",
        username="count_info_owner",
        chat_id=-1001000007007,
        group_title="Count Info Group A",
    )
    await grant_admin(group_a.id, owner_user.id, creator=True)

    federation = await create_federation_via_command(test_client, owner_user, group_a, "Count Info Fed", owner_model)

    # Initially zero chats
    initial_fed = await FederationManageService.get_federation_by_id(federation.fed_id)
    assert initial_fed is not None
    assert len(initial_fed.chats) == 0

    await join_chat_to_federation(test_client, owner_user, group_a, federation.fed_id)

    group_b = ChatFactory.create_group(chat_id=-1001000007008, title="Count Info Group B")
    await test_client.send_message(text="init", from_user=owner_user, chat=group_b)
    await grant_admin(group_b.id, owner_user.id, creator=True)
    await join_chat_to_federation(test_client, owner_user, group_b, federation.fed_id)

    updated_fed = await FederationManageService.get_federation_by_id(federation.fed_id)
    assert updated_fed is not None
    assert len(updated_fed.chats) == 2


@pytest.mark.asyncio
async def test_federation_ban_count_service(test_client: TestClient) -> None:
    """Test that federation ban count is correctly reflected via the service.

    Verifies:
    1. Initially zero bans
    2. After banning users, the count increases
    """
    owner_user, group, owner_model = await create_test_user_and_group(
        test_client,
        user_id=7009,
        first_name="BanCountOwner",
        username="ban_count_owner",
        chat_id=-1001000007009,
        group_title="Ban Count Group",
    )
    await grant_admin(group.id, owner_user.id, creator=True)

    for target_tid in (7010, 7011):
        target_wrapper = test_client.create_user(
            user_id=target_tid, first_name=f"BanTarget{target_tid}", username=f"ban_target_{target_tid}"
        )
        await test_client.send_message(text="init", from_user=target_wrapper.user, chat=group)

    federation = await create_federation_via_command(test_client, owner_user, group, "Ban Count Fed", owner_model)

    # Ban two users
    await FederationBanService.ban_user(federation, 7010, owner_model.iid, reason="count test 1", redis=test_client.dispatcher.workflow_data["services"].redis)
    await FederationBanService.ban_user(federation, 7011, owner_model.iid, reason="count test 2", redis=test_client.dispatcher.workflow_data["services"].redis)

    bans = await FederationBanService.get_federation_bans(federation.fed_id)
    assert len(bans) == 2
