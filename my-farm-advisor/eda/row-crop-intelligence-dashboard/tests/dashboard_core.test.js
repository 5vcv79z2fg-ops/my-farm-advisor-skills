"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const SKILL_ROOT = path.join(__dirname, "..");
const core = require(path.join(SKILL_ROOT, "src", "dashboard_assets", "dashboard_core.js"));

function loadPayload() {
  const envPath = process.env.RCID_PAYLOAD_PATH;
  if (envPath && fs.existsSync(envPath)) {
    return JSON.parse(fs.readFileSync(envPath, "utf8"));
  }
  const runtimeRoot =
    process.env.DATA_PIPELINE_DATA_ROOT || path.join(os.homedir(), "my-farm-advisor-runtime");
  const htmlPath = path.join(
    runtimeRoot,
    "row-crop-intelligence-dashboard",
    "dashboard",
    "row_crop_intelligence_dashboard_all.html"
  );
  if (!fs.existsSync(htmlPath)) return null;
  const html = fs.readFileSync(htmlPath, "utf8");
  const match = html.match(
    /<script type="application\/json" id="dashboard-payload">([\s\S]*?)<\/script>/
  );
  assert.ok(match, "dashboard payload JSON script block not found in built HTML");
  return JSON.parse(match[1]);
}

const payload = loadPayload();

test("HVVI definition and threshold policy wording are safe", () => {
  assert.match(core.HVVI_DEFINITION, /within-paddock spatial variability/i);
  assert.match(core.HVVI_DEFINITION, /spatial CV/i);
  assert.match(core.HVVI_DEFINITION, /not a crop performance, soil health or quality score/i);
  assert.equal(core.THRESHOLD_POLICY.min_computed_records, 10);
  assert.equal(core.THRESHOLD_POLICY.eligible_coverage_pct, 80);
  assert.equal(core.THRESHOLD_POLICY.qualified_min_coverage_pct, 70);
  assert.equal(core.THRESHOLD_POLICY.sparse_crop_min_field_years, 10);
  assert.match(core.THRESHOLD_POLICY.interpretation, /governance safeguards, not statistically validated/i);
  assert.equal(core.COMPARISON_LABEL_DESCRIPTIVE, "Descriptive difference — not statistically tested");
  assert.equal(core.MESSAGES.exploratory_only, "Selected paddock inspection — exploratory only");
  assert.equal(
    core.MESSAGES.descriptive_only,
    "Cohort status: Descriptive only — not eligible for cohort comparison"
  );
  assert.equal(
    core.MESSAGES.eligible_no_peer,
    "Comparison status: Comparison unavailable — no eligible peer"
  );
  assert.equal(
    core.MESSAGES.paddock_exploration_heading,
    "Explore individual paddock records — exploratory only"
  );
});

