"""The live agent loop, tested against a scripted stand-in for the LLM."""

import asyncio
import json
from types import SimpleNamespace as NS

import httpx
import openai
import pytest

from app import agent, db
from app.tools import ToolContext, run_tool, schemas

REQUEST = httpx.Request("POST", "http://llm.test")


def text(value):
    return NS(choices=[NS(delta=NS(content=value, tool_calls=None))])


def call(name, arguments, index=0, id="c1"):
    return NS(choices=[NS(delta=NS(content=None, tool_calls=[NS(index=index, id=id, function=NS(name=name, arguments=arguments))]))])


class FakeStream:
    def __init__(self, chunks):
        self.chunks = chunks

    async def __aiter__(self):
        for c in self.chunks:
            yield c

    async def close(self):
        pass


@pytest.fixture
def llm(monkeypatch):
    """Give it a list of rounds; each is a list of chunks or an exception."""
    requests = []

    def install(*rounds):
        queue = list(rounds)

        async def create(**kwargs):
            requests.append(json.loads(json.dumps(kwargs, default=str)))
            item = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(item, Exception):
                raise item
            return FakeStream(item)

        monkeypatch.setattr(agent, "_client", lambda: NS(chat=NS(completions=NS(create=create))))
        monkeypatch.setattr(agent, "settings", NS(**{**{k: getattr(agent.settings, k) for k in (
            "llm_model", "llm_temperature", "llm_max_tokens", "agent_max_steps")}, "demo_mode": False}))
        return requests
    return install


def run(session_id, message, history=()):
    async def collect():
        return [e async for e in agent.run(ToolContext(session_id, message), list(history))]
    return asyncio.run(collect())


def test_calls_a_tool_then_answers(llm, session_id):
    # Arguments arrive in pieces, as real providers send them.
    sent = llm([call("set_budget", '{"category": "Tra'), call("", 'vel", "monthly_limit": 4000}', id=None)], [text("Saved "), text("it.")])
    found = run(session_id, "Set travel to 4000")
    assert [e["type"] for e in found] == ["step", "step", "token", "token", "done"]
    assert found[1]["status"] == "done" and found[-1]["data_changed"]
    assert db.get_budgets(session_id) == {"Travel": 400_000}
    assert sent[1]["messages"][-1]["role"] == "tool"


def test_sources_are_sent(llm, session_id):
    llm([call("search_knowledge", '{"query": "CRED app"}')], [text("CRED pays card bills [1].")])
    sources = next(e for e in run(session_id, "What is CRED?") if e["type"] == "sources")["items"]
    assert sources[0]["n"] == 1 and sources[0]["id"] == "app-cred"


def test_personal_details_are_not_sent_to_the_provider(llm, session_id):
    sent = llm([text("ok")])
    run(session_id, "My number is 9876543210 and PAN ABCDE1234F")
    assert "9876543210" not in json.dumps(sent) and "ABCDE1234F" not in json.dumps(sent)


def test_loop_stops_after_the_step_limit(llm, session_id):
    sent = llm([call("get_budgets", "{}")])
    found = run(session_id, "loop")
    assert len(sent) == agent.settings.agent_max_steps + 1
    assert "tools" not in sent[-1]  # the last round must answer
    assert found[-1]["type"] in {"done", "error"}


def test_malformed_tool_call_is_retried_once(llm, session_id):
    bad = openai.BadRequestError("tool_use_failed", response=httpx.Response(400, request=REQUEST), body=None)
    llm(bad, [text("Fine now.")])
    assert run(session_id, "hi")[-1]["type"] == "done"
    llm(bad)
    assert run(session_id, "hi")[-1]["type"] == "error"


@pytest.mark.parametrize("error,code", [
    (openai.AuthenticationError("key gsk_secret", response=httpx.Response(401, request=REQUEST), body=None), "bad_key"),
    (openai.RateLimitError("x", response=httpx.Response(429, request=REQUEST), body=None), "busy"),
    (openai.NotFoundError("x", response=httpx.Response(404, request=REQUEST), body=None), "bad_model"),
    (openai.APITimeoutError(REQUEST), "timeout"), (openai.APIConnectionError(request=REQUEST), "offline"),
    (RuntimeError("secret"), "failed")])
def test_provider_errors_are_friendly(llm, session_id, error, code):
    llm(error)
    last = run(session_id, "hi")[-1]
    assert last["code"] == code and "secret" not in last["message"]


def test_empty_answer_is_an_error(llm, session_id):
    llm([text("")])
    assert run(session_id, "hi")[-1]["code"] == "empty"


@pytest.mark.parametrize("name,arguments", [
    ("nope", "{}"), ("set_budget", "not json"), ("set_budget", "[]"), ("set_budget", "{}"),
    ("set_budget", '{"category": "Hacking", "monthly_limit": 5}'), ("set_budget", '{"category": "Travel", "monthly_limit": -1}'),
    ("set_budget", '{"category": "Travel", "monthly_limit": "5"}'), ("get_spending", '{"month": "last"}'), ("plan_budget", '{"monthly_income": true}'),
    ("find_transactions", '{"limit": "many"}')])
def test_bad_tool_calls_return_errors(session_id, name, arguments):
    db.add_transactions(session_id, [])
    if name == "get_spending":
        run_tool(ToolContext(session_id, "Rs.5 paid to SHOP on 1-Feb-26"), "add_messages", "{}")
    result, ok = run_tool(ToolContext(session_id, ""), name, arguments)
    assert not ok and "error" in result


def test_schemas_are_complete():
    for s in schemas():
        f = s["function"]
        assert f["description"] and set(f["parameters"]["required"]) <= set(f["parameters"]["properties"])
