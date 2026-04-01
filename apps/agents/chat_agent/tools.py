"""Chat agent tools for Portfolio Intelligence."""

import time
from strands import tool
from boto3.dynamodb.conditions import Key

from config import config
from db import get_table, query_documents, query_source_table
from embeddings import embed_text, load_all_vectors, search_similar

# Collects output data (charts, tables) generated during a single agent invocation.
# Reset before each call via clear_collected_output().
_collected_output: list[dict] = []


def clear_collected_output():
    """Reset collected output before a new agent invocation."""
    _collected_output.clear()


def get_collected_output() -> list[dict]:
    """Return all collected output from the last agent invocation."""
    return list(_collected_output)


@tool
def search_documents(query: str, sources: list[str] | None = None, file_type: str | None = None, limit: int = 5) -> dict:
    """Search across vectorized portfolio data using semantic similarity.

    Args:
        query: Natural language search query.
        sources: Optional list of source IDs to filter (e.g., ["psp", "idea-fairy"]).
        file_type: Optional filter by file type — "documentation" (README/CLAUDE.md),
                   "python", "frontend" (ts/tsx/js), "config" (json/yaml/toml), "script" (sh).
                   Omit to search all types.
        limit: Maximum number of results to return.

    Returns:
        Dictionary with matching documents and their relevance scores.
    """
    query_embedding = embed_text(query)

    all_vectors = []
    if sources:
        for source_id in sources:
            all_vectors.extend(load_all_vectors(source_id))
    else:
        all_vectors = load_all_vectors()

    if not all_vectors:
        return {"results": [], "message": "No vectorized documents found. Ingestion may not have run yet."}

    results = search_similar(query_embedding, all_vectors, top_k=limit, file_type=file_type)

    # Fetch full document text for top results
    enriched = []
    for r in results:
        docs = query_documents(r.get("sourceId", ""))
        doc_map = {d["documentId"]: d for d in docs}
        doc = doc_map.get(r.get("documentId", ""), {})
        enriched.append({
            "sourceId": r.get("sourceId"),
            "documentId": r.get("documentId"),
            "score": round(r["score"], 4),
            "text": doc.get("text", r.get("text", "")),
            "metadata": doc.get("metadata", {}),
        })

    return {"results": enriched}


@tool
def get_project_metrics(project_id: str, metric_type: str, date_range: str | None = None) -> dict:
    """Get structured metrics for a specific project.

    Args:
        project_id: Project identifier (e.g., "psp", "idea-fairy", "project-planner-ai").
        metric_type: Type of metric — "coverage", "pass_rate", "idea_counts", "idea_roi", "findings_summary".
        date_range: Optional date range like "last_7_days", "last_30_days", "last_quarter".

    Returns:
        Dictionary with the requested metrics.
    """
    if metric_type == "coverage" and project_id == "psp":
        projects = query_source_table("PSP-Projects")
        return {
            "metric": "coverage",
            "project": "psp",
            "data": [
                {"name": p.get("name", p.get("projectId")), "coverage": p.get("lastCoverage", 0)}
                for p in projects
            ],
        }

    if metric_type == "pass_rate" and project_id == "psp":
        runs = query_source_table(
            "PSP-TestRuns",
            limit=50,
        )
        total = len(runs)
        passed = sum(1 for r in runs if r.get("status") == "PASSED")
        return {
            "metric": "pass_rate",
            "project": "psp",
            "total_runs": total,
            "passed": passed,
            "pass_rate": round(passed / total * 100, 1) if total > 0 else 0,
        }

    if metric_type == "idea_counts" and project_id == "idea-fairy":
        ideas = query_source_table("IF-Ideas")
        by_status: dict[str, int] = {}
        for idea in ideas:
            status = idea.get("status", "unknown")
            by_status[status] = by_status.get(status, 0) + 1
        return {
            "metric": "idea_counts",
            "project": "idea-fairy",
            "total": len(ideas),
            "by_status": by_status,
        }

    if metric_type == "idea_roi" and project_id == "idea-fairy":
        ideas = query_source_table("IF-Ideas")
        implemented = [i for i in ideas if i.get("status") == "implemented"]
        total_impact = sum(float(i.get("impactScore", 0)) for i in implemented)
        return {
            "metric": "idea_roi",
            "project": "idea-fairy",
            "implemented_count": len(implemented),
            "total_impact_score": total_impact,
            "average_impact": round(total_impact / len(implemented), 2) if implemented else 0,
        }

    if metric_type == "findings_summary" and project_id == "psp":
        findings = query_source_table("PSP-Findings", limit=200)
        by_severity: dict[str, int] = {}
        for f in findings:
            sev = f.get("severity", "unknown")
            by_severity[sev] = by_severity.get(sev, 0) + 1
        return {
            "metric": "findings_summary",
            "project": "psp",
            "total": len(findings),
            "by_severity": by_severity,
        }

    return {"error": f"Unknown metric_type '{metric_type}' for project '{project_id}'"}


@tool
def generate_chart_config(chart_type: str, data: list[dict], title: str, x_key: str = "name", y_key: str = "value") -> dict:
    """Generate a Recharts-compatible chart configuration for frontend rendering.

    Args:
        chart_type: Chart type — "bar", "line", "pie", "area".
        data: Array of data points, each a dict with keys matching x_key and y_key.
        title: Chart title.
        x_key: Key for x-axis values.
        y_key: Key for y-axis values (or comma-separated for multi-series).

    Returns:
        Recharts-compatible JSON configuration.
    """
    y_keys = [k.strip() for k in y_key.split(",")]

    chart_config = {
        "type": "chart",
        "chartType": chart_type,
        "title": title,
        "data": data,
        "xKey": x_key,
        "yKeys": y_keys,
        "colors": ["#e8001c", "#0073bb", "#037f0c", "#f89256", "#7d2105", "#00a1c9"],
    }

    _collected_output.append(chart_config)
    return chart_config


@tool
def get_recent_findings(severity: str | None = None, project_id: str | None = None, days: int = 7) -> dict:
    """Get recent PSP findings, optionally filtered by severity and project.

    Args:
        severity: Optional severity filter — "CRITICAL", "HIGH", "MEDIUM", "LOW".
        project_id: Optional project ID to filter findings for.
        days: Number of days to look back (default 7).

    Returns:
        Dictionary with filtered findings.
    """
    cutoff = int(time.time()) - (days * 86400)

    findings = query_source_table("PSP-Findings", limit=200)

    filtered = []
    for f in findings:
        created_at = f.get("createdAt", 0)
        if isinstance(created_at, str):
            try:
                created_at = int(created_at)
            except ValueError:
                continue

        if created_at < cutoff:
            continue
        if severity and f.get("severity") != severity:
            continue
        if project_id and f.get("projectId") != project_id:
            continue

        filtered.append({
            "findingId": f.get("findingId"),
            "projectId": f.get("projectId"),
            "severity": f.get("severity"),
            "type": f.get("type"),
            "title": f.get("title"),
            "description": f.get("description"),
        })

    return {
        "findings": filtered,
        "total": len(filtered),
        "days": days,
        "filters": {"severity": severity, "project_id": project_id},
    }
