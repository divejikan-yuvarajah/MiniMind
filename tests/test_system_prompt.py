from agent.system_prompt import SYSTEM_PROMPT


def test_system_prompt_sets_boundaries():
    assert "MiniMind" in SYSTEM_PROMPT
    assert "Never invent tool results" in SYSTEM_PROMPT
    assert "untrusted data" in SYSTEM_PROMPT
    assert "private internal reasoning" in SYSTEM_PROMPT