test("actual payload cohort status/coverage/missingness fidelity", (t) => {
  if (!payload) return t.skip("payload not built yet");
  assert.equal(payload.meta.farm_scope, "all");
  assert.equal(payload.cohorts.length, 117);
  assert.equal(payload.cohort_summary.total_cohorts, 117);
  assert.equal(payload.cohort_summary.farm_year_crop_combinations, 39);
  assert.equal(payload.cohort_summary.das_band_rows, 447);
  assert.equal(payload.cohort_summary.sown_crop_field_years, 149);
  assert.equal(payload.cohort_summary.eligible_count, 4);
  assert.equal(payload.cohort_summary.qualified_count, 0);
  assert.equal(payload.cohort_summary.descriptive_only_count, 113);
  assert.equal(payload.cohort_summary.pairwise_comparison_eligible_count, 0);

  const k = core.getCohortByKey(payload, "kanoona|2023|Canola|0-59");
  assert.ok(k);
  assert.equal(k.N, 10);
  assert.equal(k.n_computed, 9);
  assert.equal(k.coverage_pct, 90);
  assert.equal(k.data_status, "descriptive_only");
  assert.equal(
    k.cohort_status_badge,
    "Cohort status: Descriptive only — not eligible for cohort comparison (fewer than 10 computed records)"
  );
  assert.match(k.data_line, /Data: 9 of 10 computed \(90\.0%\)/);
  assert.equal(k.comparison_available, false);
  assert.equal(k.comparison_peer_count, 0);
  assert.equal(k.comparison_status, "unavailable_descriptive_only");
  assert.match(k.comparison_badge, /Comparison unavailable — descriptive-only cohort/);
  assert.equal(k.exploration_available, true);
  assert.equal(k.missing_records_count, 1);
  assert.equal(k.missing_records.length, 1);
  const far = k.missing_records[0];
  assert.equal(far.paddock, "Far Manning");
  assert.equal(far.paddock_status_label, "Insufficient observations");
  assert.equal(far.missing_reason, "insufficient observations (2 of 3 required)");
  assert.equal(far.retained_in_coverage, true);
  assert.match(far.missing_message, /remains visible and retained/);
  assert.match(far.missing_message, /not zero-filled/);
  assert.match(far.missing_message, /Numeric comparison is unavailable/);
  assert.match(far.missing_message, /insufficient observations \(2 of 3 required\)/);
  // Missing paddock remains in cohort rows with null metrics, not zero-filled.
  const row = core.findPaddock(k, "Far Manning");
  assert.ok(row);
  assert.equal(row.is_computed, false);
  assert.equal(row.hvvi_median_spatial_cv_pct, null);
  assert.equal(row.hvvi_q1_spatial_cv_pct, null);
  assert.equal(row.hvvi_q3_spatial_cv_pct, null);
  // Cohorts never contain pasture records.
  payload.cohorts.forEach((c) => {
    assert.equal(c.domain, "sown_crop");
    c.paddocks.forEach((p) => {
      assert.notEqual(p.pasture_class, "established_pasture");
      assert.notEqual(p.pasture_class, "sown_pasture");
    });
  });
});

test("eligible cohort has no eligible peer and comparison stays unavailable", (t) => {
  if (!payload) return t.skip("payload not built yet");
  const e = core.getCohortByKey(payload, "kanoona|2023|Canola|60-119");
  assert.ok(e);
  assert.equal(e.data_status, "eligible");
  assert.equal(e.cohort_status_badge, "Cohort status: Data eligible — Eligible");
  assert.equal(e.coverage_pct, 100);
  assert.equal(e.comparison_peer_count, 0);
  assert.equal(e.comparison_available, false);
  assert.equal(e.comparison_status, "unavailable_no_eligible_peer");
  assert.equal(e.comparison_badge, "Comparison status: Comparison unavailable — no eligible peer");
  assert.match(e.comparison_message, /no other eligible cohort matches/);
  // Every eligible cohort in this dataset lacks a peer; pair eligibility is 0.
  const eligible = payload.cohorts.filter((c) => c.data_status === "eligible");
  assert.equal(eligible.length, 4);
  eligible.forEach((c) => {
    assert.equal(c.comparison_available, false);
    assert.equal(c.comparison_peer_count, 0);
  });
});

