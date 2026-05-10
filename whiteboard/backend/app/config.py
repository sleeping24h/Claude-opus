from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://wb:wb@postgres:5432/wb"
    redis_url: str = "redis://redis:6379/0"
    cors_origins: str = "*"

    # Snapshot is taken every N ops to bound replay time on reconnect.
    snapshot_every_n_ops: int = 200

    # History retained per room (older ops are compacted into snapshots).
    max_ops_per_room: int = 10_000

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()
