from pydantic import SecretStr

from app.core.config import Settings


def test_settings_keep_llm_key_secret() -> None:
    settings = Settings(llm_api_key=SecretStr("not-a-real-key"))

    assert "not-a-real-key" not in repr(settings)
    assert settings.llm_api_key.get_secret_value() == "not-a-real-key"
