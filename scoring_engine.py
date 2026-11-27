from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
KB_JSON_PATH = DATA_DIR / "prostho_failure_knowledge_base.json"
RULES_CSV_PATH = DATA_DIR / "prostho_failure_rules.csv"


def load_knowledge_base(json_path: Path = KB_JSON_PATH) -> dict[str, Any]:
    """Load the verified Prostho Failure Forensics JSON knowledge base."""
    with open(json_path, encoding="utf-8") as f:
        return json.load(f)


def load_rules_dataframe(csv_path: Path = RULES_CSV_PATH) -> pd.DataFrame:
    """Load the flat Pandas-ready rules table."""
    return pd.read_csv(csv_path)


def filter_candidate_rules(
    kb: dict[str, Any],
    failure_mode_id: str,
    restoration_id: str | None = None,
    material_id: str | None = None,
) -> list[dict[str, Any]]:
    """Return candidate root-cause rules matching the observed failure mode,
    optionally filtered by restoration type and restorative material."""
    candidates: list[dict[str, Any]] = []
    for rule in kb["root_cause_rules"]:
        if rule["failure_mode_id"] != failure_mode_id:
            continue
        rest_match = (
            not restoration_id
            or restoration_id == "ANY"
            or restoration_id in rule["restorations"]
        )
        mat_match = (
            not material_id
            or material_id == "ANY"
            or material_id in rule["materials"]
        )
        if rest_match and mat_match:
            candidates.append(rule)

    # Fallback: if strict intersection is empty (e.g., uncommon combo), return all rules for the failure mode
    if not candidates:
        candidates = [
            r for r in kb["root_cause_rules"] if r["failure_mode_id"] == failure_mode_id
        ]
    return candidates


def collect_evidence_options(
    candidate_rules: list[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """Collect unique supporting and refuting evidence signals for the UI."""
    supporting: list[str] = []
    refuting: list[str] = []
    seen_s: set[str] = set()
    seen_r: set[str] = set()
    for rule in candidate_rules:
        for item in rule["supporting_evidence"]:
            sig = item["signal"]
            if sig not in seen_s:
                seen_s.add(sig)
                supporting.append(sig)
        for item in rule["refuting_evidence"]:
            sig = item["signal"]
            if sig not in seen_r:
                seen_r.add(sig)
                refuting.append(sig)
    return supporting, refuting


def score_root_causes(
    candidate_rules: list[dict[str, Any]],
    selected_supporting: set[str],
    selected_refuting: set[str],
) -> list[dict[str, Any]]:
    """Compute weighted scores and normalized probabilities for each candidate root cause.

    Formula:
        raw_score = max(0, base_weight + sum(matched_supporting_deltas) + sum(matched_refuting_deltas))
        probability_pct = (raw_score / sum(all_raw_scores)) * 100
    """
    scored: list[dict[str, Any]] = []
    for rule in candidate_rules:
        raw = float(rule["base_weight"])
        matched_supp: list[dict[str, Any]] = []
        matched_refu: list[dict[str, Any]] = []
        hard_excluded = False

        for item in rule["supporting_evidence"]:
            if item["signal"] in selected_supporting:
                raw += item["delta"]
                matched_supp.append(item)

        for item in rule["refuting_evidence"]:
            if item["signal"] in selected_refuting:
                raw += item["delta"]
                matched_refu.append(item)
                if item["delta"] <= -100:
                    hard_excluded = True

        raw = 0.0 if hard_excluded else max(0.0, raw)
        scored.append(
            {
                "rule_id": rule["rule_id"],
                "failure_mode_id": rule["failure_mode_id"],
                "branch": rule["branch"],
                "cause": rule["cause"],
                "base_weight": rule["base_weight"],
                "raw_score": raw,
                "hard_excluded": hard_excluded,
                "matched_supporting": matched_supp,
                "matched_refuting": matched_refu,
                "confirmatory_tests": rule["confirmatory_tests"],
                "mechanism": rule["mechanism"],
                "source_id": rule["source_id"],
                "source_title": rule["source_title"],
                "source_url": rule["source_url"],
            }
        )

    total_score = sum(item["raw_score"] for item in scored)
    for item in scored:
        item["probability_pct"] = (
            round((item["raw_score"] / total_score) * 100.0, 1)
            if total_score > 0
            else 0.0
        )

    scored.sort(key=lambda x: (-x["raw_score"], -x["base_weight"], x["rule_id"]))
    return scored


def aggregate_confirmatory_tests(
    ranked_causes: list[dict[str, Any]], top_n: int = 3
) -> list[dict[str, str]]:
    """Return a deduplicated, prioritized list of confirmatory tests from top ranked causes."""
    tests: list[dict[str, str]] = []
    seen: set[str] = set()
    for cause in ranked_causes[:top_n]:
        if cause["raw_score"] <= 0:
            continue
        for test_name in cause["confirmatory_tests"]:
            if test_name not in seen:
                seen.add(test_name)
                tests.append(
                    {
                        "test": test_name,
                        "target_cause": cause["cause"],
                        "probability_pct": f"{cause['probability_pct']}%",
                        "source_id": cause["source_id"],
                        "source_url": cause["source_url"],
                    }
                )
    return tests