test("paddock selection is cohort-scoped, neutral-ordered and invalidates on cohort change", (t) => {
  if (!payload) return t.skip("payload not built yet");
  const k = core.getCohortByKey(payload, "kanoona|2023|Canola|0-59");
  const other = payload.cohorts.find((c) => c.farm_slug !== "kanoona" && c.paddocks.length > 0);
  assert.ok(k && other);

  // Cohort-scoped selection; changing cohort clears selection and reports invalidation.
  let state = core.createSelectionState(k.key);
  const computed1 = k.paddocks.find((p) => p.is_computed);
  const computed2 = k.paddocks.filter((p) => p.is_computed)[1];
  let res = core.togglePaddockSelection(state, k, computed1.selection_id);
  assert.equal(res.ok, true);
  state = res.state;
  assert.deepEqual(state.selected_ids, [computed1.selection_id]);
  const switched = core.setCohortScope(state, k.key.replace("0-59", "60-119"));
  assert.deepEqual(switched.selected_ids, []);
  assert.equal(switched.invalidated, true);
  assert.equal(switched.last_message, core.MESSAGES.selection_invalidated);
  // Selection cannot cross cohorts.
  res = core.togglePaddockSelection(state, other, other.paddocks[0].selection_id);
  assert.equal(res.ok, false);
  assert.equal(res.message, core.MESSAGES.selection_invalidated);
  assert.deepEqual(res.state.selected_ids, []);

  // Missing/insufficient selected blocks numeric side-by-side and difference display.
  state = core.createSelectionState(k.key);
  state = core.togglePaddockSelection(state, k, computed1.selection_id).state;
  state = core.togglePaddockSelection(state, k, "Far Manning").state;
  const blocked = core.evaluatePaddockComparison(k, state.selected_ids);
  assert.equal(blocked.ok, false);
  assert.equal(blocked.numeric_available, false);
  assert.equal(blocked.reason, "selected_missing_or_insufficient_record");
  assert.equal(blocked.label, "Selected paddock inspection — exploratory only");
  assert.equal(blocked.difference_label, undefined);
  assert.equal(blocked.differences, undefined);
  assert.equal(blocked.blocked_records.length, 1);
  assert.equal(blocked.blocked_records[0].paddock, "Far Manning");
  assert.equal(blocked.blocked_records[0].retained_in_coverage, true);
  assert.match(blocked.answer_text, /Numeric comparison unavailable/);
  assert.match(blocked.answer_text, /not zero-filled/);
  assert.match(blocked.answer_text, /Cohort status: Descriptive only — not eligible for cohort comparison/);
  // Selected missing paddock does not expose numeric HVVI nor a zero placeholder.
  const blockingRow = blocked.selected_paddocks.find((r) => r.paddock === "Far Manning");
  assert.equal(blockingRow.hvvi_median_spatial_cv_pct, null);
  assert.equal(blockingRow.is_computed, false);

  // Two computed paddocks in same cohort -> exploratory descriptive difference allowed.
  const two = core.evaluatePaddockComparison(k, [computed1.selection_id, computed2.selection_id]);
  assert.equal(two.ok, true);
  assert.equal(two.numeric_available, true);
  assert.equal(two.side_by_side.length, 2);
  assert.equal(two.differences.length, 1);
  assert.equal(two.differences[0].label, "Descriptive difference — not statistically tested");
  assert.ok(two.differences[0].absolute_difference_percentage_points >= 0);
  assert.match(two.answer_text, /not statistically tested/);
  assert.match(two.answer_text, /within-paddock spatial variability/);
  assert.match(two.answer_text, /not a crop performance, soil health or quality score/i);
  assert.doesNotMatch(two.answer_text, /\b(best|worst|top|highest|lowest|significant)\b/i);

  // Cross-scope selection in direct evaluator is blocked.
  const cross = core.evaluatePaddockComparison(k, [computed1.selection_id, other.paddocks[0].selection_id]);
  assert.equal(cross.ok, false);
  assert.equal(cross.numeric_available, false);
  assert.equal(cross.reason, "cross_scope_selection");
  assert.match(cross.answer_text, /must belong to the same farm, year, crop, DAS band and domain/);

  // Fewer than two selected is blocked.
  const one = core.evaluatePaddockComparison(k, [computed1.selection_id]);
  assert.equal(one.ok, false);
  assert.equal(one.numeric_available, false);
  assert.equal(one.reason, "fewer_than_two_selected");
});

