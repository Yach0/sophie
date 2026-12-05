import sys
from types import TracebackType
from typing import Any

from aiogram.handlers import ErrorHandler
from aiogram.types import Chat, Update

from src.shared.utils.logger import log
from src.telegram.modules.ai.utils.ai_errors import (
    AIRequestFailed,
    capture_ai_error,
    ensure_sentry_event_id,
    get_ai_error_context,
    is_ai_provider_failure,
    is_silent_ai_error,
)
from src.telegram.modules.error.utils.backoff import compute_error_signature, should_notify
from src.telegram.modules.error.utils.capture import capture_sentry
from src.telegram.modules.error.utils.error_message import generic_error_message
from src.telegram.modules.error.utils.ignored import QUIET_EXCEPTIONS
from src.telegram.modules.error.utils.permission_errors import (
    handle_no_rights_error,
    is_no_rights_error,
)


class SophieErrorHandler(ErrorHandler):
    async def handle(self) -> Any:
        # We are ignoring the type because I'm sure that aiogram will have this field
        exception = self.event.exception  # type: ignore
        update: Update = self.event.update  # type: ignore

        if isinstance(exception, QUIET_EXCEPTIONS):
            return

        # Check for permission errors that indicate we should leave the chat
        if is_no_rights_error(exception):
            event_chat = self.data.get("event_chat")
            await handle_no_rights_error(self.bot, event_chat, exception)
            return

        etype, value, tb = sys.exc_info()

        sys_exception = sys.exception()

        sentry_event_id = self.capture_sentry(exception)
        self.log_to_console(etype, value, tb, sentry_event_id=sentry_event_id)

        if not isinstance(sys_exception, Exception):
            log.warning("No sys exception", from_aiogram=exception, from_sys=sys_exception)
            return

        if exception != sys_exception:
            log.warning(
                "Mismatched exception seeking",
                from_aiogram=exception,
                from_sys=sys_exception,
            )

        # Try to reset state
        try:
            await self.data["state"].clear()
        except Exception as err:  # noqa: BLE001  # best-effort state reset in top-level error handler
            log.warning("Failed to clear state", err=err)

        if is_silent_ai_error(exception):
            return

        if update.inline_query:
            return  # Do not send messages after inline query

        chat: Chat = self.data["event_chat"]

        # Global exponential backoff via Redis: suppress repeated crash notifications
        signature = compute_error_signature(sys_exception)
        notify = await should_notify(signature, redis=self.data["services"].redis)
        if not notify:
            log.info("Suppressing error notification", signature=signature)
            return

        await self.bot.send_message(
            chat.id,
            **generic_error_message(sys_exception, sentry_event_id),
        )

    @staticmethod
    def log_to_console(
        etype: type[BaseException] | None,
        value: BaseException | None,
        tb: TracebackType | None,
        **kwargs: object,
    ) -> None:
        if isinstance(value, AIRequestFailed) or (isinstance(value, BaseException) and is_ai_provider_failure(value)):
            log.warning("AI request failed", error_type=type(value).__name__, **kwargs)
            return
        if etype and value and tb:
            # Ensure traceback is attached for Sentry logging integration
            log.warning("Unhandled exception", exc_info=(etype, value, tb))
        else:
            # Fallback: no sys exc_info available
            log.warning("Unhandled exception (no sys exc_info available)")
        if kwargs:
            log.warning("Additional error data", **kwargs)

    @staticmethod
    def _exception_to_report(exception: Exception) -> Exception:
        sys_exc = sys.exception()
        if isinstance(sys_exc, Exception):
            exception = sys_exc
        cause = exception.__cause__
        if isinstance(exception, AIRequestFailed) and isinstance(cause, Exception):
            return cause
        return exception

    @staticmethod
    def capture_sentry(exception: Exception) -> str | None:
        # The AI path already captured the provider failure with its model and operation.
        existing_event_id = getattr(exception, "sentry_event_id", None)
        if isinstance(existing_event_id, str):
            return existing_event_id
        if isinstance(exception, AIRequestFailed):
            return ensure_sentry_event_id(exception)
        context = get_ai_error_context(exception)
        if context is not None:
            return capture_ai_error(exception, context)
        return capture_sentry(SophieErrorHandler._exception_to_report(exception))
