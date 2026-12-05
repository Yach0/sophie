from sophie_bot.db.models.ai.ai_catalog import AIProviderKind
from src.telegram.modules.ai.utils.models.ai_catalog import CatalogModel, CatalogProvider
from src.telegram.modules.ai.utils.models.ai_model_factory import _build_openai_settings, _build_openrouter_settings


def _model(extra_params: dict[str, object] | None, *, supports_reasoning: bool = True) -> CatalogModel:
    provider = CatalogProvider("provider", AIProviderKind.openrouter, None, "key")
    return CatalogModel("model", provider, "model", supports_reasoning, extra_params)


def test_openrouter_settings_preserve_dynamic_params_and_override_default() -> None:
    params = {"openrouter_reasoning": {"effort": "high"}, "provider_extension": {"option": True}}
    assert _build_openrouter_settings(_model(params), "medium") == params
    assert _build_openrouter_settings(None, None) == {"openrouter_reasoning": {"effort": "low"}}
    assert _build_openrouter_settings(_model(None, supports_reasoning=False), None) is None


def test_openai_settings_preserve_dynamic_params_without_aliasing() -> None:
    params = {"temperature": 0.5, "provider_extension": {"option": True}}
    settings = _build_openai_settings(_model(params))
    assert settings == params
    assert settings is not params
    assert _build_openai_settings(_model(None)) is None
