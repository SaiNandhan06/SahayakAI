import json

import pytest

from app import db
from app.config import settings

SMS = "Your HDFC Bank Account XXXX1234 has been debited with INR 450.00 on 21-Feb-26. Info: SWIGGY. Available Bal: INR 12,340.50."


def events(response):
    return [json.loads(line[6:]) for line in response.text.split("\n") if line.startswith("data: ")]


def ask(client, message):
    found = events(client.post("/api/chat", json={"message": message}))
    return found, "".join(e.get("text", "") for e in found if e["type"] == "token")


def test_health(server):
    assert server.get("/api/health").json()["mode"] == "demo"


@pytest.mark.parametrize("method,path", [
    ("get", "/api/overview"), ("get", "/api/transactions"), ("get", "/api/chat"), ("delete", "/api/session"),
    ("delete", "/api/transactions/1"), ("post", "/api/sample")])
def test_private_routes_need_a_session(server, method, path):
    server.headers.pop("Authorization", None)
    assert getattr(server, method)(path).status_code == 401
    assert getattr(server, method)(path, headers={"Authorization": "Bearer guess"}).status_code == 401


def test_import_preview_and_duplicates(client):
    preview = client.post("/api/messages/preview", json={"text": SMS}).json()["items"][0]
    assert preview["transaction"]["category"] == "Food & Dining"
    assert client.get("/api/transactions").json()["items"] == []  # a preview saves nothing
    assert client.post("/api/messages", json={"text": SMS}).json()["added"] == 1
    again = client.post("/api/messages", json={"text": SMS}).json()
    assert (again["added"], again["duplicates"]) == (0, 1)


def test_raw_message_is_not_stored(client):
    client.post("/api/messages", json={"text": SMS})
    with db.connect() as conn:
        assert "12,340.50" not in "\n".join(conn.iterdump())


def test_sessions_cannot_touch_each_other(client, server):
    client.post("/api/messages", json={"text": SMS})
    txn_id = client.get("/api/transactions").json()["items"][0]["id"]
    other = {"Authorization": f"Bearer {server.post('/api/session').json()['token']}"}
    assert server.get("/api/transactions", headers=other).json()["items"] == []
    assert server.patch(f"/api/transactions/{txn_id}", json={"category": "Travel"}, headers=other).status_code == 404
    assert server.delete(f"/api/transactions/{txn_id}", headers=other).status_code == 404
    assert client.get("/api/transactions").json()["items"][0]["category"] == "Food & Dining"


def test_correction_is_remembered(client):
    client.post("/api/messages", json={"text": SMS})
    txn_id = client.get("/api/transactions").json()["items"][0]["id"]
    assert client.patch(f"/api/transactions/{txn_id}", json={"category": "Groceries"}).json() == {"updated": 1}
    client.post("/api/messages", json={"text": SMS.replace("21-Feb", "22-Feb")})
    assert {t["category"] for t in client.get("/api/transactions").json()["items"]} == {"Groceries"}


def test_unknown_payees_do_not_share_a_correction(client):
    client.post("/api/messages", json={"text": "Rs.10 debited on 1-Feb-26.\n\nRs.20 debited on 2-Feb-26."})
    items = client.get("/api/transactions").json()["items"]
    assert client.patch(f"/api/transactions/{items[0]['id']}", json={"category": "Travel"}).json() == {"updated": 1}


def test_sample_data_fills_the_overview(client):
    added = client.post("/api/sample").json()["added"]
    assert added > 100
    assert client.post("/api/sample").json()["added"] == 0
    o = client.get("/api/overview").json()
    assert o["spent"] > 0 and o["budgets"] and len(o["bills"]) >= 5
    assert abs(sum(c["spent"] for c in o["categories"]) - o["spent"]) < 0.01
    assert abs(o["daily"]["current"][-1] - o["spent"]) < 0.01


