from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    # IBM Cloud
    CLOUD_MODE: str = "FREE_ONLY"
    IBM_WATSONX_API_KEY: str = ""
    IBM_WATSONX_URL: str = "https://us-south.ml.cloud.ibm.com"
    IBM_WATSONX_PROJECT_ID: str = ""
    IBM_WATSONX_MODEL_ID: str = "meta-llama/llama-3-3-70b-instruct"
    IBM_NLU_API_KEY: str = ""
    IBM_NLU_URL: str = "https://api.us-south.natural-language-understanding.watson.cloud.ibm.com"

    # Database
    DATABASE_URL: str = "sqlite:///./intellishop.db"

    # Security
    SECRET_KEY: str = "CHANGE_THIS_SECRET_KEY_IN_PRODUCTION_32CHARS"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Storage
    UPLOAD_DIR: str = "./uploads"
    MAX_IMAGE_SIZE_MB: int = 5

    # Free-tier protection limits
    MAX_SEARCH_RESULTS: int = 20
    MAX_PRODUCT_COMPARISON: int = 5
    MAX_RETRIES: int = 3
    CACHE_ENABLED: bool = True
    DEMO_MODE: bool = False

    # CORS
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def get_allowed_origins(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]


settings = Settings()

# Cost guardrail service registry
ALLOWED_SERVICES = {
    "watsonx_ai": {
        "enabled": bool(settings.IBM_WATSONX_API_KEY),
        "plan": "lite",
        "monthly_token_limit": 50000,
        "requires_verification": True,
        "note": "IBM watsonx.ai Lite plan — REQUIRES VERIFICATION in your IBM Cloud account",
    },
    "watson_nlu": {
        "enabled": bool(settings.IBM_NLU_API_KEY),
        "plan": "lite",
        "monthly_item_limit": 30000,
        "requires_verification": True,
        "note": "IBM Watson NLU Lite plan (~30,000 items/month) — REQUIRES VERIFICATION",
    },
    "sqlite": {
        "enabled": True,
        "plan": "local",
        "monthly_cost": 0,
        "note": "Local SQLite — zero cost",
    },
    "local_storage": {
        "enabled": True,
        "plan": "local",
        "monthly_cost": 0,
        "note": "Local filesystem storage — zero cost",
    },
}


def is_service_allowed(service_name: str) -> bool:
    """Check if a service is allowed under the current CLOUD_MODE policy."""
    if settings.CLOUD_MODE == "FREE_ONLY":
        svc = ALLOWED_SERVICES.get(service_name, {})
        return svc.get("enabled", False)
    return True


def get_service_info(service_name: str) -> dict:
    return ALLOWED_SERVICES.get(service_name, {"enabled": False})
