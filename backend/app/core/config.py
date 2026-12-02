from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    mongo_url: str
    mongo_db: str
    qdrant_url: str
    ollama_host: str
    llm_model: str
    embed_model: str
    embed_dim: int
    qdrant_collection: str = "knowledge"
    api_key:str


settings = Settings()