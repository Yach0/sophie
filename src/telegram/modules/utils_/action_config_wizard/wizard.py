from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram.types import CallbackQuery, Message
from beanie import PydanticObjectId
from pydantic import BaseModel
from stfu_tg import Template

from sophie_bot.utils.i18n import LazyProxy
from sophie_bot.utils.i18n import gettext as _
from src.telegram.middlewares.connections import ChatConnection
from src.telegram.modules.utils_.action_config_wizard.spec import (
    ActionSetupTryAgainException,
)
from src.telegram.modules.utils_.wizard import WizardCallback, WizardSession, WizardView
from src.telegram.shared.actions import ActionDefinition, StoredAction
from src.telegram.utils.handlers import SophieBaseHandler, SophieCallbackQueryHandler

from .config import ActionDraft, ActionWizardConfig
from .views import (
    render_action_settings_view,
    render_add_action_view,
    render_home_view,
    render_setup_prompt,
)


class _WizardAlert(Exception):
    pass


class ActionWizard[DRAFT: ActionDraft]:
    def __init__(self, config: ActionWizardConfig[DRAFT]) -> None:
        self.config = config

    def _session(self, handler: SophieBaseHandler[Any], session_id: str | None = None) -> WizardSession:
        return WizardSession(handler.state, self.config.scope, session_id)

    async def render_home(self, handler: SophieBaseHandler[Any], draft: DRAFT, session_id: str) -> WizardView:
        return render_home_view(
            self.config,
            draft,
            session_id,
            handler.services.modules.actions,
            handler.services.modules.action_handlers,
            handler.services.modules.action_wizards,
        )

    async def start(self, handler: SophieBaseHandler[Any], draft: DRAFT | None = None) -> None:
        chat_iid = handler.connection.db_model.iid
        if draft is None:
            draft = await self.config.load_draft(chat_iid) if self.config.load_draft else self.config.draft_model()
        session = self._session(handler)
        session_id = await session.start(chat_iid, draft.model_dump(mode="json"))
        view = await self.render_home(handler, draft, session_id)
        await handler.answer_rich(view.doc, reply_markup=view.markup)

    async def handle_callback(self, handler: SophieCallbackQueryHandler, callback: WizardCallback) -> None:
        callback_query = handler.event
        if callback.op == "open":
            session = self._session(handler)
            if await session.is_active(handler.connection.db_model.iid):
                if await session.get_input_context() is not None:
                    await session.clear_input()
                draft = await self._get_draft(session)
                await self._render_home(handler, session, draft)
                await callback_query.answer()
                return
            if self.config.load_draft is None:
                await callback_query.answer(_("Invalid callback data."), show_alert=True)
                return
            await self.start(handler)
            await callback_query.answer()
            return

        session = self._session(handler, callback.session_id or None)
        if not callback.session_id or not await session.is_active(handler.connection.db_model.iid):
            await callback_query.answer(
                _("This session has expired. Please run the command again."),
                show_alert=True,
            )
            return

        if await session.get_input_context() is not None:
            await session.clear_input()
        draft = await self._get_draft(session)

        try:
            match callback.op:
                case "home":
                    await self._render_home(handler, session, draft)
                case "add":
                    await self._add(handler, session, draft, callback.arg)
                case "select":
                    await self._select(handler, session, draft, callback.arg)
                case "configure":
                    await self._configure(handler, session, callback.arg, draft)
                case "setting":
                    await self._setting(handler, session, draft, callback.arg)
                case "remove":
                    await self._remove(handler, session, draft, callback.arg)
                case "done":
                    await self._done(handler, session, draft)
                case "cancel":
                    await self._cancel(handler, session)
                case "back":
                    await self._back(handler, session, draft)
                case _:
                    raise _WizardAlert(_("Invalid callback data."))
        except _WizardAlert as error:
            await callback_query.answer(str(error), show_alert=True)
            return
        await callback_query.answer()

    async def handle_input(self, handler: SophieBaseHandler[Message]) -> None:
        session = self._session(handler)
        if not await session.is_active(handler.connection.db_model.iid):
            await session.clear()
            await handler.event.reply(_("This session has expired. Please run the command again."))
            return

        context = await session.get_input_context()
        if not isinstance(context, dict):
            await session.clear()
            await handler.event.reply(_("This session has expired. Please run the command again."))
            return
        action_name = context.get("action_name")
        if not isinstance(action_name, str):
            await session.clear()
            await handler.event.reply(_("Invalid callback data."))
            return

        draft = await self._get_draft(session)
        definition = self._definition(handler, action_name)
        spec = handler.services.modules.action_wizards.get(action_name)
        if definition is None or spec is None:
            await session.clear()
            await handler.event.reply(_("Invalid callback data."))
            return

        setting_id = context.get("setting_id")
        setting = (
            spec.interactive_setup
            if setting_id is None
            else spec.settings(definition.load_data(draft.actions.get(action_name))).get(setting_id)
        )
        if setting is None or setting.setup_confirm is None:
            await session.clear()
            await handler.event.reply(_("Invalid callback data."))
            return

        try:
            value = await setting.setup_confirm(handler.event, handler.data)
        except ActionSetupTryAgainException as error:
            if str(error):
                await handler.event.reply(str(error))
            return

        if self.config.max_actions == 1 and setting_id is None:
            draft.actions.clear()
        draft.actions[action_name] = self._dump_value(value)
        await session.set_draft(draft.model_dump(mode="json"))
        await session.clear_input()
        await self._render_home(handler, session, draft)

    async def reject_input(self, handler: SophieBaseHandler[Message]) -> None:
        session = self._session(handler)
        await session.clear()
        await handler.event.reply(_("This session has expired. Please run the command again."))

    async def _add(
        self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT, argument: str
    ) -> None:
        session_id = session.require_session_id()
        if not argument:
            view = render_add_action_view(
                self.config,
                draft,
                session_id,
                handler.services.modules.actions,
            )
        else:
            try:
                page = int(argument)
            except ValueError as error:
                raise _WizardAlert(_("Invalid callback data.")) from error
            view = render_add_action_view(
                self.config,
                draft,
                session_id,
                handler.services.modules.actions,
                page,
            )
        await handler.answer_rich(view.doc, reply_markup=view.markup)

    async def _select(
        self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT, action_name: str
    ) -> None:
        definition = self._definition(handler, action_name)
        if definition is None or not self._allowed(definition):
            raise _WizardAlert(_("Unknown action."))
        action_limit_reached = action_name in draft.actions or len(draft.actions) >= self.config.max_actions
        if self.config.max_actions > 1 and action_limit_reached:
            raise _WizardAlert(_("This action cannot be added."))
        spec = handler.services.modules.action_wizards.get(action_name)
        if spec is not None and spec.interactive_setup and spec.interactive_setup.setup_message:
            await session.start_input(action_name=action_name)
            prompt = await spec.interactive_setup.setup_message(handler.event, handler.data)
            view = render_setup_prompt(self.config, prompt, session.require_session_id())
            await handler.answer_rich(view.doc, reply_markup=view.markup)
            return
        if self.config.max_actions == 1:
            draft.actions.clear()
        draft.actions[action_name] = None
        await session.set_draft(draft.model_dump(mode="json"))
        await self._render_home(handler, session, draft)

    async def _configure(
        self, handler: SophieCallbackQueryHandler, session: WizardSession, action_name: str, draft: DRAFT
    ) -> None:
        if action_name not in draft.actions or self._definition(handler, action_name) is None:
            raise _WizardAlert(_("Unknown action."))
        view = render_action_settings_view(
            self.config,
            action_name,
            draft.actions[action_name],
            session.require_session_id(),
            handler.services.modules.actions,
            handler.services.modules.action_handlers,
            handler.services.modules.action_wizards,
        )
        await handler.answer_rich(view.doc, reply_markup=view.markup)

    async def _setting(
        self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT, argument: str
    ) -> None:
        if argument.count(":") != 1:
            raise _WizardAlert(_("Invalid callback data."))
        action_name, setting_id = argument.split(":", 1)
        definition = self._definition(handler, action_name)
        spec = handler.services.modules.action_wizards.get(action_name)
        if definition is None or spec is None or action_name not in draft.actions:
            raise _WizardAlert(_("Unknown action."))
        setting = spec.settings(definition.load_data(draft.actions[action_name])).get(setting_id)
        if setting is None or setting.setup_message is None:
            raise _WizardAlert(_("Unknown setting."))
        await session.start_input(action_name=action_name, setting_id=setting_id)
        prompt = await setting.setup_message(handler.event, handler.data)
        view = render_setup_prompt(self.config, prompt, session.require_session_id())
        await handler.answer_rich(view.doc, reply_markup=view.markup)

    async def _remove(
        self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT, action_name: str
    ) -> None:
        if action_name not in draft.actions:
            raise _WizardAlert(_("Unknown action."))
        del draft.actions[action_name]
        await session.set_draft(draft.model_dump(mode="json"))
        await self._render_home(handler, session, draft)

    async def _done(self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT) -> None:
        if len(draft.actions) < self.config.min_actions:
            raise _WizardAlert(_("No actions configured."))
        try:
            await self.config.save_draft(handler.connection.db_model.iid, draft, handler.event, handler.connection)
        except (ValueError, TypeError) as error:
            raise _WizardAlert(str(error)) from error
        await session.clear()
        await handler.answer_rich(Template(self.config.done_message, keyword=getattr(draft, "handler", "")))

    @staticmethod
    async def _cancel(handler: SophieCallbackQueryHandler, session: WizardSession) -> None:
        await session.clear()
        await handler.answer_rich(Template(_("Configuration cancelled.")))

    async def _back(self, handler: SophieCallbackQueryHandler, session: WizardSession, draft: DRAFT) -> None:
        if self.config.on_back is not None:
            await session.clear()
            await self.config.on_back(handler, handler.event)
            return
        await self._render_home(handler, session, draft)

    async def _render_home(self, handler: SophieBaseHandler[Any], session: WizardSession, draft: DRAFT) -> None:
        await session.set_draft(draft.model_dump(mode="json"))
        view = await self.render_home(handler, draft, session.require_session_id())
        await handler.answer_rich(view.doc, reply_markup=view.markup)

    async def _get_draft(self, session: WizardSession) -> DRAFT:
        draft = await session.get_draft()
        return self.config.draft_model.model_validate(draft or {})

    @staticmethod
    def _definition(
        handler: SophieBaseHandler[Any],
        name: str,
    ) -> ActionDefinition[Any] | None:
        return handler.services.modules.actions.get(name)

    def _allowed(self, definition: ActionDefinition[Any]) -> bool:
        return self.config.action_filter is None or self.config.action_filter(definition)

    @staticmethod
    def _dump_value(value: BaseModel | None) -> dict[str, Any] | None:
        return value.model_dump(mode="json") if isinstance(value, BaseModel) else None


