"""AI-assisted paper trading only; no brokerage integration."""
import json
import os
import math
import urllib.request
from .strategy import prepare, run_backtest

def model_reply(messages):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("AI service not configured")
    payload = {"model": os.getenv("OPENAI_TEXT_MODEL", "gpt-4o-mini"), "messages": messages}
    if messages and "Return JSON with decision" in messages[0].get("content", ""):
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode(), headers={"Authorization": "Bearer "+key,
        "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)["choices"][0]["message"]["content"]
    except Exception as exc:
        raise RuntimeError("AI provider unavailable or rejected request") from exc

def context(rows, account, short=10, long=30):
    bars = prepare(rows)
    result = run_backtest(bars, short, long)
    if not bars:
        raise ValueError("No completed candles")
    return {"symbol":"AAPL", "mode":"recorded paper simulation", "windows":[short,long],
        "recent_bars":bars[-30:], "indicator":result["indicators"][-1],
        "account":account}

def validate(raw):
    obj = json.loads(raw)
    if not isinstance(obj, dict) or obj.get("decision") not in ("BUY","SELL","HOLD"):
        raise ValueError("Invalid decision")
    if not isinstance(obj.get("explanation"), str) or not obj["explanation"].strip():
        raise ValueError("Missing explanation")
    return obj["decision"], obj["explanation"][:2000]

def checked_decision(ctx, ask=model_reply):
    account = dict(ctx["account"])
    try:
        raw = ask([{"role":"system","content":"Educational paper trading only. Return JSON with decision BUY, SELL or HOLD and explanation. Use completed observations; agree with crossover or HOLD."},
                   {"role":"user","content":json.dumps(ctx)}])
        decision, explanation = validate(raw)
    except Exception:
        return {"decision":"HOLD","explanation":"Invalid response or unavailable model; fail closed","action":"skipped","account":account}
    signal = ctx["indicator"]["signal"]
    return {"decision":decision,"explanation":explanation,
            "action":"eligible" if decision != "HOLD" and decision == signal else "skipped",
            "account":account}

def execute_checked(result, price):
    """Fill at an explicitly supplied subsequent observation price, never model price."""
    out = dict(result)
    a = dict(result["account"])
    out["account"] = a
    if out["action"] != "eligible":
        return out
    out["action"] = "skipped"
    if not math.isfinite(price) or price <= 0:
        return out
    fee = 1
    if out["decision"] == "BUY" and not a["shares"] and a["cash"] >= price+fee:
        a["cash"] -= price+fee
        a["shares"] = 1
        a["cost_basis"] = price+fee
        out["action"] = "filled BUY"
    elif out["decision"] == "SELL" and a["shares"] and price > fee:
        proceeds = a["shares"]*price-fee
        a["cash"] += proceeds
        a["realized_pnl"] += proceeds-a["cost_basis"]
        a["shares"] = 0
        a["cost_basis"] = 0
        out["action"] = "filled SELL"
    a["unrealized_pnl"] = a["shares"]*price-a["cost_basis"]
    a["equity"] = a["cash"]+a["shares"]*price
    return out
