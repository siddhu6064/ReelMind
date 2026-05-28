"""
ARQ Job Worker — production configuration with monthly reset cron.
"""
from arq.connections import RedisSettings
from arq import cron

from app.config import settings
from app.workers.process_note import process_note_job
from app.workers.monthly_reset import reset_monthly_usage


async def startup(ctx: dict) -> None:  # type: ignore[type-arg]
    from app.database import connect_db
    await connect_db()


async def shutdown(ctx: dict) -> None:  # type: ignore[type-arg]
    from app.database import close_db
    await close_db()


class WorkerSettings:
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    functions = [process_note_job]
    cron_jobs = [
        # Run on the 1st of every month at 00:00 UTC
        cron(reset_monthly_usage, month={1,2,3,4,5,6,7,8,9,10,11,12}, day={1}, hour={0}, minute={0}),
    ]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 10
    job_timeout = 360
    keep_result = 86400
    retry_jobs = True
    max_tries = 3
    poll_delay = 0.5
    queue_read_limit = 5
