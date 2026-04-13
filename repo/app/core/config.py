from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from cryptography.fernet import Fernet

class Settings(BaseSettings):
    PROJECT_NAME: str
    API_V1_STR: str
    DATABASE_URL: str
    SYNC_DATABASE_URL: str
    
    # Security Settings
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_DURATION_MINUTES: int = 30
    DATA_ENCRYPTION_KEY: str
    ENFORCE_HTTPS: bool = True

    @field_validator("DATA_ENCRYPTION_KEY")
    @classmethod
    def validate_data_encryption_key(cls, v: str) -> str:
        s = (v or "").strip()
        if not s:
            raise ValueError(
                "DATA_ENCRYPTION_KEY must be set. Generate a Fernet key with "
                "`python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"` "
                "and put it in .env (see repo/.env.example)."
            )
        try:
            Fernet(s.encode("utf-8"))
        except Exception as exc:
            raise ValueError(
                "DATA_ENCRYPTION_KEY is invalid. It must be a valid Fernet key."
            ) from exc
        return s
    
    # Attachment Security Limits
    MAX_FILE_SIZE_BYTES: int = 20 * 1024 * 1024  # 20 MB per validation mapping
    ALLOWED_MIME_TYPES: list[str] = ["application/pdf", "image/jpeg", "image/png"]
    STORAGE_BASE_PATH: str = "/storage/attachments"
    
    # Strictly pull configuration from the environment, ensuring zero hardcoding
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

settings = Settings()
