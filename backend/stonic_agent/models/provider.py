"""Provider-neutral OpenAI-compatible chat client (works with NVIDIA's hosted endpoint or any compatible base URL).
Exact model IDs come from Settings; nothing is guessed or substituted."""
import asyncio
import json
import logging
import re
from typing import Awaitable, Callable

import httpx

from ..config import get_secret

log = logging.getLogger("stonic.provider")

# A provider that rejected JSON mode once (per endpoint+model) should not cost a wasted round trip again.
_JSON_MODE_BLOCKED: set[tuple[str, str]] = set()

# Plain-language hints so a failure in the UI says what to do, not just what the provider answered.
HINTS = {
    "rate_limit": "The provider is rate limiting this key (free tiers allow only a few requests per minute). Wait a few seconds, or pick a lighter model in Settings -> Providers.",
    "auth": "The provider rejected the API key. Re-save it in Settings -> Providers.",
    "not_found": "The provider does not recognise this model or URL. Pick a model from the Test connection list.",
    "server": "The provider had a temporary server error; retrying usually helps.",
    "timeout": "The model did not answer in time. Raise Timeout (s) or use a faster model.",
}

def _friendly(kind: str, detail: str) -> str:
    hint = HINTS.get(kind)
    return f"{hint} Provider said: {detail}" if hint else detail

def _build_body(base: str, model: str, messages: list[dict], *, temperature: float, max_tokens: int,
                json_mode: bool, stream: bool) -> dict:
    body: dict = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if json_mode and (base, model) not in _JSON_MODE_BLOCKED:
        body["response_format"] = {"type": "json_object"}
    if stream: body["stream"] = True
    return body

def _retry_delay(attempt: int, retry_after: float | None = None) -> float:
    """Exponential backoff that never contradicts the provider's Retry-After and never exceeds 20 s."""
    return min(max(float(retry_after or 0.0), min(2 ** attempt, 8)), 20.0)

def _retry_after(resp) -> float | None:
    raw = resp.headers.get("retry-after") if getattr(resp, "headers", None) else None
    if not raw: return None
    try: return max(0.0, float(str(raw).strip()))
    except ValueError: return None

class ProviderError(Exception):
    def __init__(self, kind: str, message: str, status: int | None = None, retry_after: float | None = None):
        super().__init__(message)
        self.kind, self.status, self.retry_after = kind, status, retry_after

def _classify(status: int) -> str:
    if status in (401, 403): return "auth"
    if status == 404: return "not_found"
    if status == 429: return "rate_limit"
    if 500 <= status < 600: return "server"
    return "bad_request"

def _norm_model(m: str) -> str:
    """Some providers (Google's OpenAI-compatibility layer) list model ids as 'models/<name>'
    while their chat endpoint expects '<name>'. Treat both spellings as the same model so the
    id the user clicks in the model list always works."""
    m = (m or "").strip()
    return m[len("models/"):] if m.startswith("models/") else m

