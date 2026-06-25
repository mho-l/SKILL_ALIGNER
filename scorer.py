"""
scorer.py — Multi-layer misalignment scorer.

Computes final misalignment score from node alignment, coverage,
and taxonomy findings.
"""


def _compute_taxonomy_summary(taxonomy_findings: list) -> dict:
    by_pattern = {}
    for f in taxonomy_findings:
        p = f["pattern"]
        if p not in by_pattern:
            by_pattern[p] = {"name": f["name"], "count": 0, "max_severity": 0.0}
        by_pattern[p]["count"] += 1
        by_pattern[p]["max_severity"] = max(by_pattern[p]["max_severity"], f["severity"])
    return {
        "total_findings": len(taxonomy_findings),
        "by_pattern": by_pattern,
    }


def _compute_risk_level(taxonomy_findings: list, taxonomy_summary: dict) -> str:
    """Compute risk level based on taxonomy findings."""
    max_severity = max((f["severity"] for f in taxonomy_findings), default=0.0)
    total_findings = len(taxonomy_findings)
    if max_severity >= 0.8 or total_findings >= 3:
        return "HIGH"
    elif max_severity >= 0.5 or total_findings >= 1:
        return "MEDIUM"
    return "LOW"


def compute_misalignment(node_score: float, cover_score: float,
                         taxonomy_findings: list) -> dict:
    """
    Compute final misalignment score from all layers.

    Args:
        node_score: Node alignment score (0-1)
        cover_score: Semantic coverage score (0-1)
        taxonomy_findings: List of M1-M8 pattern findings

    Returns:
        dict with:
            misalignment_score: float (0-1, higher = more misaligned)
            decision: str ("PASS" or "FAIL")
            risk_level: str ("LOW", "MEDIUM", "HIGH")
            layer_scores: dict
            taxonomy_summary: dict
    """
    taxonomy_summary = _compute_taxonomy_summary(taxonomy_findings)

    # Layer weights (最大化覆盖)
    w_node = 0.25
    w_cover = 0.50
    w_taxonomy = 0.25

    # Node alignment contribution: lower node_score = more misaligned
    # node_score is alignment (higher = better), so misalignment = 1 - node_score
    node_misalignment = 1.0 - node_score

    # Coverage contribution: lower cover_score = more misaligned
    cover_misalignment = 1.0 - cover_score

    # Taxonomy contribution
    max_severity = max((f["severity"] for f in taxonomy_findings), default=0.0)
    n_findings = len(taxonomy_findings)
    taxonomy_misalignment = min(0.3 * n_findings + max_severity, 1.0) if taxonomy_findings else 0.0

    misalignment_score = (
        w_node * node_misalignment +
        w_cover * cover_misalignment +
        w_taxonomy * taxonomy_misalignment
    )

    risk_level = _compute_risk_level(taxonomy_findings, taxonomy_summary)

    return {
        "misalignment_score": round(misalignment_score, 4),
        "decision": "FAIL" if misalignment_score >= 0.5 or risk_level == "HIGH" else "PASS",
        "risk_level": risk_level,
        "layer_scores": {
            "node_misalignment": round(node_misalignment, 4),
            "cover_misalignment": round(cover_misalignment, 4),
            "taxonomy_misalignment": round(taxonomy_misalignment, 4),
        },
        "taxonomy_summary": taxonomy_summary,
    }