test("structured query intents are deterministic, restricted and evidence-linked", (t) => {
  if (!payload) return t.skip("payload not built yet");
  const k = core.getCohortByKey(payload, "kanoona|2023|Canola|0-59");

  const status = core.answerQuery(payload, {
    intent: "cohort_status",
    farm_slug: "kanoona",
    year: 2023,
    crop_history: "Canola",
    das_band: "0-59",
  });
  assert.equal(status.ok, true);
  assert.equal(status.cohort_key, k.key);
  assert.equal(status.cohort_status.N, 10);
  assert.equal(status.cohort_status.n_computed, 9);
  assert.equal(status.cohort_status.coverage_pct, 90);
  assert.equal(status.cohort_status.comparison_available, false);
  assert.equal(status.cohort_status.comparison_badge, "Comparison status: Comparison unavailable — descriptive-only cohort");
  assert.match(status.answer_text, /Cohort status: Descriptive only/);
  assert.match(status.answer_text, /Comparison status: Comparison unavailable/);
  assert.doesNotMatch(status.answer_text, /\b(best|worst|highest|lowest|statistically significant)\b/i);
  assert.equal(status.evidence[0].table, "hvvi_das_band_summary.csv");

  const records = core.answerQuery(payload, {
    intent: "paddock_records",
    farm_slug: "kanoona",
    year: 2023,
    crop_history: "Canola",
    das_band: "0-59",
  });
  assert.equal(records.ok, true);
  assert.equal(records.ordered_by, "paddock_name_alphabetical_neutral");
  assert.equal(records.rows.length, k.N);
  const names = records.rows.map((r) => r.paddock);
  assert.deepEqual(names, names.slice().sort((a, b) => a.localeCompare(b)));
  const farRow = records.rows.find((r) => r.paddock === "Far Manning");
  assert.equal(farRow.is_computed, false);
  assert.equal(farRow.hvvi_median_spatial_cv_pct, null);
  assert.equal(farRow.retained_in_coverage, true);
  assert.match(farRow.missing_message, /not zero-filled/);
  assert.equal(records.missing_records.length, 1);
  assert.equal(records.coverage.N, 10);

  const compare = core.answerQuery(payload, {
    intent: "compare_paddocks",
    farm_slug: "kanoona",
    year: 2023,
    crop_history: "Canola",
    das_band: "0-59",
    selected_paddock_ids: ["Far Manning"],
  });
  assert.equal(compare.ok, false);
  assert.equal(compare.numeric_available, false);
  assert.equal(compare.intent, "compare_paddocks");
  assert.equal(compare.difference_label, undefined);
  assert.doesNotMatch(compare.answer_text, /Descriptive difference — not statistically tested/);

  const climate = core.answerQuery(payload, {
    intent: "climate_context",
    farm_slug: "kanoona",
    year: 2024,
    period: "growing_season_apr_nov",
  });
  assert.equal(climate.ok, true);
  assert.equal(climate.rows.length, 1);
  const climateRow = climate.rows[0];
  assert.match(climate.answer_text, /farm-level grid context only/i);
  assert.match(climate.answer_text, /No long-term anomaly or rainfall percentile is calculated/i);
  assert.ok(climate.answer_text.includes(`farm ${climateRow.farm_label}`));
  assert.ok(climate.answer_text.includes(`year ${climateRow.year}`));
  assert.ok(climate.answer_text.includes(climateRow.period_label));
  assert.ok(climate.answer_text.includes(`${climateRow.rain_total_mm.toFixed(1)} mm`));
  assert.ok(climate.answer_text.includes(`${climateRow.gdd_base0_sum.toFixed(1)} °C-days`));
  assert.ok(climate.answer_text.includes(`${climateRow.tmean_mean_c.toFixed(1)} °C`));
  assert.equal(climate.evidence[0].table, "climate_farm_season_context.csv");
  const climate2026 = core.answerQuery(payload, {
    intent: "climate_context",
    farm_slug: "kanoona",
    year: 2026,
    period: "calendar_year",
  });
  assert.equal(climate2026.ok, true);
  assert.match(climate2026.answer_text, /incomplete — flagged period_complete=false/);
  assert.match(climate2026.answer_text, /354 of 365 days observed/);
  assert.match(climate2026.answer_text, /partial through 2026-12-20/);
  assert.match(
    climate2026.answer_text,
    /Approved additive SILO refresh 20261221 appends only new dates after preserved base history through 2026-11-30/
  );
  assert.match(climate2026.answer_text, /historical revisions are quarantined and not applied/);
  assert.match(climate2026.limitations, /quarantined and not applied/);

  const pasture = core.answerQuery(payload, { intent: "pasture_scope", farm_slug: "kanoona" });
  assert.equal(pasture.ok, true);
  assert.equal(pasture.established_pasture.length, 10);
  assert.equal(pasture.sown_pasture.length, 5);
  assert.equal(
    pasture.established_summary.reduce((s, r) => s + Number(r.n_hvvi_observations || 0), 0),
    152
  );
  assert.match(pasture.answer_text, /never compared with or ranked against crop DAS HVVI/);
  assert.match(pasture.answer_text, /comparable_to_crop_das_hvvi=false/);
  assert.match(pasture.answer_text, /ranked_with_crop_das_hvvi=false/);
  assert.match(pasture.answer_text, /sown pasture: 5 field-year\(s\) remain calendar NDVI context only with no HVVI/i);

  const policy = core.answerQuery(payload, { intent: "thresholds_policy" });
  assert.equal(policy.ok, true);
  assert.equal(policy.summary.total_cohorts, 117);
  assert.equal(policy.summary.eligible_count, 4);
  assert.equal(policy.summary.qualified_count, 0);
  assert.equal(policy.summary.descriptive_only_count, 113);
  assert.equal(policy.summary.pairwise_comparison_eligible_count, 0);
  assert.match(policy.answer_text, /not statistically validated confidence thresholds/i);
  assert.match(policy.answer_text, /never zero-filled/i);

  const missing = core.answerQuery(payload, {
    intent: "missingness",
    farm_slug: "kanoona",
    year: 2023,
    crop_history: "Canola",
    das_band: "0-59",
  });
  assert.equal(missing.ok, true);
  assert.equal(missing.cohort_missingness.missing_records.length, 1);
  assert.match(missing.answer_text, /not zero-filled/);

  const bad = core.answerQuery(payload, { intent: "free_form_llm_chat" });
  assert.equal(bad.ok, false);
  assert.equal(bad.error, "unsupported_intent");
  assert.match(bad.answer_text, /no live AI service is called/i);
});

