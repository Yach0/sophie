from collections.abc import Sequence
from dataclasses import replace
from re import Pattern
from typing import TypeAlias, cast

from aiogram import Bot
from aiogram.filters import BaseFilter
from aiogram.filters.command import CommandException, CommandObject
from aiogram.types import Chat, Message, MessageEntity
from magic_filter import MagicFilter

from sophie_bot.config import CONFIG
from src.telegram.utils.command_names import normalize_command_name

CMD_TYPE: TypeAlias = str | Pattern  # noqa: UP040


class CMDFilter(BaseFilter):
    """Our alternative of command filter."""

    def __init__(
        self,
        cmd: Sequence[CMD_TYPE] | CMD_TYPE,
        prefix: str = CONFIG.commands_prefix,
        ignore_case: bool = CONFIG.commands_ignore_case,
        ignore_mention: bool = CONFIG.commands_ignore_mention,
        ignore_code: bool = CONFIG.commands_ignore_code,
        ignore_forwarded: bool = CONFIG.commands_ignore_forwarded,
        allow_caption: bool = False,
        magic: MagicFilter | None = None,
    ):
        self.cmd = (cmd,) if type(cmd) is str else cmd
        self.prefix = prefix
        self.ignore_case = ignore_case
        self.ignore_mention = ignore_mention
        self.ignore_code = ignore_code
        self.ignore_forwarded = ignore_forwarded
        self.allow_caption = allow_caption
        self.magic = magic

    @staticmethod
    def extract_command(text: str) -> CommandObject:
        # First step: separate command with arguments
        # "/command@mention arg1 arg2" -> "/command@mention", ["arg1 arg2"]
        # Otty changes: split only by one space!
        full_command, *args = text.split(" ", maxsplit=1)

        if not full_command:
            raise CommandException("empty command")

        # Separate command into valuable parts
        # "/command@mention" -> "/", ("command", "@", "mention")
        prefix, (command, _, mention) = full_command[0], full_command[1:].partition("@")
        return CommandObject(
            prefix=prefix,
            command=command,
            mention=mention,
            args=args[0] if args else None,
        )

    def validate_prefix(self, command: CommandObject) -> None:
        if command.prefix not in self.prefix:
            raise CommandException("Invalid command prefix")

    async def validate_mention(self, bot: Bot, command: CommandObject) -> None:
        if command.mention and not self.ignore_mention:
            me = await bot.me()
            if me.username and command.mention.lower() != me.username.lower():
                raise CommandException("Mention did not match")

    def validate_command(self, command: CommandObject) -> CommandObject:
        for allowed_command in cast(Sequence[CMD_TYPE], self.cmd):
            # Command can be presented as regexp pattern or raw string
            # then need to validate that in different ways
            if isinstance(allowed_command, Pattern):  # Regexp
                if result := allowed_command.match(command.command):
                    return replace(command, regexp_match=result)
            else:
                # Normalize only literal matching; expose the matched registered spelling.
                command_name = normalize_command_name(command.command, ignore_case=self.ignore_case)
                allowed_name = normalize_command_name(allowed_command, ignore_case=self.ignore_case)
                if command_name == allowed_name:
                    return replace(command, command=allowed_command)
        raise CommandException("Command did not match pattern")

    def do_magic(self, command: CommandObject) -> None:
        if self.magic and not self.magic.resolve(command):
            raise CommandException("Rejected via magic filter")

    async def parse_command(self, text: str, bot: Bot) -> CommandObject:
        """Extract command from the text and validate"""
        command = self.extract_command(text)
        self.validate_prefix(command=command)
        await self.validate_mention(bot=bot, command=command)
        command = self.validate_command(command)
        self.do_magic(command=command)
        return command

    @staticmethod
    def check_mono(entities: list[MessageEntity]) -> bool:
        return any(ent.offset == 0 and ent.type in {"code", "pre"} for ent in entities)

    async def __call__(  # ty: ignore[incompatible-mutable-override]
        self,
        message: Message,
        bot: Bot,
        event_chat: Chat,
    ) -> bool | dict[str, CommandObject]:
        text = (message.text or message.caption) if self.allow_caption else message.text
        if not text:
            return False

        if self.ignore_forwarded and message.forward_from:
            return False

        entities = message.entities if message.text else message.caption_entities
        if entities and self.ignore_code and self.check_mono(entities):
            return False

        try:
            return {"command": await self.parse_command(text=text, bot=bot)}
        except CommandException:
            return False

    class Config:
        arbitrary_types_allowed = True
