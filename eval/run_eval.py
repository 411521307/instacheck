"""Run the curated API evaluation suite and print a Markdown metrics table."""
import argparse
import json
import math
import re
import statistics
import time
from pathlib import Path

import httpx


def percentile95(values):
    if not values: return 0.0
    ordered = sorted(values)
    return ordered[max(0, math.ceil(.95 * len(ordered)) - 1)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--force-refresh", action="store_true")
    parser.add_argument("--output", default="eval/results.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    cases = json.loads((root / "test_cases.json").read_text(encoding="utf-8"))
    if args.limit: cases = cases[:args.limit]
    records = []
    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=60) as client:
        for case in cases:
            payload = {"input_type":case["input_type"], "content":case["content"], "options":{"force_refresh":args.force_refresh}}
            started = time.perf_counter()
            try:
                response = client.post("/api/check", json=payload)
                response.raise_for_status()
                result = response.json()
                elapsed = (time.perf_counter()-started)*1000
                records.append({"case":case, "result":result, "latency_ms":elapsed})
                print(f"[{case['id']}] {result['overall_verdict']} ({elapsed:.0f} ms)")
            except Exception as exc:
                records.append({"case":case, "error":f"{type(exc).__name__}: {exc}", "latency_ms":(time.perf_counter()-started)*1000})
                print(f"[{case['id']}] ERROR {type(exc).__name__}: {exc}")

    successful = [r for r in records if "result" in r]
    latencies = [r["latency_ms"] for r in successful]
    accuracy = sum(r["result"]["overall_verdict"] in r["case"]["expected_verdicts"] for r in successful) / len(successful) if successful else 0
    citations, citation_valid = 0, 0
    for record in successful:
        for claim in record["result"].get("claims", []):
            available = {s["id"] for s in claim.get("sources", [])}
            cited = set(re.findall(r"\bS\d+\b", claim.get("reasoning", "")))
            if cited:
                citations += len(cited)
                citation_valid += len(cited & available)
            elif claim.get("sources"):
                citations += 1
    citation_rate = citation_valid / citations if citations else (1.0 if successful else 0.0)
    opinion_rows = [r for r in successful if r["case"]["category"] in {"opinion","satire"}]
    skipped = sum(bool(r["result"].get("skipped_opinions")) or not r["result"].get("claims") for r in opinion_rows)
    opinion_rate = skipped / len(opinion_rows) if opinion_rows else 0
    unverifiable = [r for r in successful if r["case"]["category"] == "unverifiable"]
    discipline = sum(r["result"]["overall_verdict"] not in {"Likely False","Refuted"} for r in unverifiable) / len(unverifiable) if unverifiable else 0
    metrics = [("Verdict accuracy", f"{accuracy:.1%} ({sum(r['result']['overall_verdict'] in r['case']['expected_verdicts'] for r in successful)}/{len(successful)})"), ("Valid citation rate", f"{citation_rate:.1%}"), ("Opinion/satire skip accuracy", f"{opinion_rate:.1%} ({skipped}/{len(opinion_rows)})"), ("Unverified-vs-False discipline", f"{discipline:.1%} ({sum(r['result']['overall_verdict'] not in {'Likely False','Refuted'} for r in unverifiable)}/{len(unverifiable)})"), ("Average latency", f"{statistics.mean(latencies):.0f} ms" if latencies else "n/a"), ("p95 latency", f"{percentile95(latencies):.0f} ms" if latencies else "n/a")]
    print("\n| Metric | Result |\n|---|---:|")
    for name, value in metrics: print(f"| {name} | {value} |")
    output = {"base_url":args.base_url, "case_count":len(records), "successful":len(successful), "metrics":dict(metrics), "records":records}
    output_path = Path(args.output)
    if not output_path.is_absolute(): output_path = Path.cwd() / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDetailed results: {output_path}")
    return 0 if successful else 1


if __name__ == "__main__": raise SystemExit(main())