def model_action_wizard(
    *,
    model_loader: Callable[[PydanticObjectId], Awaitable[Any]],
    attribute: str,
    scope: str,
    title: str | LazyProxy,
    done_message: str | LazyProxy,
    max_actions: int,
    min_actions: int = 0,
    action_filter: Callable[[ActionDefinition[Any]], bool] | None = None,
    on_back: Callable[[SophieCallbackQueryHandler, CallbackQuery], Awaitable[None]] | None = None,
) -> ActionWizard[ActionDraft]:
    if max_actions <= 0:
        raise ValueError("max_actions must be positive")
    if min_actions < 0 or min_actions > max_actions:
        raise ValueError("min_actions must be between zero and max_actions")

    async def load_draft(chat_iid: PydanticObjectId) -> ActionDraft:
        model = await model_loader(chat_iid)
        actions = getattr(model, attribute, []) or []
        return ActionDraft(actions={action.name: action.data for action in actions})

    async def save_draft(
        chat_iid: PydanticObjectId,
        draft: ActionDraft,
        _callback_query: CallbackQuery,
        _connection: ChatConnection,
    ) -> None:
        if len(draft.actions) > max_actions:
            raise ValueError(f"Draft exceeds maximum allowed actions ({max_actions})")
        model = await model_loader(chat_iid)
        setattr(model, attribute, [StoredAction(name=name, data=data) for name, data in draft.actions.items()])
        await model.save()

    config = ActionWizardConfig(
        scope=scope,
        title=title,
        done_message=done_message,
        max_actions=max_actions,
        min_actions=min_actions,
        draft_model=ActionDraft,
        load_draft=load_draft,
        save_draft=save_draft,
        action_filter=action_filter,
        on_back=on_back,
    )

    return ActionWizard(config)


__all__ = ["ActionWizard", "model_action_wizard"]
