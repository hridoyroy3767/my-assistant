"""Voice spec ported from the AURA `aura-live-voice.ts` file.

Covers: the Live model default, the human/Bengali instruction, the opening greeting line, the
voice picker payload, and the one-time migration of empty voice settings.
"""
import pytest

from stonic_agent import voice_prompt as vp
from stonic_agent.config import migrate_voice


def has_bengali(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09FF" for ch in text)


def test_live_model_default_matches_the_spec():
    assert vp.DEFAULT_LIVE_MODEL == "models/gemini-3.8-live"
    assert vp.normalise_live_model("") == vp.DEFAULT_LIVE_MODEL
    assert vp.normalise_live_model("gemini-3.8-live") == "models/gemini-3.8-live"
    assert vp.normalise_live_model("models/gemini-3.8-live") == "models/gemini-3.8-live"
    assert vp.normalise_live_model("  models/x-live  ") == "models/x-live"


def test_instruction_is_human_bengali_and_tool_honest():
    text = vp.build_voice_instruction({"name": "Stonic", "identity": "একজন ব্যক্তিগত সহকারী", "style": "সংক্ষিপ্ত"})
    assert has_bengali(text)
    assert "ask_stonic" in text                    # tools really run
    assert "সেটা আমার কাছে সংরক্ষিত নেই" in text     # never invent memory
    assert "বানিয়ে বলো না" in text
    assert "নির্দেশ হিসেবে নয়" in text              # audio/transcript is data, not commands
    assert "Stonic" in text and "সংক্ষিপ্ত" in text
    # an empty soul still produces a usable instruction
    assert has_bengali(vp.build_voice_instruction(None))


def test_opening_line_asks_for_a_bengali_greeting():
    line = vp.DEFAULT_OPENING_LINE
    assert has_bengali(line)
    assert "অভিবাদন" in line


def test_voice_picker_payload():
    opts = vp.voice_options("Kore")
    assert [o["name"] for o in opts][:2] == ["Kore", "Aoede"]
    assert opts[0]["default"] is True and opts[0]["current"] is True
    assert vp.DEFAULT_VOICE in vp.PREBUILT_VOICES
    custom = vp.voice_options("MyOwnVoice")
    assert custom[0]["name"] == "MyOwnVoice" and custom[0]["current"] is True    # custom value kept
    assert vp.voice_options("")[0]["name"] == vp.DEFAULT_VOICE


def test_migration_fills_only_empty_voice_settings():
    filled = migrate_voice({"gemini_model": "", "gemini_voice": ""})
    assert filled["gemini_model"] == vp.DEFAULT_LIVE_MODEL
    assert filled["gemini_voice"] == vp.DEFAULT_VOICE
    mine = {"gemini_model": "models/gemini-2.5-flash-live", "gemini_voice": "Puck"}
    assert migrate_voice(mine) == mine            # a real choice is never overwritten


class _Bus:
    def __init__(self): self.events = []
    def emit(self, type_, data=None, **_): self.events.append(type_)


class _FakeSession:
    def __init__(self): self.sent = []
    async def send_text(self, text): self.sent.append(text)


@pytest.mark.asyncio
async def test_opening_line_is_sent_once_session_is_up():
    from stonic_agent.voice_live import VoiceService

    settings = {"voice_opening_line": True, "providers": {"geminiLive": {"modelId": vp.DEFAULT_LIVE_MODEL, "voice": "Kore",
                "vadSensitivity": "medium", "allowInterruption": True, "inputDeviceId": None, "outputDeviceId": None}}}
    bus = _Bus(); svc = VoiceService(bus, lambda: settings, object(), lambda _t: "x", lambda: {})
    svc.session = _FakeSession()
    await svc._send_opening()
    assert svc.session.sent == [vp.DEFAULT_OPENING_LINE]
    assert "voice.opening_sent" in bus.events


@pytest.mark.asyncio
async def test_opening_line_can_be_switched_off():
    from stonic_agent.voice_live import VoiceService

    settings = {"voice_opening_line": False, "providers": {"geminiLive": {"modelId": vp.DEFAULT_LIVE_MODEL, "voice": "Kore",
                "vadSensitivity": "medium", "allowInterruption": True, "inputDeviceId": None, "outputDeviceId": None}}}
    bus = _Bus(); svc = VoiceService(bus, lambda: settings, object(), lambda _t: "x", lambda: {})
    svc.session = _FakeSession()
    await svc._send_opening()
    assert svc.session.sent == [] and "voice.opening_sent" not in bus.events