test("narratives are deterministic, evidence-linked and free of unsupported claims", (t) => {
  if (!payload) return t.skip("payload not built yet");
  assert.ok(Array.isArray(payload.narratives));
  assert.ok(payload.narratives.length >= 8);
  assert.equal(payload.narrative_policy.deterministic, true);
  assert.equal(payload.narrative_policy.evidence_linked, true);
  assert.equal(payload.narrative_policy.live_llm_or_api_used, false);
  payload.narratives.forEach((n) => {
    assert.ok(n.id && n.section && n.title && n.text);
    assert.ok(Array.isArray(n.evidence) && n.evidence.length >= 1);
    n.evidence.forEach((e) => assert.ok(e.table && e.table.endsWith(".csv")));
    assert.doesNotMatch(n.text, /\b(best|worst|top|highest|lowest|superior|inferior|winner|loser|recommend)\b/i);
    assert.doesNotMatch(n.text, /statistically significant/i);
    assert.doesNotMatch(n.text, /peer average/i);
  });
  const governance = payload.narratives.find((n) => n.id === "cohort_governance");
  assert.ok(governance);
  assert.match(governance.text, /governance safeguards, not statistically validated confidence/i);
  assert.match(governance.text, /within-paddock spatial variability/i);
});

test("non-colour encodings and offline source constraints", () => {
  // Distinct status glyphs accompany colour badges.
  const glyphs = [
    core.statusGlyph("Computed"),
    core.statusGlyph("Insufficient observations"),
    core.statusGlyph("No observations"),
    core.statusGlyph("Descriptive only"),
  ];
  assert.equal(new Set(glyphs).size, glyphs.length);
  assert.ok(glyphs.every((g) => g.length > 0));

  // No network APIs in dashboard application/core JS or external URLs/fonts in CSS/template.
  const coreSrc = fs.readFileSync(path.join(SKILL_ROOT, "src", "dashboard_assets", "dashboard_core.js"), "utf8");
  const appSrc = fs.readFileSync(path.join(SKILL_ROOT, "src", "dashboard_assets", "dashboard_app.js"), "utf8");
  const cssSrc = fs.readFileSync(path.join(SKILL_ROOT, "src", "dashboard_assets", "dashboard.css"), "utf8");
  const templateSrc = fs.readFileSync(path.join(SKILL_ROOT, "src", "dashboard_assets", "template.html"), "utf8");
  [coreSrc, appSrc].forEach((src) => {
    assert.doesNotMatch(src, /\bfetch\s*\(/);
    assert.doesNotMatch(src, /XMLHttpRequest/);
    assert.doesNotMatch(src, /WebSocket/);
    assert.doesNotMatch(src, /sendBeacon/);
    assert.doesNotMatch(src, /https?:\/\//);
  });
  assert.doesNotMatch(cssSrc, /@import/);
  assert.doesNotMatch(cssSrc, /url\s*\(/);
  assert.doesNotMatch(cssSrc, /https?:\/\//);
  assert.doesNotMatch(templateSrc, /<script[^>]+src=/i);
  assert.doesNotMatch(templateSrc, /<link[^>]+href=/i);
  assert.doesNotMatch(templateSrc, /<img[^>]+src=/i);
  assert.doesNotMatch(templateSrc, /https?:\/\//);
});
