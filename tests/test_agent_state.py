from agent.state import AgentSession
from test_agent import agent, turn


def test_followup_isolation_reset_and_complete_turn_trim():
    session = AgentSession()
    runner, llm = agent([turn("Answer")]*8)
    for index in range(8):
        result = runner.run(f"Goal {index}", session)
        assert result.metrics.llm_requests == 1
    assert len(session.turns) == 6 and len(session.chat) == 12
    assert len(llm.generate.call_args.kwargs["contents"]) == 13
    assert AgentSession().history() == []
    session.reset()
    assert not session.history() and not session.chat
