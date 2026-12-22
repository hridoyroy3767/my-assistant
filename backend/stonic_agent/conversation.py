"""Fast, human-sounding conversational replies.

The planner (JSON + tool catalogue + several calls) is the right engine for "do something on my
PC", but using it for ordinary talk makes every answer slow and makes the assistant sound like a
form parser that repeats the question back. Short conversational messages take this path instead:
one small streaming call, no tool list, an explicit human tone and a hard rule to answer in the
user's own language and script.
"""
from typing import Iterable

TASK_PREFIX = "TASK:"

# A message that asks for work on the PC must go to the planner, not to small talk.
ACTION_HINTS = (
    # English
    "open", "launch", "close", "click", "double-click", "type", "write", "save", "create", "make",
    "delete", "remove", "move", "rename", "copy", "paste", "search", "find", "download", "upload",
    "install", "uninstall", "run", "start", "stop", "restart", "shutdown", "screenshot", "capture",
    "play", "pause", "send", "email", "schedule", "remind", "task", "file", "folder", "window",
    "browser", "tab", "open up",
    # Bengali (Bangla script)
    "খুল", "খোল", "বন্ধ", "বান", "তৈরি", "লিখ", "লেখ", "চালু", "চালা", "ক্লিক", "কপি", "পেস্ট",
    "ডিলিট", "মুছ", "মুভ", "রিনেম", "সার্চ", "খোঁজ", "খুঁজ", "ডাউনলোড", "আপলোড", "ইনস্টল",
    "স্ক্রিনশট", "চালাও", "দেখাও", "পাঠা", "সেভ", "রিমাইন্ড", "টাস্ক", "ফাইল", "ফোল্ডার",
    "নোটপ্যাড", "ব্রাউজার", "উইন্ডো",
)

MAX_FAST_CHARS = 400     # longer messages are almost always instructions, not small talk

STYLE = """You are {name} — a warm, human-sounding personal assistant that lives on the user's Windows PC.
{identity}

How you talk (these rules win over any habit you have):
- Sound like a real person chatting with a friend: short sentences, everyday words, natural rhythm.
- Reply in the user's language AND script. Bengali must be Bengali in Bangla script (বাংলা অক্ষর), never romanised; keep technical words (API, model, file) in English when that is how people say them.
- NEVER repeat, quote or paraphrase the user's sentence back. No "you asked me to …", no "so you want to …", no canned acknowledgements.
- 1-3 sentences for normal conversation. Go longer only when the user asks for an explanation or detail.
- No lists, headings, emoji or markdown unless the user asks for them. No "As an AI", no "I will now …", no narrating your steps.
- If you do not know something, say so in one plain sentence and say what you would need to find out.
- You cannot touch the PC in this reply. If the user is asking you to DO something on this computer, answer with exactly one line: TASK: <what to do, in the user's language>"""


def looks_like_action(text: str) -> bool:
    """True when the message probably asks the assistant to do something on the PC."""
    t = (text or "").strip().lower()
    if len(t) > MAX_FAST_CHARS:
        return True
    return any(h in t for h in ACTION_HINTS)


def wants_task(reply: str) -> bool:
    """The model was told to answer 'TASK: …' when the request needs the planner."""
    return (reply or "").strip().upper().startswith(TASK_PREFIX)


def build_messages(soul: dict, history: Iterable[dict], text: str, memories: Iterable[str] = ()) -> list[dict]:
    """persona + recent turns + the new message. History is trimmed to keep the call small."""
    soul = soul or {}
    system = STYLE.format(name=soul.get("name") or "Stonic",
                          identity=soul.get("identity") or "A voice-first personal AI assistant on Windows.")
    extra = str(soul.get("extra") or "").strip()
    if extra:
        system += "\n" + extra
    mem = [m for m in memories if str(m).strip()][:4]
    if mem:
        system += "\n\nThings you remember that may be relevant (may be stale):\n" + "\n".join(f"- {m}" for m in mem)
    msgs = [{"role": "system", "content": system}]
    turns = []
    for h in history:
        role = h.get("role")
        if role not in ("user", "assistant"):
            continue
        content = str(h.get("content") or "").strip()[:1200]
        if content:
            turns.append({"role": role, "content": content})
    msgs.extend(turns[-8:])
    msgs.append({"role": "user", "content": text})
    return msgs