def test_budgets(client):
    assert client.put("/api/budgets", json={"category": "Travel", "limit": 3000}).status_code == 200
    assert client.get("/api/overview").json()["budgets"][0]["limit"] == 3000
    client.put("/api/budgets", json={"category": "Travel", "limit": None})
    assert client.get("/api/overview").json()["budgets"] == []


@pytest.mark.parametrize("method,path,body", [
    ("put", "/api/budgets", {"category": "Travel", "limit": -5}),
    ("put", "/api/budgets", {"category": "Investments", "limit": 5}),
    ("put", "/api/budgets", {"category": "<script>", "limit": 5}),
    ("post", "/api/chat", {"message": "   "}),
    ("post", "/api/chat", {"message": "x" * 4001}),
    ("post", "/api/chat", {"message": "hi", "role": "system"}),
    ("post", "/api/messages", {}),
])
def test_bad_input_is_rejected(client, method, path, body):
    r = getattr(client, method)(path, json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_bad_month(client):
    assert client.get("/api/overview?month=2026-13").status_code == 422


def test_large_body_is_rejected(client):
    assert client.post("/api/messages", content=b"x" * (settings.max_body_bytes + 1)).status_code == 413


def test_rate_limit(client):
    codes = [client.post("/api/chat", json={"message": "hi"}).status_code for _ in range(settings.chat_per_minute + 1)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def test_security_headers(server):
    headers = server.get("/api/health").headers
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"


def test_cors_blocks_other_sites(server):
    assert "access-control-allow-origin" not in server.get("/api/health", headers={"Origin": "https://evil.example"}).headers


@pytest.mark.parametrize("path", ["/..%2f..%2fbackend%2f.env", "/%2e%2e/%2e%2e/backend/.env", "/..%5c..%5cbackend%5c.env", "/C:/Windows/win.ini"])
def test_files_outside_the_app_are_not_served(server, path):
    body = server.get(path).text
    assert "LLM_API_KEY" not in body and "[fonts]" not in body


def test_errors_do_not_leak_details(client, monkeypatch):
    def boom(*_):
        raise RuntimeError("secret path C:/db")
    monkeypatch.setattr("app.db.list_transactions", boom)
    r = client.get("/api/overview")
    assert r.status_code == 500 and "secret" not in r.text


def test_delete_everything(client):
    client.post("/api/sample")
    assert client.delete("/api/session").status_code == 204
    assert client.get("/api/transactions").status_code == 401


# ── Chat in demo mode ───────────────────────────────────────────────────────

def test_chat_cites_sources_and_is_saved(client):
    found, answer = ask(client, "What is the CRED app?")
    assert "CRED" in answer and "[1]" in answer
    assert found[-1]["type"] == "done"
    history = client.get("/api/chat").json()["items"]
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1]["meta"]["sources"][0]["id"] == "app-cred"
    client.delete("/api/chat")
    assert client.get("/api/chat").json()["items"] == []


def test_chat_saves_pasted_sms_and_redacts_history(client):
    found, answer = ask(client, f"{SMS} Not you? Call 9876543210")
    assert found[-1]["data_changed"] is True and "SWIGGY" in answer
    assert "9876543210" not in client.get("/api/chat").json()["items"][0]["content"]
    assert len(client.get("/api/transactions").json()["items"]) == 1


@pytest.mark.parametrize("question,tool", [
    ("How much did I spend on food?", "find_transactions"), ("Where did my money go this month?", "get_spending"),
    ("Set my travel budget to 4000", "set_budget"), ("What bills are due next?", "get_upcoming_bills"),
    ("Am I over my budget?", "get_budgets"), ("I earn 60,000 a month, how should I split it?", "plan_budget"),
    ("How do overspend alerts work?", "search_knowledge"), ("How can I reduce my food delivery spending?", "search_knowledge")])
def test_demo_picks_the_right_tool(client, question, tool):
    found, answer = ask(client, question)
    assert next(e["tool"] for e in found if e["type"] == "step") == tool
    assert answer.strip()
