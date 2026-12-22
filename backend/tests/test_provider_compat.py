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


# ---- 429 / 503 handling and actionable errors -------------------------------------------------------

from stonic_agent.config import DEFAULT_SETTINGS as _DS, OLD_DEFAULT_LANGUAGE, migrate_soul
from stonic_agent.models.provider import (
    _JSON_MODE_BLOCKED,
    ProviderError as _PE,
    _build_body,
    _friendly,
    _retry_delay,
)


def test_retry_delay_respects_retry_after_and_caps():
    assert _retry_delay(0) == 1                 # 2**0
    assert _retry_delay(3) == 8                 # 2**3
    assert _retry_delay(9) == 8                 # capped by the exponential ceiling
    assert _retry_delay(0, 27) == 20            # never below Retry-After, but capped at 20 s
    assert _retry_delay(0, None) == 1


def test_error_carries_retry_after():
    err = _PE("rate_limit", "quota", 429, 12.0)
    assert (err.kind, err.status, err.retry_after) == ("rate_limit", 429, 12.0)


def test_friendly_message_explains_what_to_do():
    msg = _friendly("rate_limit", '{"error":"quota"}')
    assert msg.startswith("The provider is rate limiting")
    assert '{"error":"quota"}' in msg
    assert _friendly("weird", "raw") == "raw"       # unknown kinds stay untouched


def test_json_mode_is_dropped_for_a_model_that_rejected_it(monkeypatch):
    monkeypatch.setattr("stonic_agent.models.provider._JSON_MODE_BLOCKED", set())
    from stonic_agent.models import provider as prov

    body = prov._build_body("https://x/v1", "m", [], temperature=0, max_tokens=10, json_mode=True, stream=False)
    assert body["response_format"] == {"type": "json_object"}

    prov._JSON_MODE_BLOCKED.add(("https://x/v1", "m"))     # provider said 400 once
    body = prov._build_body("https://x/v1", "m", [], temperature=0, max_tokens=10, json_mode=True, stream=False)
    assert "response_format" not in body
    # a different model on the same endpoint is still tried with JSON mode
    body = prov._build_body("https://x/v1", "other", [], temperature=0, max_tokens=10, json_mode=True, stream=False)
    assert "response_format" in body


# ---- language upgrade for existing installs ---------------------------------------------------------

def test_old_default_language_is_upgraded():
    soul = migrate_soul({"name": "Stonic", "language": OLD_DEFAULT_LANGUAGE})
    assert soul["language"] == _DS["soul"]["language"]
    assert "Bengali" in soul["language"]
    assert soul["name"] == "Stonic"


def test_a_users_own_language_choice_is_never_overwritten():
    mine = {"language": "always answer in Bengali"}
    assert migrate_soul(mine) == mine
    assert migrate_soul(None) == {}


def test_planner_prompt_contains_the_language_rule():
    from stonic_agent.planner import REPLAN, SYSTEM
    assert "SAME language and script" in SYSTEM
    assert "Bangla script" in SYSTEM
    assert "language" in REPLAN.lower()
