from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_path: str = "data/casino.db"
    jwt_secret: str = "change-me-in-production-32-chars-min!"
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24
    start_balance: int = 1000
    max_balance: int = 10_000_000
    min_stake: int = 10
    max_stake: int = 200_000
    bot_token: str = ""
    telegram_auth_max_age_seconds: int = 600
    demo_mode: bool = True
    data_dir: str = "data"

    model_config = {"env_prefix": "CASINO_", "env_file": ".env"}


settings = Settings()
