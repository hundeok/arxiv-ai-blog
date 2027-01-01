"""Local response estimates, not provider billing. Serialized by arxiv-paper-update."""
import argparse
import json
import math
import os
import re
import tempfile
from urllib.request import Request, urlopen
from datetime import datetime, timezone
from pathlib import Path
from archive_integrity import read_archive

LEDGER = Path(__file__).parent / "state" / "cost-ledger.json"
MODEL = "gemini-3.1-flash-lite"


class BudgetStop(RuntimeError):
    pass


def today():
    return datetime.now(timezone.utc).date().isoformat()


def load():
    # Missing/corrupt ledger must not silently reset the budget.
    data = read_archive(LEDGER)
    if data["version"] != 1 or not isinstance(data["days"], dict):
        raise ValueError("invalid_cost_ledger")
    for key, row in data["days"].items():
        if datetime.strptime(key, "%Y-%m-%d").date().isoformat() != key:
            raise ValueError("invalid_cost_date")
        if type(row.get("provider_stop", False)) is not bool:
            raise ValueError("invalid_provider_stop")
        for field in ("usd", "held"):
            amount = row.get(field, 0)
            if type(amount) not in (int, float) or not math.isfinite(amount) or amount < 0:
                raise ValueError("invalid_cost_record")
        for counter in ("attempts", "requests", "unknown", "blocked"):
            if type(row.get(counter, 0)) is not int or row.get(counter, 0) < 0:
                raise ValueError("invalid_cost_counter")
        if row.get("attempts", 0) != row.get("requests", 0) + row.get("unknown", 0):
            raise ValueError("inconsistent_attempts")
        if (row.get("requests") and not row.get("usd")) or (row.get("unknown") and not row.get("held")):
            raise ValueError("missing_cost")
    return data


def save(data):
    with tempfile.NamedTemporaryFile("w", dir=LEDGER.parent, delete=False, encoding="utf-8") as tmp:
        json.dump(data, tmp, indent=2, sort_keys=True, allow_nan=False)
        tmp.write("\n")
    os.replace(tmp.name, LEDGER)


def limits():
    values = [float(os.environ.get(key, default)) for key, default in (
        ("DAILY_BUDGET_USD", "0.12"), ("MONTHLY_BUDGET_USD", "3"),
        ("MONTHLY_WARNING_USD", "1.80"))]
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError("invalid_cost_limits")
    return values


def summary(data, date):
    day_limit, month_limit, warn = limits()
    rows = [row for key, row in data["days"].items() if key[:7] == date[:7]]
    day = data["days"].get(date, {})
    def exposure(row):
        values = [row.get(key, 0) for key in ("usd", "held")]
        if not all(math.isfinite(v) and v >= 0 for v in values):
            raise ValueError("invalid_cost_record")
        return sum(values)
    month = round(sum(map(exposure, rows)), 8)
    return dict(date=date, daily=round(exposure(day), 8), monthly=month,
                warning=month >= warn, remaining=round(min(day_limit - exposure(day), month_limit - month), 8),
                unknown=sum(row.get("unknown", 0) for row in rows),
                blocked=day.get("blocked", 0), attempts=day.get("attempts", 0),
                today_unknown=day.get("unknown", 0), month_limit=month_limit,
                provider_stop=day.get("provider_stop", False))


def invoke(client, purpose, *, model, contents, config, input_rate, output_rate, read_usage):
    if model != MODEL or not all(math.isfinite(v) and v > 0 for v in (input_rate, output_rate)):
        raise ValueError("unpriced_model")
    if not isinstance(contents, str) or not config.max_output_tokens or config.max_output_tokens < 1:
        raise ValueError("unbounded_request")
    # Conservative text estimate using UTF-8 bytes plus a framing allowance.
    reserve = math.ceil(((len(contents.encode("utf-8")) + 512) * input_rate
                         + config.max_output_tokens * output_rate) * 100) / 100_000_000
    date, data = today(), load()
    day = data["days"].setdefault(date, {})
    status = summary(data, date)
    if (status["provider_stop"] or reserve > status["remaining"]
            or status["attempts"] >= 48 or day.get("unknown", 0) >= 3):
        day["blocked"] = day.get("blocked", 0) + 1
        save(data)
        raise BudgetStop("budget_guard_stop")
    day["attempts"] = status["attempts"] + 1
    day["unknown"] = day.get("unknown", 0) + 1
    day["held"] = round(day.get("held", 0) + reserve, 8)
    bucket = day.setdefault("by_task", {}).setdefault(purpose, {})
    bucket["attempts"] = bucket.get("attempts", 0) + 1
    save(data)
    try:
        response = client.models.generate_content(model=model, contents=contents, config=config)
    except Exception as exc:
        # Do not mistake transient 429 RESOURCE_EXHAUSTED or digits in a URL for a billing failure.
        if (str(getattr(exc, "code", "")) in {"401", "402", "403"}
                or re.search(r"^(?:401|402|403)\b|api_key_invalid|credits are depleted|paymentrequired",
                             str(exc), re.IGNORECASE)):
            day["provider_stop"] = True
            save(data)
        raise
    usage = read_usage(response)
    if (usage["requests"] and usage["prompt_tokens"] > 0 and usage["total_tokens"] > 0
            and usage["output_tokens"] + usage["thought_tokens"] > 0):
        day["unknown"] -= 1
        day["held"] = round(day["held"] - reserve, 8)
        for row in (day, bucket):
            row["usd"] = round(row.get("usd", 0) + usage["estimated_usd"], 8)
            for key in ("requests", "prompt_tokens", "output_tokens", "thought_tokens"):
                row[key] = row.get(key, 0) + usage[key]
        save(data)
    return response, usage


