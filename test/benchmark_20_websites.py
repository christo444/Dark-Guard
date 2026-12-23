"""
Dark-Guard 20-Website Real-World Text Classification Benchmark
==============================================================
Evaluates the live Dark-Guard `/predict` endpoint (RoBERTa-large + heuristic safety net)
across real-world text snippets collected from 20 different websites.

Usage:
  1. Fill in `test/benchmark_20_websites_template.csv` (save as e.g. `benchmark_20_websites_data.csv`)
     with real text snippets and ground-truth labels (`true_label`), using one of the 8 classes:
       Forced Action, Misdirection, Not Dark Pattern, Obstruction,
       Scarcity, Sneaking, Social Proof, Urgency

  2. Run against your live backend (http://localhost:8000):
       python test/benchmark_20_websites.py --input test/benchmark_20_websites_data.csv

  3. Or evaluate an exported dashboard CSV directly (reviewed rows only):
       python test/benchmark_20_websites.py --from-export darkguard_training_dataset.csv
"""

import argparse
import csv
import json
import os
import statistics
import time
from collections import Counter, defaultdict
from urllib.parse import urlparse

import requests

CLASSES = [
    "Forced Action",
    "Misdirection",
    "Not Dark Pattern",
    "Obstruction",
    "Scarcity",
    "Sneaking",
    "Social Proof",
    "Urgency",
]

DEFAULT_API_URL = "http://127.0.0.1:8000/predict"


def load_rows_from_benchmark_csv(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            text = (r.get("text") or "").strip()
            true_label = (r.get("true_label") or "").strip()
            if not text or not true_label:
                continue
            rows.append({
                "website": (r.get("website") or r.get("domain") or "Unknown").strip(),
                "domain": (r.get("domain") or "").strip(),
                "sector": (r.get("sector") or "Other").strip(),
                "text": text,
                "context": (r.get("context") or text).strip(),
                "true_label": true_label,
            })
    return rows


def load_rows_from_export_csv(path):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if (r.get("source_type") or "").strip().lower() != "text":
                continue
            review_status = (r.get("review_status") or "").strip().lower()
            if review_status not in ("confirmed", "false_positive"):
                continue
            text = (r.get("candidate_text") or "").strip()
            true_label = (r.get("label") or "").strip()
            if not text or not true_label:
                continue
            url = (r.get("page_url") or "").strip()
            domain = urlparse(url).netloc.lower() if url else "unknown"
            rows.append({
                "website": domain or "unknown",
                "domain": domain or "unknown",
                "sector": "Exported",
                "text": text,
                "context": (r.get("context") or text).strip(),
                "true_label": true_label,
            })
    return rows


def binary_metrics(items):
    tp = sum(1 for x in items if x["true_is_dp"] and x["pred_is_dp"])
    fp = sum(1 for x in items if not x["true_is_dp"] and x["pred_is_dp"])
    fn = sum(1 for x in items if x["true_is_dp"] and not x["pred_is_dp"])
    tn = sum(1 for x in items if not x["true_is_dp"] and not x["pred_is_dp"])
    n = len(items)
    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "n": n, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "accuracy": round(acc, 4),
        "precision": round(prec, 4),
        "recall": round(rec, 4),
        "f1": round(f1, 4),
        "fpr": round(fpr, 4),
    }


def multiclass_metrics(items):
    present_labels = sorted(set(x["true_label"] for x in items) | set(x["pred_label"] for x in items))
    per_class = {}
    f1s = []
    weighted_sum = 0.0
    total = len(items)
    correct = sum(1 for x in items if x["true_label"] == x["pred_label"])

    for lbl in present_labels:
        tp = sum(1 for x in items if x["true_label"] == lbl and x["pred_label"] == lbl)
        fp = sum(1 for x in items if x["true_label"] != lbl and x["pred_label"] == lbl)
        fn = sum(1 for x in items if x["true_label"] == lbl and x["pred_label"] != lbl)
        sup = tp + fn
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        per_class[lbl] = {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(f1, 4),
            "support": sup,
        }
        if sup > 0:
            f1s.append(f1)
            weighted_sum += f1 * sup

    return {
        "accuracy": round(correct / total, 4) if total else 0.0,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "weighted_f1": round(weighted_sum / total, 4) if total else 0.0,
        "per_class": per_class,
    }


def predict_batch(api_url, rows, batch_size=6, timeout=60):
    evaluated = []
    latencies_ms = []

    for i in range(0, len(rows), batch_size):
        chunk = rows[i:i + batch_size]
        payload = {
            "texts": [{"candidate_text": r["text"], "context": r["context"]} for r in chunk]
        }
        t0 = time.perf_counter()
        resp = requests.post(api_url, json=payload, timeout=timeout)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        resp.raise_for_status()
        results = resp.json()["results"]
        per_item_ms = elapsed_ms / max(len(chunk), 1)

        for row, pred in zip(chunk, results):
            latencies_ms.append(per_item_ms)
            pred_label = pred["category"]
            evaluated.append({
                **row,
                "pred_label": pred_label,
                "pred_is_dp": bool(pred["is_dark_pattern"]),
                "true_is_dp": row["true_label"] != "Not Dark Pattern",
                "confidence": round(float(pred["confidence"]), 4),
                "latency_ms": round(per_item_ms, 2),
                "correct": row["true_label"] == pred_label,
            })

    return evaluated, latencies_ms


