from __future__ import annotations

from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    project_name: str = 'Neavito API'
    api_v1_prefix: str = '/api/v1'
    secret_key: str = 'change-me'
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    database_url: str = 'postgresql+psycopg2://postgres:ivas55646@localhost:5432/neavito'
    media_root: Path = Path('media')
    media_url: str = '/media'
    cors_origins: List[str] = Field(default_factory=lambda: ['*'])
    default_page_size: int = 20
    max_page_size: int = 100

    @property
    def avatars_dir(self) -> Path:
        return self.media_root / 'avatars'

    @property
    def listings_dir(self) -> Path:
        return self.media_root / 'listings'

    @property
    def temp_dir(self) -> Path:
        return self.media_root / 'temp'


settings = Settings()

for path in (settings.media_root, settings.avatars_dir, settings.listings_dir, settings.temp_dir):
    path.mkdir(parents=True, exist_ok=True)
