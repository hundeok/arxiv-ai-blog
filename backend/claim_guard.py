"""Deterministic claim checks. A warning is not a verdict on the paper."""
import re
from collections import Counter
from decimal import Decimal


class ClaimReview(Exception):
    """Stop before optional generation and never retry this draft automatically."""


NUMBER = r"\d{1,6}(?:\.\d{1,8})?"
PERCENT = re.compile(rf"(?<![\d.])({NUMBER})\s*\\?%\s*(p(?:oint)?s?|포인트)?", re.I)
# Only compare unambiguous A% → B% statements with an explicit absolute delta.
CHANGE = re.compile(
    rf"(?<![\d.,+-])([+-]?{NUMBER})\s*%\s*(?:→|->|에서)\s*([+-]?{NUMBER})\s*%"
    rf"(?:로|까지)?[\s,:，(]*([+-]?{NUMBER})\s*%\s*(?:p(?![a-z])|포인트)", re.I)
ABSOLUTE = re.compile(r"한 치의 오차도 없이|(?:무조건|반드시)\s*(?:성공|향상|개선|보장)|"
                      r"(?:완벽하게|100\s*%)\s*(?:보장|해결|차단)")
NEGATED = re.compile(r"하지 않|할 수 없|보장되지 않|되지(?:는)? 않|아니|않는다|못한다|라는 주장")
COMPARISON = re.compile(r"대비|비교|기준|보다|에서|→|->|기존|베이스라인")


def inconsistent(start, end, delta):
    a, b, change = map(Decimal, (start, end, delta))
    # Each printed value may have been rounded by half its last displayed unit.
    tolerance = sum(Decimal(1).scaleb(n.as_tuple().exponent) for n in (a, b, change)) / 2
    difference = b - a
    if not delta.startswith(("+", "-")):
        difference = abs(difference)
    return abs(difference - change) > tolerance


def assess(markdown, evidence):
    body = re.split(r"<script\b", markdown, maxsplit=1, flags=re.I)[0]
    body = re.sub(r"^>\s*-\s*\*\*(?:제목|저자|발행일|PDF 링크):.*$", "", body, flags=re.M)
    body = body.replace("**", "").replace("％", "%").replace("−", "-")
    holds, notes = set(), set()
    if body.rstrip().endswith((",", "，")):
        holds.add("truncated_ending")
    experiment = re.search(r"^##(?!#)[^\n]*실험 결과 분석[^\n]*\n(.*?)(?=^##(?!#)|\Z)", body, re.M | re.S)
    if experiment:
        section = experiment[1].strip()
        if not section or not re.search(r"[가-힣a-zA-Z0-9]", section):
            holds.add("empty_results")
        elif PERCENT.search(section) and not re.search(r"표\s*\d|그림\s*\d|(?:Table|Figure)\s*\d|초록|원문|미기재", section, re.I):
            notes.add("results_locator_missing")
    if re.search(r"\]\(/go/v1/", body):
        notes.add("relative_search_redirect")
    source = {Decimal(n) for n in re.findall(rf"(?<![\d.]){NUMBER}(?!\d)", evidence or "")}
    for line in body.splitlines():
        for start, end, delta in CHANGE.findall(line):
            if inconsistent(start, end, delta):
                holds.add("point_delta_mismatch")
        if any(ABSOLUTE.search(clause) and not NEGATED.search(clause)
               for clause in re.split(r"[.!?。]\s+", line)):
            notes.add("absolute_language")
        for number, points in PERCENT.findall(line):
            if Decimal(number) not in source:
                notes.add("percent_needs_source")
            if points and not COMPARISON.search(line):
                notes.add("point_baseline_unclear")
    return sorted(holds), sorted(notes)


def archive_scan(root):
    """Retrospective replay uses abstracts, not the PDF available at generation."""
    import json
    records = json.loads((root / "backend/state/pipeline-state.json").read_text(encoding="utf8"))["papers"]
    result = {"articles": 0, "without_abstract": 0, "holds": {}, "warnings": Counter()}
    for key, record in records.items():
        if record["status"] != "published":
            continue
        source = record["paper"].get("summary", "")
        text = (root / "frontend/public/content" / record["filename"]).read_text(encoding="utf8")
        holds, notes = assess(text, source)
        result["articles"] += 1
        result["without_abstract"] += int(not source)
        if holds:
            result["holds"][key] = holds
        result["warnings"].update(notes)
    return result


if __name__ == "__main__":
    import json
    from pathlib import Path
    print(json.dumps(archive_scan(Path(__file__).resolve().parents[1]), indent=2))
