"""Compatibility guarantees for the provider-neutral chat client.

Two real-world failures are pinned here:

1. Google's OpenAI-compatibility layer lists model ids as ``models/<name>`` while its chat
   endpoint expects ``<name>``. Both spellings must work, otherwise either the model list is
   rejected ("not listed") or the chat call returns 404 (model not found).
2. Thinking models count reasoning tokens against ``max_tokens``, so a JSON answer can be
   truncated. ``chat_json`` must retry once with a larger budget instead of failing the plan.
"""
import pytest

from stonic_agent.config import DEFAULT_SETTINGS
from stonic_agent.models.provider import ModelClient, ProviderError, _norm_model


def settings(**over):
    s = dict(DEFAULT_SETTINGS)
    s.update({"provider_base_url": "https://example.test/v1", "primary_model": "m", "sub_model": ""})
    s.update(over)
    return lambda: s


def test_norm_model_strips_only_the_models_prefix():
    assert _norm_model("models/gemini-2.5-flash") == "gemini-2.5-flash"
    assert _norm_model("  gemini-2.5-flash  ") == "gemini-2.5-flash"
    assert _norm_model("nvidia/llama-3.1-nemotron") == "nvidia/llama-3.1-nemotron"   # untouched
    assert _norm_model("") == ""


@pytest.mark.parametrize("typed", ["gemini-2.5-flash", "models/gemini-2.5-flash"])
def test_cfg_sends_the_bare_model_id(typed):
    c = ModelClient(settings(primary_model=typed), "primary")
    base, model, timeout = c._cfg()
    assert base == "https://example.test/v1"      # trailing slash removed
    assert model == "gemini-2.5-flash"
    assert timeout == DEFAULT_SETTINGS["request_timeout_s"]


@pytest.mark.asyncio
@pytest.mark.parametrize("typed", ["gemini-2.5-flash", "models/gemini-2.5-flash"])
async def test_health_accepts_prefixed_or_bare_model(monkeypatch, typed):
    c = ModelClient(settings(primary_model=typed), "primary")

    async def fake_models():
        return ["models/gemini-2.5-flash", "models/gemini-2.5-pro"]

    monkeypatch.setattr(c, "list_models", fake_models)
    monkeypatch.setattr("stonic_agent.models.provider.get_secret", lambda name: "test-key")
    health = await c.health()
    assert health["ok"] is True, health


@pytest.mark.asyncio
async def test_chat_json_retries_with_a_bigger_budget(monkeypatch):
    c = ModelClient(settings(), "primary")
    seen: list[int] = []

    async def fake_chat(messages, *, json_mode=False, max_tokens=2048, **kw):
        seen.append(max_tokens)
        if len(seen) == 1:
            raise ProviderError("bad_output", "Model did not return valid JSON")
        return '{"kind": "reply", "text": "ok"}'

    monkeypatch.setattr(c, "chat", fake_chat)
    out = await c.chat_json([{"role": "user", "content": "hi"}], max_tokens=2500)
    assert out["kind"] == "reply"
    assert seen == [2500, 5000], seen


@pytest.mark.asyncio
async def test_chat_json_does_not_retry_other_errors(monkeypatch):
    c = ModelClient(settings(), "primary")

    async def fake_chat(messages, **kw):
        raise ProviderError("auth", "bad key", 401)

    monkeypatch.setattr(c, "chat", fake_chat)
    with pytest.raises(ProviderError) as err:
        await c.chat_json([{"role": "user", "content": "hi"}])
    assert err.value.kind == "auth"
