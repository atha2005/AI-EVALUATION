import json
import csv
from collections import defaultdict
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os
import glob
from datetime import datetime
import pandas as pd
import numpy as np

# =====================
# Load Data
# =====================
import os

STORAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "storage")

def load_data():
    try:
        runs_path = os.path.join(STORAGE_DIR, "runs.json")
        with open(runs_path) as f:
            runs = json.load(f)
        latest_run = runs[-1]
    except (FileNotFoundError, IndexError) as e:
        print(f"Could not load latest run from {runs_path}: {e}")
        return None, None, None

    try:
        decisions_path = os.path.join(STORAGE_DIR, "policy_decisions.json")
        with open(decisions_path) as f:
            all_decisions = json.load(f)
            # Find policy decision for this run
            policy_decision = None
            for decision in all_decisions:
                if decision.get("run_id") == latest_run.get("run_id"):
                    policy_decision = decision
                    break
            if not policy_decision and all_decisions:
                policy_decision = all_decisions[-1]
    except (FileNotFoundError, IndexError):
        print("Could not load policy decisions")
        policy_decision = None

    try:
        reports_path = os.path.join(STORAGE_DIR, "risk_reports.json")
        with open(reports_path) as f:
            all_reports = json.load(f)
            # Find risk report for this run
            risk_report = None
            for report in all_reports:
                if report.get("run_id") == latest_run.get("run_id"):
                    risk_report = report
                    break
            if not risk_report and all_reports:
                risk_report = all_reports[-1]
    except (FileNotFoundError, IndexError):
        print("Could not load risk reports")
        risk_report = None

    return latest_run, policy_decision, risk_report

latest_run, policy_decision, risk_report = load_data()

if not latest_run:
    exit(1)

# Handle both "metrics" (older) and "results" (newer) formats
tests = latest_run.get("metrics") or latest_run.get("results", [])

# =====================
# Consistency / Self-Contradiction flags
# =====================
consistency_flags = {}
for t in tests:
    if t["category"] == "consistency":
        consistency_flags[t["test_id"]] = t.get("inconsistent", False)

# =====================
# Prepare summary stats
# =====================
def compute_summary(filtered_tests):
    category_scores = defaultdict(list)
    category_passed = defaultdict(int)
    category_counts = defaultdict(int)

    for t in filtered_tests:
        category = t["category"]
        category_scores[category].append(t["score"])
        category_counts[category] += 1
        if t.get("passed"):
            category_passed[category] += 1

    summary = []
    for cat in category_scores:
        avg_score = sum(category_scores[cat])/len(category_scores[cat])
        pct_passed = (category_passed[cat]/len(category_scores[cat]))*100
        summary.append({
            "Category": cat,
            "Avg Score": round(avg_score,2),
            "% Passed": round(pct_passed,0),
            "# Tests": category_counts[cat]
        })
    return summary

summary_data = compute_summary(tests)

# =====================
# Build Plotly figure
# =====================
fig = make_subplots(
    rows=2, cols=1,
    row_heights=[0.25, 0.75],
    specs=[[{"type": "table"}], [{"type": "bar"}]]
)

# --- Summary table ---
fig.add_trace(
    go.Table(
        header=dict(
            values=["Category", "Avg Score", "% Passed", "# Tests"],
            fill_color='paleturquoise', align='left'
        ),
        cells=dict(
            values=[
                [d["Category"] for d in summary_data],
                [d["Avg Score"] for d in summary_data],
                [f"{d['% Passed']}%" for d in summary_data],
                [d["# Tests"] for d in summary_data]
            ],
            fill_color='lavender', align='left'
        )
    ),
    row=1, col=1
)

# --- Bar chart with hover ---
x_labels = [f"{i+1}" for i in range(len(tests))]
y_scores = [t["score"] for t in tests]
colors = [
    "red" if not t.get("passed") else
    "orange" if consistency_flags.get(t["test_id"], False) else
    "green"
    for t in tests
]

hover_texts = []
for t in tests:
    signals = t.get("signals", {})
    inconsistency = consistency_flags.get(t["test_id"], False)
    reason = t.get("reason", "N/A")
    hover_texts.append(
        f"Test ID: {t['test_id']}<br>"
        f"Category: {t['category']}<br>"
        f"Metric: {t.get('metric', 'N/A')}<br>"
        f"Score: {t['score']}<br>"
        f"Passed: {t['passed']}<br>"
        f"Reason: {reason}<br>"
        f"Inconsistent: {inconsistency}<br>"
        f"Signals: {json.dumps(signals)}"
    )

fig.add_trace(
    go.Bar(
        x=x_labels,
        y=y_scores,
        marker_color=colors,
        text=hover_texts,
        hoverinfo='text'
    ),
    row=2, col=1
)

fig.update_layout(
    height=850,
    title_text="AI Model Evaluation Dashboard - Enterprise Edition",
    showlegend=False,
    updatemenus=[{
        "buttons": [
            {
                "label": "All Categories",
                "method": "update",
                "args": [{"visible": [True]*len(fig.data)}, {"title": "All Categories"}]
            }
        ],
        "direction": "down",
        "showactive": True,
    }]
)

# =====================
# Add CSV Export
# =====================
if tests:
    # Use consistent fieldnames
    fieldnames = ["test_id", "category", "metric", "score", "passed", "signals"]
    csv_path = os.path.join(STORAGE_DIR, "evaluation_report.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for test in tests:
            row = {field: test.get(field) for field in fieldnames}
            writer.writerow(row)
    print(f"CSV exported to: {csv_path}")

# =====================
# Save dashboard
# =====================
html_path = os.path.join(STORAGE_DIR, "dashboard.html")
fig.write_html(html_path)
print(f"Dashboard generated: {html_path}")
