import structlog
from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient

from app.config import settings
from app.models.collection import CollectionDocument
from app.models.job import JobDocument
from app.models.note import NoteDocument
from app.models.user import UserDocument

logger = structlog.get_logger(__name__)

_client: AsyncIOMotorClient | None = None  # type: ignore[type-arg]


async def connect_db() -> None:
    """Initialize MongoDB connection and Beanie ODM."""
    global _client

    logger.info("connecting_to_mongodb", db=settings.mongodb_db_name)

    _client = AsyncIOMotorClient(
        settings.mongodb_url,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
        socketTimeoutMS=30000,
        maxPoolSize=50,
        minPoolSize=5,
    )

    db = _client[settings.mongodb_db_name]

    await init_beanie(
        database=db,
        document_models=[
            NoteDocument,
            CollectionDocument,
            UserDocument,
            JobDocument,
        ],
    )

    logger.info("mongodb_connected", db=settings.mongodb_db_name)


async def close_db() -> None:
    """Close MongoDB connection gracefully."""
    global _client
    if _client:
        _client.close()
        _client = None
        logger.info("mongodb_disconnected")


async def ping_db() -> bool:
    """Return True if MongoDB is reachable."""
    try:
        if _client is None:
            return False
        await _client.admin.command("ping")
        return True
    except Exception:
        return False
