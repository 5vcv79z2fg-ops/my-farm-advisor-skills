#!/usr/bin/env python3
"""Offline self-contained HTML rendering for the Phase 3 dashboard.

All CSS, JavaScript, Plotly.js and the deterministic JSON payload are embedded
inside the generated HTML file.  The generated file makes no runtime network
requests: no CDN scripts, no external fonts, no map tiles, no API calls.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ASSETS_DIR = HERE / "dashboard_assets"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def _asset_text(name: str) -> str:
    return (ASSETS_DIR / name).read_text(encoding="utf-8")


def json_for_script(payload: Any) -> str:
    """Serialize payload safely for embedding inside a ``<script>`` tag."""

    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return (
        blob.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _safe_inline_script(js: str) -> str:
    # Prevent accidental early </script> termination if library text contains it.
    return js.replace("</script", "<\\/script")


def _climate_limitations_html(payload: dict[str, Any]) -> str:
    """Render the climate limitation card from validated payload metadata."""

    climate = (payload.get("environment") or {}).get("climate") or []
    incomplete = [row for row in climate if not bool(row.get("period_complete"))]
    parts = [
        "SILO farm-level daily context only. Do not imply paddock-level climate "
        "differences unsupported by the SILO grid. No long-term anomaly or "
        "percentile is calculated because no historical baseline exists in these "
        "inputs."
    ]
    if incomplete:
        years = sorted({str(row.get("year")) for row in incomplete})
        cutoffs = sorted(
            {
                str(row.get("common_reporting_cutoff"))
                for row in incomplete
                if row.get("common_reporting_cutoff")
            }
        )
        details = sorted(
            {
                f"{row.get('observed_days')} of {row.get('expected_days')}"
                for row in incomplete
            }
        )
        cutoff_text = f" through {', '.join(cutoffs)}" if cutoffs else ""
        parts.append(
            f"{', '.join(years)} calendar-year metrics are partial{cutoff_text} "
            f"({', '.join(details)} days observed) and flagged "
            "<code>period_complete=false</code>."
        )
    refresh_ids = sorted(
        {
            str(row.get("weather_overlay_refresh_id"))
            for row in climate
            if row.get("weather_overlay_applied") and row.get("weather_overlay_refresh_id")
        }
    )
    if refresh_ids:
        history = sorted(
            {
                str(row.get("history_preserved_through"))
                for row in climate
                if row.get("history_preserved_through")
            }
        )
        history_text = (
            f" through {', '.join(history)}" if history else ""
        )
        parts.append(
            f"Approved additive SILO refresh {', '.join(refresh_ids)} appends only "
            f"new dates after preserved base history{history_text}; historical "
            "revisions are quarantined and not applied."
        )
    monthly = (payload.get("environment") or {}).get("monthly_climate") or []
    monthly_prov = (payload.get("environment") or {}).get("monthly_climate_provenance") or {}
    if monthly:
        monthly_farms = sorted(
            {
                str(row.get("farm_label") or row.get("farm_slug"))
                for row in monthly
                if row.get("farm_label") or row.get("farm_slug")
            }
        )
        complete_months = sum(
            1
            for row in monthly
            if row.get("completeness_status") == "complete_calendar_month"
            and bool(row.get("calendar_month_complete"))
        )
        partial_rows = [
            row
            for row in monthly
            if row.get("completeness_status") != "complete_calendar_month"
            or bool(row.get("partial_month_to_cutoff"))
            or not bool(row.get("calendar_month_complete"))
        ]
        partial_labels = []
        prov_labels = monthly_prov.get("partial_labels") or {}
        for key in sorted(prov_labels):
            label = str(prov_labels[key])
            if label and label not in partial_labels:
                partial_labels.append(label)
        for row in partial_rows:
            for key in ("rainfall_reporting_label", "year_to_date_reporting_label"):
                label = row.get(key)
                if label and str(label) not in partial_labels:
                    partial_labels.append(str(label))
        monthly_cutoffs = sorted(
            {
                str(row.get("common_reporting_cutoff"))
                for row in monthly
                if row.get("common_reporting_cutoff")
            }
        )
        cutoff_sentence = (
            f" complete to the common reporting cutoff {', '.join(monthly_cutoffs)}"
            if monthly_cutoffs
            else ""
        )
        labels_sentence = (
            " Manifest partial-period labels: "
            + " and ".join(f"\u201c{label}\u201d" for label in partial_labels)
            + "."
            if partial_labels
            else ""
        )
        parts.append(
            f"Validated monthly farm-level climate context covers {len(monthly_farms)} "
            f"farm(s) and {len(monthly)} farm-month rows ({complete_months} complete "
            f"calendar months, {len(partial_rows)} partial period(s){cutoff_sentence})."
            f"{labels_sentence} Partial-period rainfall totals are partial-period totals "
            "only and are never presented as complete monthly totals; dates after the "
            "common reporting cutoff are not treated as missing and missing values are "
            "never zero-filled."
        )
    return _escape_html(" ".join(parts)).replace("&lt;code&gt;", "<code>").replace(
        "&lt;/code&gt;", "</code>"
    )


def render_dashboard_html(
    payload: dict[str, Any],
    plotly_js: str,
    plotly_license: str,
    plotly_version: str = "3.3.1",
) -> str:
    """Render a complete self-contained offline dashboard HTML string."""

    template = _asset_text("template.html")
    css = _asset_text("dashboard.css")
    core_js = _asset_text("dashboard_core.js")
    app_js = _asset_text("dashboard_app.js")

    farm_scope = payload["meta"].get("farm_scope", "all")
    scope_display = "All farms"
    if farm_scope != "all":
        for profile in (payload.get("overview") or {}).get("farm_profiles") or []:
            if profile.get("farm_slug") == farm_scope:
                scope_display = profile.get("farm_label") or farm_scope
                break
    title = f"Row Crop Intelligence Dashboard — {scope_display}"
    heading = "Row Crop Intelligence Dashboard"
    scope_label = scope_display

    licence_comment = (
        "\n<!-- Embedded Plotly.js v"
        + plotly_version
        + " — MIT license; full license text retained below and in the submission package. -->\n"
        + "\n".join("<!-- " + line + " -->" for line in plotly_license.splitlines())
        + "\n"
    )

    html = template
    # Replace longest / most specific tokens first.
    html = html.replace("__TITLE__", _escape_html(title))
    html = html.replace("__PAGE_HEADING__", _escape_html(heading))
    html = html.replace("__FARM_SCOPE_LABEL__", _escape_html(scope_label))
    html = html.replace(
        "__CLIMATE_LIMITATIONS_HTML__", _climate_limitations_html(payload)
    )
    html = html.replace("__DASHBOARD_CSS__", css)
    html = html.replace("__PAYLOAD_JSON__", json_for_script(payload))
    html = html.replace("__PLOTLY_LICENSE_COMMENT__", licence_comment)
    html = html.replace("__PLOTLY_JS__", _safe_inline_script(plotly_js))
    html = html.replace("__DASHBOARD_CORE_JS__", _safe_inline_script(core_js))
    html = html.replace("__DASHBOARD_APP_JS__", _safe_inline_script(app_js))
    return html


def _escape_html(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