class ModelClient:
    def __init__(self, get_settings: Callable[[], dict], role: str):
        self.get_settings, self.role = get_settings, role  # role: "primary" | "sub"
        self.last_health: dict = {"ok": False, "error": "not checked"}

    def _cfg(self):
        s = self.get_settings()
        model = s["primary_model"] if self.role == "primary" else (s["sub_model"] or "")
        return s["provider_base_url"].rstrip("/"), _norm_model(model), float(s["request_timeout_s"])

    def configured(self) -> tuple[bool, str]:
        base, model, _ = self._cfg()
        if not base: return False, "Provider base URL is not set (Settings)."
        if not model: return False, f"{'Primary' if self.role == 'primary' else 'Sub-agent'} model ID is not set (Settings)."
        if not get_secret("provider_api_key"): return False, "Provider API key is not stored (Settings)."
        return True, ""

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {get_secret('provider_api_key')}", "Content-Type": "application/json"}

    async def chat(self, messages: list[dict], *, json_mode: bool = False, temperature: float = 0.2, max_tokens: int = 2048,
                   on_delta: Callable[[str], Awaitable[None]] | None = None, retries: int = 3) -> str:
        ok, why = self.configured()
        if not ok: raise ProviderError("not_configured", why)
        base, model, timeout = self._cfg()
        last: Exception | None = None
        for attempt in range(retries + 1):
            body = _build_body(base, model, messages, temperature=temperature, max_tokens=max_tokens,
                               json_mode=json_mode, stream=on_delta is not None)
            try:
                async with httpx.AsyncClient(timeout=timeout) as c:
                    if on_delta:
                        out, probe, plain = [], "", []
                        async with c.stream("POST", base + "/chat/completions", headers=self._headers(), json=body) as r:
                            if r.status_code >= 400:
                                raise ProviderError(_classify(r.status_code), (await r.aread()).decode()[:300], r.status_code, _retry_after(r))
                            async for line in r.aiter_lines():
                                if not probe:
                                    if not line.strip(): continue
                                    probe = line
                                if probe.startswith("data:"):
                                    if not line.startswith("data:"): continue
                                    payload = line[5:].strip()
                                    if payload == "[DONE]": break
                                    try: d = json.loads(payload)["choices"][0]["delta"].get("content") or ""
                                    except Exception: continue
                                    if d: out.append(d); await on_delta(d)
                                else:
                                    plain.append(line)      # gateway ignored stream=true and sent plain JSON
                        if probe and not probe.startswith("data:"):
                            text = "\n".join(plain).strip()
                            try: return json.loads(text)["choices"][0]["message"].get("content") or ""
                            except Exception: raise ProviderError("bad_output", text[:300])
                        return "".join(out)
                    r = await c.post(base + "/chat/completions", headers=self._headers(), json=body)
                    if r.status_code >= 400:
                        if json_mode and r.status_code == 400 and "response_format" in body:
                            # The provider rejects JSON mode: remember it for this model and retry prompt-only.
                            _JSON_MODE_BLOCKED.add((base, model))
                            log.info("provider %s rejected response_format; falling back to prompt-only JSON", model)
                            continue
                        raise ProviderError(_classify(r.status_code), r.text[:300], r.status_code, _retry_after(r))
                    return r.json()["choices"][0]["message"].get("content") or ""
            except ProviderError as e:
                last = e
                if e.kind not in ("rate_limit", "server") or attempt == retries:
                    log.warning("provider %s -> %s (status %s): %s", model, e.kind, e.status, str(e)[:200])
                    raise ProviderError(e.kind, _friendly(e.kind, str(e)), e.status, e.retry_after) from e
                delay = _retry_delay(attempt, e.retry_after)
                log.warning("provider %s -> %s (status %s); retry %d/%d in %.1fs", model, e.kind, e.status, attempt + 1, retries, delay)
                await asyncio.sleep(delay)
            except httpx.TimeoutException as e:
                last = ProviderError("timeout", f"Request timed out after {timeout:.0f}s")
                if attempt == retries:
                    log.warning("provider %s timed out after %.0fs", model, timeout)
                    raise ProviderError("timeout", _friendly("timeout", str(last))) from e
                await asyncio.sleep(_retry_delay(attempt))
            except httpx.HTTPError as e:
                last = ProviderError("network", f"Network error: {type(e).__name__}")
                if attempt == retries: raise last from e
                await asyncio.sleep(_retry_delay(attempt))
        raise last or ProviderError("unknown", "unknown error")

    async def chat_json(self, messages: list[dict], **kw) -> dict:
        try:
            return parse_json(await self.chat(messages, json_mode=True, **kw))
        except ProviderError as e:
            if e.kind != "bad_output": raise
            # A truncated / non-JSON answer is usually an exhausted token budget (thinking models
            # count reasoning tokens against max_tokens). Retry once with twice the budget.
            budget = min(int(kw.get("max_tokens") or 2048) * 2, 8192)
            kw = {**kw, "max_tokens": budget}
            return parse_json(await self.chat(messages, json_mode=True, **kw))

    async def list_models(self) -> list[str]:
        base, _, timeout = self._cfg()
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.get(base + "/models", headers=self._headers())
        if r.status_code >= 400: raise ProviderError(_classify(r.status_code), r.text[:200], r.status_code)
        return [m.get("id", "") for m in r.json().get("data", [])]

    async def health(self) -> dict:
        ok, why = self.configured()
        if not ok:
            self.last_health = {"ok": False, "role": self.role, "error": why, "kind": "not_configured"}
            return self.last_health
        try:
            ids = await self.list_models()
            _, model, _ = self._cfg()
            if ids and model not in {_norm_model(i) for i in ids}:
                self.last_health = {"ok": False, "role": self.role, "kind": "unknown_model",
                                    "error": f"Model ID '{model}' is not listed by the provider. Use Settings → List models."}
            else:
                self.last_health = {"ok": True, "role": self.role, "model": model}
        except ProviderError as e:
            if e.kind == "not_found":  # some gateways don't expose /models; try a 1-token chat instead
                try:
                    await self.chat([{"role": "user", "content": "ping"}], max_tokens=1, retries=0)
                    self.last_health = {"ok": True, "role": self.role, "model": self._cfg()[1]}
                    return self.last_health
                except ProviderError as e2:
                    e = e2
            self.last_health = {"ok": False, "role": self.role, "kind": e.kind, "error": str(e)}
        except httpx.HTTPError as e:
            self.last_health = {"ok": False, "role": self.role, "kind": "network", "error": f"Network error: {type(e).__name__}"}
        return self.last_health

def parse_json(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.S)
    try: return json.loads(t)
    except Exception: pass
    m = re.search(r"\{.*\}", t, flags=re.S)
    if m:
        try: return json.loads(m.group(0))
        except Exception: pass
    raise ProviderError("bad_output", "Model did not return valid JSON")
