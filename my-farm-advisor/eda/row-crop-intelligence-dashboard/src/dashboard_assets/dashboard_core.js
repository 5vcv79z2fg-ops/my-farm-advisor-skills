/*
 * Row Crop Intelligence Dashboard — deterministic client-side core.
 *
 * No network access, no live LLM and no external API. This file defines pure
 * functions used by the offline dashboard UI and by the Node test suite.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.RCIDCore = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const HVVI_DEFINITION =
    "HVVI is within-paddock spatial variability (spatial CV, %) and is not a crop performance, soil health or quality score.";

  const THRESHOLD_POLICY = {
    min_computed_records: 10,
    eligible_coverage_pct: 80,
    qualified_min_coverage_pct: 70,
    sparse_crop_min_field_years: 10,
    interpretation:
      "These thresholds are dashboard governance safeguards, not statistically validated confidence thresholds, sample-size or power calculations, or evidence that computed subsets are representative.",
  };

  const COMPARISON_LABEL_DESCRIPTIVE =
    "Descriptive difference — not statistically tested";

  const MESSAGES = {
    selection_invalidated:
      "Cohort scope changed: paddock selection cleared. Paddocks can only be inspected within one farm, year, crop and DAS band.",
    cross_scope:
      "Selection invalid: paddocks must belong to the same farm, year, crop, DAS band and domain. Selection was cleared.",
    fewer_than_two_selected:
      "Paddock comparison unavailable — fewer than two computed paddocks are selected/available.",
    fewer_than_two_computed:
      "Paddock comparison unavailable — fewer than two computed paddocks are selected/available.",
    missing_selected:
      "Numeric comparison unavailable for the selected paddock: missing or insufficient observations. The record remains visible and retained; values are not zero-filled. No numeric value, difference or placeholder zero is shown for it; choose computed paddocks to inspect a descriptive difference.",
    exploratory_only: "Selected paddock inspection — exploratory only",
    descriptive_only: "Cohort status: Descriptive only — not eligible for cohort comparison",
    eligible_no_peer: "Comparison status: Comparison unavailable — no eligible peer",
    paddock_exploration_heading: "Explore individual paddock records — exploratory only",
  };

  function formatPct(value) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
      return "—";
    }
    return Number(value).toFixed(1) + "%";
  }

  function formatNum(value, digits) {
    if (value === null || value === undefined || Number.isNaN(Number(value))) {
      return "—";
    }
    const d = digits === undefined ? 2 : digits;
    return Number(value).toFixed(d);
  }

  function cohortKey(farmSlug, year, cropHistory, dasBand) {
    return [farmSlug, year, cropHistory, dasBand].join("|");
  }

  function getCohortByKey(payload, key) {
    const cohorts = (payload && payload.cohorts) || [];
    for (let i = 0; i < cohorts.length; i += 1) {
      if (cohorts[i].key === key) {
        return cohorts[i];
      }
    }
    return null;
  }

  function findCohort(payload, query) {
    if (!payload || !query) {
      return null;
    }
    if (query.cohort_key) {
      return getCohortByKey(payload, query.cohort_key);
    }
    const key = cohortKey(
      query.farm_slug,
      query.year,
      query.crop_history,
      query.das_band
    );
    return getCohortByKey(payload, key);
  }

  function listCohorts(payload, filters) {
    const cohorts = (payload && payload.cohorts) || [];
    const f = filters || {};
    return cohorts.filter(function (c) {
      if (f.farm_slug && c.farm_slug !== f.farm_slug) return false;
      if (f.year !== undefined && f.year !== null && f.year !== "" && Number(c.year) !== Number(f.year)) return false;
      if (f.crop_history && c.crop_history !== f.crop_history) return false;
      if (f.das_band && c.das_band !== f.das_band) return false;
      if (f.data_status && c.data_status !== f.data_status) return false;
      return true;
    });
  }

  function findPaddock(cohort, selectionId) {
    const rows = (cohort && cohort.paddocks) || [];
    for (let i = 0; i < rows.length; i += 1) {
      const row = rows[i];
      if (row.selection_id === selectionId || row.unit_key === selectionId || row.paddock === selectionId) {
        return row;
      }
    }
    return null;
  }

  function _emptySelection(cohortKeyValue) {
    return {
      cohort_key: cohortKeyValue || null,
      selected_ids: [],
      invalidated: false,
      last_message: null,
    };
  }

  function createSelectionState(initialCohortKey) {
    return _emptySelection(initialCohortKey);
  }

  function setCohortScope(state, newCohortKey) {
    const previous = state || _emptySelection(null);
    const changed = previous.cohort_key !== newCohortKey;
    const hadSelection = (previous.selected_ids || []).length > 0;
    const cleared = changed && hadSelection;
    return {
      cohort_key: newCohortKey || null,
      selected_ids: changed ? [] : (previous.selected_ids || []).slice(),
      invalidated: cleared,
      last_message: cleared ? MESSAGES.selection_invalidated : null,
    };
  }

  function togglePaddockSelection(state, cohort, selectionId) {
    const previous = state || _emptySelection(cohort ? cohort.key : null);
    const cohortKeyValue = cohort ? cohort.key : null;
    if (previous.cohort_key !== cohortKeyValue) {
      return {
        state: _emptySelection(cohortKeyValue),
        ok: false,
        message: MESSAGES.selection_invalidated,
      };
    }
    const row = findPaddock(cohort, selectionId);
    if (!row) {
      return {
        state: previous,
        ok: false,
        message: MESSAGES.cross_scope,
      };
    }
    const ids = (previous.selected_ids || []).slice();
    const idx = ids.indexOf(row.selection_id);
    if (idx >= 0) {
      ids.splice(idx, 1);
    } else {
      ids.push(row.selection_id);
    }
    return {
      state: {
        cohort_key: previous.cohort_key,
        selected_ids: ids,
        invalidated: false,
        last_message: null,
      },
      ok: true,
      message: null,
    };
  }

  function validatePaddockSelection(cohort, selectedIds) {
    const ids = Array.isArray(selectedIds) ? selectedIds : [];
    const rows = [];
    const outOfScope = [];
    for (let i = 0; i < ids.length; i += 1) {
      const row = findPaddock(cohort, ids[i]);
      if (!row) {
        outOfScope.push(ids[i]);
      } else if (rows.indexOf(row) === -1) {
        rows.push(row);
      }
    }
    return {
      in_scope: rows,
      out_of_scope: outOfScope,
      valid: outOfScope.length === 0,
    };
  }

  function evaluatePaddockComparison(cohort, selectedIds) {
    if (!cohort) {
      return {
        ok: false,
        numeric_available: false,
        reason: "cohort_not_found",
        answer_text: "Cohort not found in this validated dashboard payload.",
        messages: ["Cohort not found."],
      };
    }
    const scope = validatePaddockSelection(cohort, selectedIds);
    const selectedRows = scope.in_scope
      .slice()
      .sort(function (a, b) {
        return String(a.paddock).localeCompare(String(b.paddock));
      });
    const base = {
      cohort_key: cohort.key,
      cohort_status_badge: cohort.cohort_status_badge,
      data_line: cohort.data_line,
      comparison_badge: cohort.comparison_badge,
      selected_paddocks: selectedRows.map(function (r) {
        return {
          selection_id: r.selection_id,
          paddock: r.paddock,
          unit_key: r.unit_key,
          paddock_status_label: r.paddock_status_label,
          paddock_status_detail: r.paddock_status_detail,
          missing_reason: r.missing_reason || null,
          is_computed: r.is_computed,
          retained_in_coverage: true,
          n_hvvi_observations: r.n_hvvi_observations,
          min_required_hvvi_observations: r.min_required_hvvi_observations,
          hvvi_median_spatial_cv_pct: r.is_computed ? r.hvvi_median_spatial_cv_pct : null,
          hvvi_q1_spatial_cv_pct: r.is_computed ? r.hvvi_q1_spatial_cv_pct : null,
          hvvi_q3_spatial_cv_pct: r.is_computed ? r.hvvi_q3_spatial_cv_pct : null,
          hvvi_iqr_spatial_cv_pct: r.is_computed ? r.hvvi_iqr_spatial_cv_pct : null,
          support_first_date: r.support_first_date,
          support_last_date: r.support_last_date,
        };
      }),
      label: MESSAGES.exploratory_only,
      hvvi_definition: HVVI_DEFINITION,
      prohibited_interpretations:
        "No statistical test, significance claim, confidence interval, causal implication, agronomic performance implication or validated ranking is produced.",
    };

    if (!scope.valid) {
      return Object.assign({}, base, {
        ok: false,
        numeric_available: false,
        reason: "cross_scope_selection",
        messages: [MESSAGES.cross_scope],
        answer_text: MESSAGES.cross_scope,
      });
    }
    if (selectedRows.length < 2) {
      return Object.assign({}, base, {
        ok: false,
        numeric_available: false,
        reason: "fewer_than_two_selected",
        messages: [MESSAGES.fewer_than_two_selected],
        answer_text: MESSAGES.fewer_than_two_selected,
      });
    }
    const missingRows = selectedRows.filter(function (r) {
      return !r.is_computed;
    });
    if (missingRows.length > 0) {
      const rowMessages = missingRows.map(function (r) {
        return (
          "Numeric comparison unavailable for " +
          r.paddock +
          ": " +
          r.missing_reason +
          ". " +
          r.paddock +
          " remains visible and selected with " +
          r.paddock_status_label.toLowerCase() +
          "; its record is retained in coverage and values are not zero-filled. No numeric value, difference or placeholder zero is shown for it; choose a computed paddock to inspect a numeric difference."
        );
      });
      return Object.assign({}, base, {
        ok: false,
        numeric_available: false,
        reason: "selected_missing_or_insufficient_record",
        blocked_records: missingRows.map(function (r) {
          return {
            selection_id: r.selection_id,
            paddock: r.paddock,
            paddock_status_label: r.paddock_status_label,
            paddock_status_detail: r.paddock_status_detail,
            missing_reason: r.missing_reason,
            retained_in_coverage: true,
          };
        }),
        messages: rowMessages,
        answer_text:
          "Exploring " +
          selectedRows.length +
          " selected paddocks within one cohort. " +
          rowMessages.join(" ") +
          " These individual records are descriptive only; cohort status remains " +
          cohort.cohort_status_badge +
          ".",
      });
    }
    const computed = selectedRows.filter(function (r) {
      return r.is_computed;
    });
    if (computed.length < 2) {
      return Object.assign({}, base, {
        ok: false,
        numeric_available: false,
        reason: "fewer_than_two_computed",
        messages: [MESSAGES.fewer_than_two_computed],
        answer_text: MESSAGES.fewer_than_two_computed,
      });
    }
    const differences = [];
    for (let i = 0; i < computed.length; i += 1) {
      for (let j = i + 1; j < computed.length; j += 1) {
        const a = computed[i];
        const b = computed[j];
        const av = Number(a.hvvi_median_spatial_cv_pct);
        const bv = Number(b.hvvi_median_spatial_cv_pct);
        differences.push({
          paddock_a: a.paddock,
          paddock_b: b.paddock,
          unit_key_a: a.unit_key,
          unit_key_b: b.unit_key,
          absolute_difference_percentage_points: Number(Math.abs(av - bv).toFixed(4)),
          label: COMPARISON_LABEL_DESCRIPTIVE,
        });
      }
    }
    const answerText =
      "Exploring " +
      computed.length +
      " paddocks within one cohort. These individual values are descriptive only " +
      "and are not statistically tested. Differences may reflect limited " +
      "observations and within-paddock variability; no agronomic performance, " +
      "causal or validated conclusion should be drawn. " +
      cohort.cohort_status_badge +
      ". " +
      HVVI_DEFINITION;
    return Object.assign({}, base, {
      ok: true,
      numeric_available: true,
      difference_label: COMPARISON_LABEL_DESCRIPTIVE,
      reason: null,
      computed_selected: computed.map(function (r) {
        return r.selection_id;
      }),
      side_by_side: computed.map(function (r) {
        return {
          selection_id: r.selection_id,
          paddock: r.paddock,
          unit_key: r.unit_key,
          n_hvvi_observations: r.n_hvvi_observations,
          min_required_hvvi_observations: r.min_required_hvvi_observations,
          hvvi_median_spatial_cv_pct: r.hvvi_median_spatial_cv_pct,
          hvvi_q1_spatial_cv_pct: r.hvvi_q1_spatial_cv_pct,
          hvvi_q3_spatial_cv_pct: r.hvvi_q3_spatial_cv_pct,
          hvvi_iqr_spatial_cv_pct: r.hvvi_iqr_spatial_cv_pct,
          support_first_date: r.support_first_date,
          support_last_date: r.support_last_date,
        };
      }),
      differences: differences,
      messages: [],
      answer_text: answerText,
    });
  }

  function _cohortNotFound(query, intent) {
    return {
      ok: false,
      intent: intent,
      error: "cohort_not_found",
      answer_text:
        "No validated cohort matches the selected farm, year, crop and DAS band in this dashboard payload.",
      messages: ["No validated cohort matches the selection."],
      evidence: [],
    };
  }

  function _answerCohortStatus(payload, query) {
    const cohort = findCohort(payload, query);
    if (!cohort) return _cohortNotFound(query, "cohort_status");
    const messages = [
      cohort.cohort_status_badge,
      cohort.data_line,
      ...(cohort.reason_labels || []),
      cohort.comparison_badge,
    ];
    const missingWarning = cohort.missingness_warning
      ? " " + cohort.missingness_warning
      : "";
    const answer =
      cohort.cohort_status_badge +
      ". " +
      cohort.data_line +
      ". " +
      (cohort.reason_labels || []).join(" ") +
      " " +
      cohort.comparison_badge +
      ". " +
      cohort.comparison_message +
      " " +
      cohort.exploration_message +
      missingWarning;
    return {
      ok: true,
      intent: "cohort_status",
      cohort_key: cohort.key,
      messages: messages,
      answer_text: answer,
      cohort_status: {
        data_status: cohort.data_status,
        cohort_status_badge: cohort.cohort_status_badge,
        data_line: cohort.data_line,
        reason_labels: cohort.reason_labels,
        comparison_status: cohort.comparison_status,
        comparison_badge: cohort.comparison_badge,
        comparison_message: cohort.comparison_message,
        comparison_available: cohort.comparison_available,
        comparison_peer_count: cohort.comparison_peer_count,
        exploration_available: cohort.exploration_available,
        paddock_inspection_available: cohort.paddock_inspection_available,
        exploration_message: cohort.exploration_message,
        N: cohort.N,
        n_computed: cohort.n_computed,
        n_insufficient_observations: cohort.n_insufficient_observations,
        n_no_observations: cohort.n_no_observations,
        coverage_pct: cohort.coverage_pct,
        missing_records_count: cohort.missing_records_count,
        missing_records: cohort.missing_records || [],
        missingness_warning: cohort.missingness_warning,
      },
      evidence: [
        {
          table: "hvvi_das_band_summary.csv",
          filter: {
            farm_slug: cohort.farm_slug,
            year: cohort.year,
            crop_history: cohort.crop_history,
            das_band: cohort.das_band,
          },
          rows: cohort.N,
        },
      ],
    };
  }

  function _answerPaddockRecords(payload, query) {
    const cohort = findCohort(payload, query);
    if (!cohort) return _cohortNotFound(query, "paddock_records");
    const rows = (cohort.paddocks || []).slice().sort(function (a, b) {
      return String(a.paddock).localeCompare(String(b.paddock));
    });
    const missing = cohort.missing_records || [];
    const answer =
      cohort.cohort_status_badge +
      ". " +
      cohort.data_line +
      ". " +
      cohort.comparison_badge +
      ". " +
      cohort.exploration_message +
      " Paddock records are listed in neutral alphabetical order, not by HVVI value. " +
      (missing.length
        ? missing.map(function (r) { return r.missing_message; }).join(" ")
        : "All managed paddocks in this cohort are computed.") +
      " " +
      HVVI_DEFINITION;
    return {
      ok: true,
      intent: "paddock_records",
      cohort_key: cohort.key,
      messages: [
        cohort.cohort_status_badge,
        cohort.data_line,
        cohort.comparison_badge,
        MESSAGES.paddock_exploration_heading,
      ],
      answer_text: answer,
      ordered_by: "paddock_name_alphabetical_neutral",
      rows: rows.map(function (r) {
        return {
          selection_id: r.selection_id,
          paddock: r.paddock,
          unit_key: r.unit_key,
          area_ha: r.area_ha,
          variety: r.variety,
          sowing_date: r.sowing_date,
          hvvi_status: r.hvvi_status,
          paddock_status_label: r.paddock_status_label,
          paddock_status_detail: r.paddock_status_detail,
          missing_reason: r.missing_reason || null,
          missing_message: r.missing_message || null,
          is_computed: r.is_computed,
          retained_in_coverage: true,
          n_scenes_in_band: r.n_scenes_in_band,
          n_base_valid_in_band: r.n_base_valid_in_band,
          n_hvvi_observations: r.n_hvvi_observations,
          min_required_hvvi_observations: r.min_required_hvvi_observations,
          hvvi_median_spatial_cv_pct: r.is_computed ? r.hvvi_median_spatial_cv_pct : null,
          hvvi_q1_spatial_cv_pct: r.is_computed ? r.hvvi_q1_spatial_cv_pct : null,
          hvvi_q3_spatial_cv_pct: r.is_computed ? r.hvvi_q3_spatial_cv_pct : null,
          hvvi_iqr_spatial_cv_pct: r.is_computed ? r.hvvi_iqr_spatial_cv_pct : null,
          hvvi_mean_spatial_cv_pct: r.is_computed ? r.hvvi_mean_spatial_cv_pct : null,
          hvvi_sd_spatial_cv_pct: r.is_computed ? r.hvvi_sd_spatial_cv_pct : null,
          support_first_date: r.support_first_date,
          support_last_date: r.support_last_date,
        };
      }),
      missing_records: missing,
      coverage: {
        N: cohort.N,
        n_computed: cohort.n_computed,
        coverage_pct: cohort.coverage_pct,
        n_insufficient_observations: cohort.n_insufficient_observations,
        n_no_observations: cohort.n_no_observations,
        warning: cohort.missingness_warning,
      },
      evidence: [
        {
          table: "hvvi_das_band_summary.csv",
          filter: {
            farm_slug: cohort.farm_slug,
            year: cohort.year,
            crop_history: cohort.crop_history,
            das_band: cohort.das_band,
          },
          rows: cohort.N,
        },
      ],
    };
  }

  function _answerComparePaddocks(payload, query) {
    const cohort = findCohort(payload, query);
    if (!cohort) return _cohortNotFound(query, "compare_paddocks");
    const result = evaluatePaddockComparison(cohort, query.selected_paddock_ids || []);
    return Object.assign({}, result, {
      intent: "compare_paddocks",
      evidence: [
        {
          table: "hvvi_das_band_summary.csv",
          filter: {
            farm_slug: cohort.farm_slug,
            year: cohort.year,
            crop_history: cohort.crop_history,
            das_band: cohort.das_band,
          },
          rows: cohort.N,
        },
      ],
    });
  }

  function _answerClimateContext(payload, query) {
    const rows = ((payload.environment && payload.environment.climate) || []).filter(function (r) {
      if (query.farm_slug && r.farm_slug !== query.farm_slug) return false;
      if (query.year !== undefined && query.year !== null && query.year !== "" && Number(r.year) !== Number(query.year)) return false;
      if (query.period && r.period !== query.period) return false;
      return true;
    });
    if (!rows.length) {
      return {
        ok: false,
        intent: "climate_context",
        error: "climate_context_not_found",
        answer_text: "No validated climate context rows match the selection.",
        messages: ["No climate rows match the selection."],
        rows: [],
        evidence: [],
      };
    }
    const incomplete = rows.filter(function (r) { return !r.period_complete; });
    function hasValue(value) {
      return value !== null && value !== undefined && value !== "" && !Number.isNaN(Number(value));
    }
    function fmtValue(value, digits) {
      return hasValue(value) ? Number(value).toFixed(digits) : "not available";
    }
    function rowContext(r) {
      const parts = [];
      parts.push("farm " + (r.farm_label || r.farm_slug || "not available"));
      parts.push("year " + (hasValue(r.year) ? String(r.year) : "not available"));
      parts.push(
        "period " + (r.period_label || r.period || "not available") +
        (r.period_start && r.period_end ? " (" + r.period_start + " to " + r.period_end + ")" : "")
      );
      parts.push("rainfall total " + fmtValue(r.rain_total_mm, 1) + " mm");
      parts.push("GDD base 0 °C sum " + fmtValue(r.gdd_base0_sum, 1) + " °C-days");
      parts.push("mean temperature " + fmtValue(r.tmean_mean_c, 1) + " °C");
      parts.push(
        "period completeness " +
        (r.period_complete
          ? "complete"
          : "incomplete — flagged period_complete=false") +
        " (" +
        (hasValue(r.observed_days) ? String(r.observed_days) : "not available") +
        " of " +
        (hasValue(r.expected_days) ? String(r.expected_days) : "not available") +
        " days observed)"
      );
      return parts.join(", ");
    }
    const rowContexts = rows.map(rowContext);
    const incompleteYears = Array.from(
      new Set(incomplete.map(function (r) { return String(r.year); }))
    ).sort();
    const cutoffs = Array.from(
      new Set(
        incomplete
          .map(function (r) { return r.common_reporting_cutoff; })
          .filter(function (v) { return v !== null && v !== undefined && v !== ""; })
          .map(String)
      )
    ).sort();
    let completenessNote = "";
    if (incomplete.length) {
      completenessNote =
        incompleteYears.join(", ") +
        " calendar-year metrics are partial" +
        (cutoffs.length ? " through " + cutoffs.join(", ") : "") +
        " where flagged period_complete=false. ";
    }
    const refreshIds = Array.from(
      new Set(
        rows
          .filter(function (r) { return r.weather_overlay_applied && r.weather_overlay_refresh_id; })
          .map(function (r) { return String(r.weather_overlay_refresh_id); })
      )
    ).sort();
    const historyCutoffs = Array.from(
      new Set(
        rows
          .map(function (r) { return r.history_preserved_through; })
          .filter(function (v) { return v !== null && v !== undefined && v !== ""; })
          .map(String)
      )
    ).sort();
    const overlayNote = refreshIds.length
      ? "Approved additive SILO refresh " + refreshIds.join(", ") +
        " appends only new dates after preserved base history" +
        (historyCutoffs.length ? " through " + historyCutoffs.join(", ") : "") +
        "; historical revisions are quarantined and not applied. "
      : "";
    let answer =
      "Climate summaries are SILO farm-level grid context only; they do not imply paddock-level climate differences. " +
      "No long-term anomaly or rainfall percentile is calculated because no historical baseline exists in these inputs. " +
      rows.length +
      " matching row(s); " +
      incomplete.length +
      " flagged incomplete for the stated period. " +
      completenessNote +
      overlayNote +
      "Selected validated climate context: " +
      rowContexts.join("; ") +
      ".";
    return {
      ok: true,
      intent: "climate_context",
      messages: ["Farm-level SILO climate context only", "No long-term anomaly or percentile calculated"],
      answer_text: answer,
      context: rowContexts,
      rows: rows,
      limitations: rows[0].limitations || null,
      evidence: [{ table: "climate_farm_season_context.csv", rows: rows.length }],
    };
  }

  function _answerPastureScope(payload, query) {
    const allRows = ((payload.vegetation && payload.vegetation.pasture_scope) || []).filter(function (r) {
      if (query.farm_slug && r.farm_slug !== query.farm_slug) return false;
      return true;
    });
    const established = allRows.filter(function (r) { return r.pasture_class === "established_pasture"; });
    const sown = allRows.filter(function (r) { return r.pasture_class === "sown_pasture"; });
    const establishedSummary = (((payload.vegetation || {}).pasture_established_summary) || []).filter(function (r) {
      return !query.farm_slug || r.farm_slug === query.farm_slug;
    });
    const obs = establishedSummary.reduce(function (total, row) {
      return total + Number(row.n_hvvi_observations || 0);
    }, 0);
    const answer =
      "Pasture handling is separate from crop DAS HVVI. Established pasture: " +
      established.length +
      " field-year(s) with April 1–November 30 calendar-window spatial HVVI (" +
      obs +
      " observations); comparable_to_crop_das_hvvi=false; ranked_with_crop_das_hvvi=false; " +
      "never compared with or ranked against crop DAS HVVI. Sown pasture: " +
      sown.length +
      " field-year(s) remain calendar NDVI context only with no HVVI and no monthly HVVI. " +
      HVVI_DEFINITION;
    return {
      ok: true,
      intent: "pasture_scope",
      messages: [
        "Established pasture: separate Apr 1–Nov 30 calendar-window spatial HVVI — not comparable to crop DAS HVVI",
        "Sown pasture: calendar NDVI context only — no HVVI",
      ],
      answer_text: answer,
      established_pasture: established,
      established_summary: establishedSummary,
      sown_pasture: sown,
      evidence: [
        { table: "hvvi_pasture_scope.csv", rows: allRows.length },
        { table: "hvvi_pasture_established_calendar_summary.csv", rows: establishedSummary.length },
      ],
    };
  }

  function _answerThresholdsPolicy(payload) {
    const summary = (payload && payload.cohort_summary) || {};
    const answer =
      "Cohort governance rules: minimum 10 computed records; Eligible at 80% coverage or above; " +
      "Qualified at 70% to below 80% coverage with a caution label; sparse crops (fewer than 10 crop field-years) " +
      "are suppressed from comparative claims. These thresholds are dashboard governance safeguards, " +
      "not statistically validated confidence thresholds, sample-size or power calculations, or evidence that " +
      "computed subsets are representative. Current validated scope: " +
      (summary.total_cohorts || 0) +
      " cohorts; " +
      (summary.eligible_count || 0) +
      " Eligible; " +
      (summary.qualified_count || 0) +
      " Qualified; " +
      (summary.descriptive_only_count || 0) +
      " descriptive only; " +
      (summary.pairwise_comparison_eligible_count || 0) +
      " pairwise-comparison-eligible. Missing records are retained in cohort denominators and are never zero-filled. " +
      HVVI_DEFINITION;
    return {
      ok: true,
      intent: "thresholds_policy",
      messages: [
        "Minimum 10 computed records",
        "Eligible: ≥80% coverage; Qualified: 70–<80% coverage",
        "Sparse-crop suppression: fewer than 10 crop field-years",
        "Governance safeguards — not statistically validated confidence thresholds",
      ],
      answer_text: answer,
      policy: THRESHOLD_POLICY,
      summary: {
        total_cohorts: summary.total_cohorts,
        eligible_count: summary.eligible_count,
        qualified_count: summary.qualified_count,
        descriptive_only_count: summary.descriptive_only_count,
        pairwise_comparison_eligible_count: summary.pairwise_comparison_eligible_count,
      },
      evidence: [
        { table: "hvvi_das_band_summary.csv", rows: summary.das_band_rows },
      ],
    };
  }

  function _answerMissingness(payload, query) {
    const cohort = findCohort(payload, query);
    if (cohort) {
      const messages = [
        cohort.data_line,
        "Missing records: " + cohort.missing_records_count,
        "Coverage: " + formatPct(cohort.coverage_pct),
      ];
      cohort.missing_records.forEach(function (r) {
        messages.push(r.paddock + ": " + r.paddock_status_detail);
      });
      if (cohort.missingness_warning) messages.push(cohort.missingness_warning);
      const answer =
        cohort.data_line +
        " Missing records: " +
        cohort.missing_records_count +
        " (" +
        cohort.n_insufficient_observations +
        " insufficient observations; " +
        cohort.n_no_observations +
        " no observations). " +
        (cohort.missing_records.length
          ? cohort.missing_records.map(function (r) { return r.missing_message; }).join(" ")
          : "No missing records in this cohort.") +
        (cohort.missingness_warning ? " " + cohort.missingness_warning : "");
      return {
        ok: true,
        intent: "missingness",
        cohort_key: cohort.key,
        messages: messages,
        answer_text: answer,
        cohort_missingness: {
          N: cohort.N,
          n_computed: cohort.n_computed,
          n_insufficient_observations: cohort.n_insufficient_observations,
          n_no_observations: cohort.n_no_observations,
          coverage_pct: cohort.coverage_pct,
          missing_records: cohort.missing_records,
          warning: cohort.missingness_warning,
        },
        evidence: [
          {
            table: "hvvi_das_band_summary.csv",
            filter: {
              farm_slug: cohort.farm_slug,
              year: cohort.year,
              crop_history: cohort.crop_history,
              das_band: cohort.das_band,
            },
            rows: cohort.N,
          },
        ],
      };
    }
    const conc = ((payload && payload.cohort_summary) || {}).missingness_concentration || {};
    const notes = (conc.notes || []).join(" ");
    return {
      ok: true,
      intent: "missingness",
      messages: ["Missingness disclosure", "Computed subsets may not be representative"],
      answer_text:
        (notes || "No missing field-year-band rows in this dashboard scope.") +
        " Missing records are retained in cohort denominators and are never zero-filled. " +
        "Computed subsets may not be representative of all managed field-years.",
      concentration: conc,
      evidence: [
        {
          table: "hvvi_das_band_summary.csv",
          rows: (payload.cohort_summary || {}).das_band_rows,
        },
      ],
    };
  }

  function answerQuery(payload, query) {
    const q = query || {};
    const intent = q.intent;
    if (!payload) {
      return {
        ok: false,
        intent: intent || null,
        error: "payload_missing",
        answer_text: "No validated dashboard payload is loaded.",
        messages: ["No payload loaded."],
        evidence: [],
      };
    }
    switch (intent) {
      case "cohort_status":
        return _answerCohortStatus(payload, q);
      case "paddock_records":
        return _answerPaddockRecords(payload, q);
      case "compare_paddocks":
        return _answerComparePaddocks(payload, q);
      case "climate_context":
        return _answerClimateContext(payload, q);
      case "pasture_scope":
        return _answerPastureScope(payload, q);
      case "thresholds_policy":
        return _answerThresholdsPolicy(payload);
      case "missingness":
        return _answerMissingness(payload, q);
      default:
        return {
          ok: false,
          intent: intent || null,
          error: "unsupported_intent",
          answer_text:
            "Unsupported structured query intent. This offline dashboard answers only its documented deterministic query intents; no live AI service is called.",
          messages: ["Unsupported structured query intent."],
          evidence: [],
        };
    }
  }

  function statusGlyph(label) {
    const text = String(label || "").toLowerCase();
    if (text.indexOf("computed") >= 0 || text.indexOf("eligible") >= 0) return "●";
    if (text.indexOf("insufficient") >= 0 || text.indexOf("qualified") >= 0 || text.indexOf("warning") >= 0) return "▲";
    if (text.indexOf("no observation") >= 0) return "■";
    if (text.indexOf("descriptive") >= 0 || text.indexOf("exploratory") >= 0) return "◆";
    return "○";
  }

  return {
    HVVI_DEFINITION: HVVI_DEFINITION,
    THRESHOLD_POLICY: THRESHOLD_POLICY,
    COMPARISON_LABEL_DESCRIPTIVE: COMPARISON_LABEL_DESCRIPTIVE,
    MESSAGES: MESSAGES,
    formatPct: formatPct,
    formatNum: formatNum,
    cohortKey: cohortKey,
    getCohortByKey: getCohortByKey,
    findCohort: findCohort,
    listCohorts: listCohorts,
    findPaddock: findPaddock,
    createSelectionState: createSelectionState,
    setCohortScope: setCohortScope,
    togglePaddockSelection: togglePaddockSelection,
    validatePaddockSelection: validatePaddockSelection,
    evaluatePaddockComparison: evaluatePaddockComparison,
    answerQuery: answerQuery,
    statusGlyph: statusGlyph,
  };
});
