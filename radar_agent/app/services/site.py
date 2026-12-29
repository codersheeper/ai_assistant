"""Redis-backed radar site query service."""
import redis
from redis import Redis
from ..config import RedisSettings


class SiteQueryService:
    def __init__(self, settings: RedisSettings, client: Redis | None = None) -> None:
        self.settings = settings
        self.client = client or redis.Redis(
            host=settings.host,
            port=settings.port,
            db=settings.db,
            username=settings.username,
            password=settings.password,
            socket_timeout=settings.timeout,
            decode_responses=True,
        )

    def query_sites(self) -> list[str]:
        return ["Z9571", "Z9572", "Z9573"]