def notify(data, s):
    date = s["date"]
    reasons = {}
    if s["warning"]:
        reasons[date[:7] + ":warning"] = "월 경고 기준 도달"
    if s["monthly"] >= s["month_limit"]:
        reasons[date[:7] + ":limit"] = "월 예산 도달"
    if s["today_unknown"]:
        reasons[date + ":unknown"] = "당일 응답 비용 미확인"
    if s["provider_stop"] or s["blocked"] or s["remaining"] <= 0:
        reasons[date + ":stop"] = "생성 제한"
    sent = data.get("alerts", [])
    pending = [key for key in reasons if key not in sent]
    if not pending:
        return
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("::warning::Cost alert delivery not configured")
        return
    text = "ArXiv Desk · " + ", ".join(reasons[k] for k in pending)
    text += f" · {date} UTC · 당월 예약 포함 추정 USD {s['monthly']:.4f} (청구액 아님)"
    try:
        req = Request(f"https://api.telegram.org/bot{token}/sendMessage",
                      data=json.dumps({"chat_id": chat, "text": text}).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=10) as result:
            if json.load(result).get("ok") is not True:
                raise ValueError("not delivered")
    except Exception:
        print("::warning::Cost alert delivery failed")
        return
    data["alerts"] = (sent + pending)[-100:]
    save(data)


def reconcile(data, start, end, requests, errors, inputs, outputs):
    """Compare closed UTC dates. Never infer provider billing from HTTP errors."""
    for date in (start, end):
        if datetime.strptime(date, "%Y-%m-%d").date().isoformat() != date:
            raise ValueError("invalid_utc_date")
    if start > end or end >= today() or start < data["tracking_from_utc"]:
        raise ValueError("use closed UTC days within ledger coverage")
    if min(requests, inputs, outputs, errors) < 0 or errors > requests:
        raise ValueError("invalid_provider_totals")
    rows = [row for date, row in data["days"].items() if start <= date <= end]
    def total(field):
        return sum(row.get(field, 0) for row in rows)
    result = {
        "provider_minus_attempts": requests - total("attempts"),
        "non_error_minus_metered": requests - errors - total("requests"),
        "input_delta": inputs - total("prompt_tokens"),
        "output_delta": outputs - total("output_tokens") - total("thought_tokens"),
        "unknown": total("unknown"),
        "days_without_records": (datetime.fromisoformat(end) - datetime.fromisoformat(start)).days + 1 - len(rows),
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--notify", action="store_true")
    parser.add_argument("--compare", nargs=6, metavar=("START", "END", "REQUESTS", "ERRORS", "INPUT", "OUTPUT"))
    args = parser.parse_args()
    ledger = load()
    if args.compare:
        start, end, *values = args.compare
        try:
            result = reconcile(ledger, start, end, *map(int, values))
        except ValueError as exc:
            parser.error(str(exc))
        print(json.dumps(result))
        raise SystemExit(1 if any(result.values()) else 0)
    s = summary(ledger, today())
    print("Estimated USD including holds:", json.dumps(s))
    if args.notify:
        notify(ledger, s)
    if args.summary and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as output:
            print("### Gemini 비용 추정 (UTC · 미확인 예약 포함)", file=output)
            print(f"{s['date']} · 오늘 {s['attempts']}회 / USD {s['daily']:.5f} · "
                  f"이번 달 USD {s['monthly']:.5f} · 월 미확인 {s['unknown']}회 · "
                  f"오늘 차단 {s['blocked']}회", file=output)
            print("\n| 오늘 작업 | 시도 | 사용량 확인 | 추정 USD |\n|---|---:|---:|---:|", file=output)
            for task, row in ledger["days"].get(s["date"], {}).get("by_task", {}).items():
                print(f"| {task} | {row['attempts']} | {row.get('requests', 0)} | "
                      f"{row.get('usd', 0):.6f} |", file=output)
            tasks = ledger["days"].get(s["date"], {}).get("by_task", {})
            missing = s["attempts"] - sum(row["attempts"] for row in tasks.values())
            if missing:
                print(f"\n작업별 분류와 일일 시도 차이: {missing}회 (일일 합계 기준)", file=output)
    if s["warning"] or s["today_unknown"] or s["blocked"] or s["remaining"] <= 0:
        print("::warning::Check Gemini estimates, unresolved calls and spending limits")
