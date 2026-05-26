#!/usr/bin/env python3
"""
Pretty-print and clean support_tickets/output.csv for easier human inspection.

Generates: support_tickets/output_readable.csv

Columns:
 - idx: row number
 - subject, company, status, request_type, confidence_score, risk_level, language
 - issue_snippet: first user message (trimmed)
 - response_snippet: first 300 chars of response (trimmed)
 - source_documents (semicolon-separated)
 - actions_taken (pretty JSON)

Run:
    python code/pretty_output.py
"""
import csv
import json
import os
from pathlib import Path

ROOT = Path(__file__).parent.parent
INPUT = ROOT / "support_tickets" / "output.csv"
OUTPUT = ROOT / "support_tickets" / "output_readable.csv"

def extract_issue_snippet(issue_field: str, max_len: int = 200) -> str:
    try:
        conv = json.loads(issue_field)
        # find first user message
        for msg in conv:
            if isinstance(msg, dict) and msg.get("role") == "user":
                text = msg.get("content", "")
                return " ".join(text.split())[:max_len]
    except Exception:
        pass
    # fallback: return a truncated raw field
    return issue_field.strip()[:max_len]

def pretty_actions(actions_field: str) -> str:
    if not actions_field:
        return "[]"
    try:
        parsed = json.loads(actions_field)
        return json.dumps(parsed, ensure_ascii=False)
    except Exception:
        return actions_field

def main():
    if not INPUT.exists():
        print(f"Input not found: {INPUT}")
        return

    rows = []
    with open(INPUT, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, r in enumerate(reader, start=1):
            issue_snip = extract_issue_snippet(r.get("issue", ""))
            response = r.get("response", "") or ""
            response_snip = " ".join(response.split())[:300]
            sources = (r.get("source_documents") or "").replace("|", "; ")
            actions = pretty_actions(r.get("actions_taken", ""))

            rows.append({
                "idx": i,
                "subject": r.get("subject", ""),
                "company": r.get("company", ""),
                "status": r.get("status", ""),
                "request_type": r.get("request_type", ""),
                "confidence_score": r.get("confidence_score", ""),
                "risk_level": r.get("risk_level", ""),
                "language": r.get("language", ""),
                "issue_snippet": issue_snip,
                "response_snippet": response_snip,
                "source_documents": sources,
                "actions_taken": actions,
            })

    fieldnames = [
        "idx", "subject", "company", "status", "request_type",
        "confidence_score", "risk_level", "language",
        "issue_snippet", "response_snippet", "source_documents", "actions_taken",
    ]

    with open(OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {OUTPUT}")
    # print first 20 rows
    for r in rows[:20]:
        print(f"[{r['idx']:02d}] {r['status']:8} {r['request_type']:12} {r['confidence_score']:>5} {r['subject'][:50]!s}")
        print(f"    Issue: {r['issue_snippet']}")
        print(f"    Response: {r['response_snippet'][:200]}{'...' if len(r['response_snippet'])>200 else ''}")
        print()

if __name__ == '__main__':
    main()