def format_markdown_report(summary):
    lines = []
    lines.append("# Dark-Guard Text Classification Benchmark (20 Websites)\n")
    lines.append(f"- **Total Samples:** {summary['total_samples']}")
    lines.append(f"- **Websites Covered:** {summary['total_websites']}")
    lines.append(f"- **Binary Accuracy:** {summary['binary']['accuracy']:.4f}")
    lines.append(f"- **Binary Precision / Recall / F1:** {summary['binary']['precision']:.4f} / {summary['binary']['recall']:.4f} / {summary['binary']['f1']:.4f}")
    lines.append(f"- **False Positive Rate (FPR):** {summary['binary']['fpr']:.4f}")
    lines.append(f"- **8-Class Accuracy:** {summary['multiclass']['accuracy']:.4f}")
    lines.append(f"- **8-Class Macro-F1 / Weighted-F1:** {summary['multiclass']['macro_f1']:.4f} / {summary['multiclass']['weighted_f1']:.4f}")
    lines.append(
        f"- **Latency (per snippet):** mean={summary['latency_ms']['mean']:.1f} ms, "
        f"median={summary['latency_ms']['median']:.1f} ms, p95={summary['latency_ms']['p95']:.1f} ms\n"
    )

    lines.append("## Per-Class Metrics\n")
    lines.append("| Category | Precision | Recall | F1 | Support |")
    lines.append("| :--- | :---: | :---: | :---: | :---: |")
    for lbl, m in summary["multiclass"]["per_class"].items():
        lines.append(f"| {lbl} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['support']} |")

    lines.append("\n## Per-Website Breakdown\n")
    lines.append("| Website | Sector | N | TP | FP | FN | TN | Accuracy | Precision | Recall | F1 | FPR |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for site, m in summary["by_website"].items():
        lines.append(
            f"| {site} | {m['sector']} | {m['n']} | {m['tp']} | {m['fp']} | {m['fn']} | {m['tn']} "
            f"| {m['accuracy']:.3f} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | {m['fpr']:.3f} |"
        )

    lines.append("\n## Per-Sector Breakdown\n")
    lines.append("| Sector | N | Accuracy | Precision | Recall | F1 | FPR |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
    for sector, m in summary["by_sector"].items():
        lines.append(
            f"| {sector} | {m['n']} | {m['accuracy']:.3f} | {m['precision']:.3f} "
            f"| {m['recall']:.3f} | {m['f1']:.3f} | {m['fpr']:.3f} |"
        )

    if summary["top_errors"]:
        lines.append("\n## Top Confusion Pairs (True → Predicted)\n")
        lines.append("| True Label | Predicted Label | Count |")
        lines.append("| :--- | :--- | :---: |")
        for err in summary["top_errors"]:
            lines.append(f"| {err['true']} | {err['pred']} | {err['count']} |")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Dark-Guard 20-Website Text Classification Benchmark")
    parser.add_argument("--input", help="Path to filled benchmark CSV (website,domain,sector,text,context,true_label)")
    parser.add_argument("--from-export", help="Path to CSV exported from GET /database/export-dataset-csv")
    parser.add_argument("--api-url", default=DEFAULT_API_URL, help=f"Backend predict URL (default: {DEFAULT_API_URL})")
    parser.add_argument("--batch-size", type=int, default=6, help="Micro-batch size (default: 6, matching content.js)")
    parser.add_argument("--out-json", default="test/benchmark_20_websites_results.json")
    parser.add_argument("--out-md", default="test/benchmark_20_websites_report.md")
    args = parser.parse_args()

    if not args.input and not args.from_export:
        parser.error("Provide either --input <benchmark.csv> or --from-export <darkguard_training_dataset.csv>")

    rows = load_rows_from_export_csv(args.from_export) if args.from_export else load_rows_from_benchmark_csv(args.input)
    if not rows:
        print("No valid labeled rows found. Fill in `text` and `true_label` columns first.")
        return

    print(f"Running benchmark on {len(rows)} snippet(s) across {len(set(r['website'] for r in rows))} website(s)...")
    evaluated, latencies = predict_batch(args.api_url, rows, batch_size=args.batch_size)

    by_site = defaultdict(list)
    by_sector = defaultdict(list)
    for item in evaluated:
        by_site[item["website"]].append(item)
        by_sector[item["sector"]].append(item)

    lat_sorted = sorted(latencies)
    p95_idx = min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))

    err_counts = Counter(
        (x["true_label"], x["pred_label"]) for x in evaluated if x["true_label"] != x["pred_label"]
    )

    summary = {
        "total_samples": len(evaluated),
        "total_websites": len(by_site),
        "binary": binary_metrics(evaluated),
        "multiclass": multiclass_metrics(evaluated),
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 2),
            "median": round(statistics.median(latencies), 2),
            "p95": round(lat_sorted[p95_idx], 2),
        },
        "by_website": {
            site: {"sector": items[0]["sector"], **binary_metrics(items)}
            for site, items in sorted(by_site.items())
        },
        "by_sector": {
            sector: binary_metrics(items)
            for sector, items in sorted(by_sector.items())
        },
        "top_errors": [
            {"true": t, "pred": p, "count": c}
            for (t, p), c in err_counts.most_common(10)
        ],
        "predictions": evaluated,
    }

    os.makedirs(os.path.dirname(args.out_json) or ".", exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    md = format_markdown_report(summary)
    with open(args.out_md, "w", encoding="utf-8") as f:
        f.write(md)

    print("\n" + md)
    print(f"Saved JSON: {args.out_json}")
    print(f"Saved Markdown report: {args.out_md}")


if __name__ == "__main__":
    main()
