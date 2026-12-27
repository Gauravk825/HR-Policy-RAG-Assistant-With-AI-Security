"""Offline tests of the security flow, using fake parts — no keys, no network.

Run:  python -m pytest tests
"""

import os

os.environ["LANGSMITH_TRACING"] = "false"  # keep test runs out of LangSmith

from langchain_core.documents import Document

from hr_assistant import config, pipeline
from hr_assistant.security import guardrails
from hr_assistant.retrieval import reranker
from hr_assistant.agent import tools


class FakeStore:
    def __init__(self, docs):
        self.docs, self.filters = docs, None

    def search(self, query, k, filter_categories=None):
        self.filters = filter_categories
        return self.docs[:k]


class FakeCache:
    def __init__(self, hit=None):
        self.hit, self.stored = hit, []

    def lookup(self, question):
        return self.hit

    def store(self, question, answer):
        self.stored.append((question, answer))


class FakeAgent:
    """Stands in for the LangChain agent: counts calls, records memory writes."""

    def __init__(self, answer="18 days"):
        self.answer, self.calls, self.updates = answer, 0, []

    def invoke(self, payload, config=None):
        self.calls += 1
        message = type("Msg", (), {"text": self.answer, "id": "m1"})()
        return {"messages": [message]}

    def get_state(self, config):
        return None

    def update_state(self, config, values):
        self.updates.append(values)


def allow(text):
    return True, "ok"


def block(text):
    return False, "no"


def _run(agent, cache, screen_input=allow, screen_output=allow):
    return pipeline.ask(agent, cache, "q", screen_input=screen_input, screen_output=screen_output)


def test_blocked_input_never_reaches_agent():
    agent, cache = FakeAgent(), FakeCache()
    assert _run(agent, cache, screen_input=block) == pipeline.INPUT_BLOCKED_MESSAGE
    assert agent.calls == 0 and cache.stored == []


def test_cache_hit_skips_agent():
    agent = FakeAgent()
    assert _run(agent, FakeCache(hit="cached")) == "cached"
    assert agent.calls == 0


def test_blocked_output_is_not_cached():
    agent, cache = FakeAgent(), FakeCache()
    assert _run(agent, cache, screen_output=block) == pipeline.OUTPUT_BLOCKED_MESSAGE
    assert cache.stored == [] and agent.updates  # the answer was overwritten in memory


def test_good_answer_is_cached():
    cache = FakeCache()
    assert _run(FakeAgent(), cache) == "18 days"
    assert cache.stored == [("q", "18 days")]


class AgentWithHistory(FakeAgent):
    def get_state(self, config):
        return type("State", (), {"values": {"messages": ["earlier turn"]}})()


def test_follow_up_neither_reads_nor_writes_the_cache():
    agent, cache = AgentWithHistory(), FakeCache(hit="someone else's answer")
    assert _run(agent, cache) == "18 days"
    assert agent.calls == 1 and cache.stored == []


def test_output_check_fails_closed_by_default():
    assert os.getenv("GUARDRAIL_FAIL_OPEN_OUTPUT") or config.GUARDRAIL_FAIL_OPEN_OUTPUT is False


def _search(score):
    store = FakeStore([Document(page_content="leave text", metadata={"source": "leave_policy.txt"})])
    fake_rerank = lambda query, candidates, top_n: [(c, score) for c in candidates]
    return store, tools.create_guarded_search_tool(store, rerank_fn=fake_rerank).invoke({"question": "q"})


def test_search_is_limited_to_hr_categories():
    store, result = _search(score=0.9)
    assert set(store.filters) == config.HR_POLICY_CATEGORIES
    assert "leave_policy.txt" in result


def test_weak_match_returns_not_found():
    _, result = _search(score=0.01)
    assert result == tools.NOT_FOUND_SENTINEL


def test_failing_reranker_keeps_retrieval_order():
    def broken(query, candidates, top_n):
        raise RuntimeError("down")

    saved = config.RERANKER_PROVIDER
    reranker.RERANKERS["broken"], config.RERANKER_PROVIDER = broken, "broken"
    try:
        assert reranker.rerank_with_scores("q", ["a", "b"], top_n=1) == [("a", None)]
    finally:
        config.RERANKER_PROVIDER = saved
        del reranker.RERANKERS["broken"]


def _with_screeners(screeners, text_direction):
    saved = config.GUARDRAIL_PROVIDER
    guardrails.GUARDRAIL_PROVIDERS["test"], config.GUARDRAIL_PROVIDER = screeners, "test"
    try:
        return guardrails._check(*text_direction)
    finally:
        config.GUARDRAIL_PROVIDER = saved
        del guardrails.GUARDRAIL_PROVIDERS["test"]


def test_first_block_skips_later_screeners():
    later = []
    screeners = (
        guardrails.Screener(lambda t, d: (False, "first")),
        guardrails.Screener(lambda t, d: later.append(1) or (True, "second")),
    )
    assert _with_screeners(screeners, ("x", "input")) == (False, "first")
    assert later == []


def test_guardrail_error_follows_the_fail_open_settings():
    def boom(text, direction):
        raise RuntimeError("down")

    screeners = (guardrails.Screener(boom),)
    saved = config.GUARDRAIL_FAIL_OPEN_INPUT, config.GUARDRAIL_FAIL_OPEN_OUTPUT
    config.GUARDRAIL_FAIL_OPEN_INPUT, config.GUARDRAIL_FAIL_OPEN_OUTPUT = False, True
    try:
        assert _with_screeners(screeners, ("x", "input"))[0] is False
        assert _with_screeners(screeners, ("x", "output"))[0] is True
    finally:
        config.GUARDRAIL_FAIL_OPEN_INPUT, config.GUARDRAIL_FAIL_OPEN_OUTPUT = saved
