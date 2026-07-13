from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    bot_token: str
    channel_id: int
    initial_admin_ids: str = ""

    database_url: str
    redis_url: str = "redis://localhost:6379/0"

    storage_backend: str = "local"  # "local" or "s3"
    local_media_path: str = "./media"
    s3_endpoint_url: str = ""
    s3_bucket: str = ""
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_region: str = ""

    web_base_url: str = "http://localhost:8000"
    site_name: str = "Gadget Market Minsk"

    bot_api_url: str = "https://api.telegram.org"
    nbrb_api_url: str = "https://api.nbrb.by/exrates/rates/431?parammode=1"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @property
    def admin_ids(self) -> list[int]:
        if not self.initial_admin_ids:
            return []
        return [int(x.strip()) for x in self.initial_admin_ids.split(",")]


settings = Settings()  # type: ignore[call-arg]
