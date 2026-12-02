from __future__ import annotations

import asyncio

from pymongo.errors import PyMongoError

from sophie_bot.db.models.spam_match import SpamMatchModel
from sophie_bot.modules.antispam.provider import (
    ProtectionUnavailable,
    ProtectionVerdict,
    ProviderCapability,
    ProviderOrigin,
    ThreatCategory,
)
from sophie_bot.utils.feature_flags import FeatureType
from sophie_bot.utils.logger import log
from sophie_bot.utils.spam_classifier import match_spam


class UssrProvider:
    source_id = "ussr"
    display_name = "USSR"
    description = "Built-in local spam text classifier"
    origin = ProviderOrigin.BUILTIN
    capabilities = ProviderCapability.CONTENT_SCAN
    feature_flag: FeatureType = "antispam_ussr"
    content_scan_feature_flag = None
    attribution_url: str | None = None

    async def check_user(self, user_tid: int) -> ProtectionVerdict:
        raise NotImplementedError

    async def scan_content(
        self, text: str, user_tid: int, *, chat_tid: int, links: tuple[str, ...] = ()
    ) -> ProtectionVerdict:
        try:
            spam_probability = await asyncio.to_thread(match_spam, text, links)
        except (OSError, ValueError) as error:
            log.debug("USSR classifier unavailable", error=str(error))
            raise ProtectionUnavailable from None

        if spam_probability is None:
            return ProtectionVerdict(self.source_id, False)

        log.info(
            "Spam detection match",
            text=text,
            spam_probability=spam_probability,
            nsfw_probability=0.0,
        )
        try:
            await SpamMatchModel(
                text=text,
                spam_probability=spam_probability,
                nsfw_probability=0.0,
                chat_tid=chat_tid,
            ).insert()
        except PyMongoError as error:
            log.warning("Could not persist USSR spam match", error=str(error))

        return ProtectionVerdict(
            self.source_id,
            True,
            (ThreatCategory.SPAM,),
            risk_score=spam_probability,
            raw_metadata={
                "spam_probability": spam_probability,
                "nsfw_probability": 0.0,
            },
        )

    async def sync_bulk(self) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        return None
