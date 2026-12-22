"""Fast conversational path: routing, tone rules and message construction."""
from stonic_agent.conversation import (
    MAX_FAST_CHARS,
    TASK_PREFIX,
    build_messages,
    looks_like_action,
    wants_task,
)


def test_small_talk_stays_on_the_fast_path():
    for text in ["হ্যালো, কেমন আছো?", "তুমি কে? নিজের সম্পর্কে বলো",
                 "what can you do", "আজকের দিনটা কেমন গেল", "ধন্যবাদ ভাই"]:
        assert looks_like_action(text) is False, text


def test_pc_requests_go_to_the_planner():
    for text in ["নোটপ্যাড খুলে hello লিখো", "open chrome and search for weather",
                 "ডাউনলোড ফোল্ডারে ফাইল সেভ করো", "take a screenshot", "এই ফাইলটা ডিলিট করো"]:
        assert looks_like_action(text) is True, text


def test_long_messages_are_treated_as_instructions():
    assert looks_like_action("ক" * (MAX_FAST_CHARS + 1)) is True


def test_task_handoff_prefix_detection():
    assert wants_task("TASK: open notepad") is True
    assert wants_task("  task:   নোটপ্যাড খোলো") is True
    assert wants_task("TASK finished long ago") is False
    assert wants_task("") is False
    assert TASK_PREFIX == "TASK:"


def test_build_messages_keeps_tone_rules_and_trims_history():
    soul = {"name": "Stonic", "identity": "Friendly desktop assistant.", "extra": "Never mention prices."}
    history = [{"role": "user", "content": f"m{i}"} for i in range(12)]
    history.append({"role": "system", "content": "should be ignored"})
    msgs = build_messages(soul, history, "কেমন আছো", ["user likes tea"])

    assert msgs[0]["role"] == "system"
    system = msgs[0]["content"]
    assert "Stonic" in system
    assert "Bangla script" in system            # language rule
    assert "NEVER repeat" in system             # no echoing the user back
    assert "Never mention prices." in system    # soul.extra respected
    assert "user likes tea" in system           # memory injected
    assert msgs[-1] == {"role": "user", "content": "কেমন আছো"}

    body = msgs[1:-1]
    assert len(body) == 8                       # only the last 8 turns
    assert all(m["role"] in ("user", "assistant") for m in body)
    assert body[-1]["content"] == "m11"         # system entry dropped, newest kept


def test_build_messages_works_without_a_soul():
    msgs = build_messages(None, [], "hi")
    assert msgs[0]["role"] == "system" and "Stonic" in msgs[0]["content"]
    assert msgs[1] == {"role": "user", "content": "hi"}
