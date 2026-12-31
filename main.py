import asyncio
import os

from aiohttp import ClientSession
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dotenv import load_dotenv

load_dotenv()

from loguru import logger
from tortoise import Tortoise

from settings import TORTOISE_ORM
from sse.sse import setup_sse
from tasks.relationships import RelationshipManager, recency_checks
from tasks.sessions import SessionManager, compare_active_sessions
from tasks.validity import check_validity, refresh_queue


async def initialize():
    logger.add("main.log", format="{time} {level} {message}", rotation="10 MB")
    logger.info(f"Connecting to database with URL: {os.getenv('DATABASE_URL')}")
    await Tortoise.init(TORTOISE_ORM)
    session = ClientSession()
    scheduler = AsyncIOScheduler()
    session_manager = SessionManager()
    relationship_manager = RelationshipManager()

    logger.info("Adding jobs to scheduler")
    scheduler.add_job(
        compare_active_sessions,
        "interval",
        seconds=10,
        args=[session, session_manager, relationship_manager],
    )
    scheduler.add_job(
        recency_checks, "interval", seconds=15, args=[session, relationship_manager]
    )

    scheduler.add_job(refresh_queue, "interval", hours=24, args=[relationship_manager])
    scheduler.add_job(
        check_validity, "interval", hours=24, args=[session, relationship_manager]
    )

    await refresh_queue(relationship_manager)
    await check_validity(session, relationship_manager)

    logger.info("Starting scheduler")
    scheduler.start()

    try:
        logger.info("Starting SSE")
        await setup_sse(session)
    finally:
        logger.info("Shutting down scheduler")
        scheduler.shutdown()
        await session.close()


if __name__ == "__main__":
    try:
        asyncio.run(initialize())
    except KeyboardInterrupt:
        pass
