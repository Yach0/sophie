from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import UTC, datetime
from functools import partial

from src.shared.config import CONFIG
from src.shared.services.health import HEARTBEAT_INTERVAL_SECONDS, write_heartbeat_guarded
from src.telegram.modules import track_scheduler_callback
from src.telegram.runtime import build_scheduler_runtime
from src.telegram.startup import initialize_scheduler_mode


async def _scheduler_main() -> None:
    async with build_scheduler_runtime() as runtime:
        await initialize_scheduler_mode(runtime)
        runtime.scheduler.add_job(
            track_scheduler_callback(
                partial(
                    write_heartbeat_guarded,
                    CONFIG.mode,
                    redis=runtime.services.redis,
                ),
                runtime.services,
            ),
            "interval",
            seconds=HEARTBEAT_INTERVAL_SECONDS,
            jobstore="ram",
            next_run_time=datetime.now(UTC),
        )
        runtime.scheduler.start()
        try:
            await asyncio.Event().wait()
        finally:
            runtime.scheduler.shutdown(wait=True)
            await asyncio.sleep(0)


def start_scheduler_mode() -> None:
    if CONFIG.dev_reload:
        from sophie_bot.utils.dev_runner import run_with_reload

        run_with_reload("scheduler")
        return
    with suppress(KeyboardInterrupt, SystemExit):
        asyncio.run(_scheduler_main())
