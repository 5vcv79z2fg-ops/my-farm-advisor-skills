"use strict";

/*
 * Rescue UI behavioural tests for the generated Row Crop Intelligence
 * Dashboard (22 Dec 2026 farmer-facing brief).
 *
 * These tests execute the embedded dashboard_core.js and dashboard_app.js from
 * the generated HTML against the dependency-free DOM harness and drive real
 * controls (select changes, search input, button clicks). They do not replace
 * the manual rendered visual review (accepted 22 Dec 2026) or a comprehensive
 * human accessibility assessment (not performed).
 */

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");

const { loadDashboard, listHtmlViews } = require("./dashboard_dom_harness.js");

const VIEWS = listHtmlViews();
const VIEW_BY_SCOPE = new Map(VIEWS.map((v) => [v.scope, v]));

const EXPECTED_HEADINGS = [
  ["heading-overview", "Your farm at a glance"],
  ["heading-history", "Crop history"],
  ["heading-vegetation", "Crop development"],
  ["heading-climate", "Climate & landscape"],
  ["heading-intelligence", "Farm insights"],
];

const BANNED_TEXT = [
  /validated farms/i,
  /validated data/i,
  /phase 2/i,
  /\bcohorts?\b/i,
  /\bDAS\b/,
  /governance safeguards/i,
  /\bdeterministic query\b/i,
  /\bmissingness\b/i,
  /\bcomputed subset\b/i,
  /field-year-band/i,
  /claim safeguard/i,
  /non_prescriptive_investigation_prompt/i,
  /runtime_field_id/i,
  /valid_base/i,
  /period_complete/i,
  /decision_grade/i,
  /\.csv\b/i,
  /\bunit_key\b/i,
  /\bfarm_slug\b/i,
  /crop_history/i,
  /\barea_ha\b/i,
  /\bprovenance\b/i,
  /\bgeometry reconciliation\b/i,
  /\bstructured query\b/i,
  /explore your data/i,
];

function viewAvailable(scope) {
  const v = VIEW_BY_SCOPE.get(scope);
  return Boolean(v && fs.existsSync(v.path));
}

function loadView(scope) {
  const v = VIEW_BY_SCOPE.get(scope);
  assert.ok(v, `unknown view scope: ${scope}`);
  return loadDashboard(v.path);
}

function renderedText(root) {
  const parts = [];
  function walk(node) {
    if (!node) return;
    if (node.nodeType === 3) {
      parts.push(node.textContent);
      return;
    }
    if (node.nodeType !== 1) return;
    if (node.tagName === "SCRIPT" || node.tagName === "STYLE") return;
    for (const child of node.children) walk(child);
  }
  walk(root);
  return parts.join(" ").replace(/\s+/g, " ").trim();
}

function assertClean(d, context) {
  assert.deepEqual(d.recorded.consoleErrors, [], `console errors: ${context}`);
  assert.deepEqual(d.recorded.consoleWarnings, [], `console warnings: ${context}`);
  assert.deepEqual(d.recorded.networkCalls, [], `network calls: ${context}`);
  assert.deepEqual(d.errors, [], `uncaught errors: ${context}`);
}

function compact(el) {
  return (el ? el.textContent : "").replace(/\s+/g, " ").trim();
}

test("all seven generated views boot offline with the five farmer-facing sections", (t) => {
  assert.equal(VIEWS.length, 7);
  for (const view of VIEWS) {
    if (!fs.existsSync(view.path)) return t.skip("dashboard runtime outputs not built");
    const d = loadDashboard(view.path);
    assertClean(d, view.scope);

    for (const [id, text] of EXPECTED_HEADINGS) {
      const heading = d.getById(id);
      assert.ok(heading, `${view.scope}: ${id} exists`);
      assert.equal(heading.tagName, "H2");
      assert.equal(compact(heading), text, `${view.scope}: ${id}`);
    }
    assert.equal(d.getById("section-overview").classList.contains("active"), true);
    assert.equal(d.getById("section-history").hidden, true);
    assert.equal(d.getById("section-vegetation").hidden, true);
    assert.equal(d.getById("section-climate").hidden, true);
    assert.equal(d.getById("section-intelligence").hidden, true);

    // Rendered user-facing text (excluding scripts/styles/payload) has no
    // developer terminology. Removed developer containers stay absent.
    const text = renderedText(d.document.body);
    for (const pattern of BANNED_TEXT) {
      assert.ok(!pattern.test(text), `${view.scope}: banned text ${pattern}`);
    }
    for (const removedId of [
      "query-form",
      "narrative-list",
      "history-transitions-disclosure",
      "history-variety-wrap",
      "climate-monthly-table-wrap",
      "climate-soil-table-wrap",
      "insights-library-disclosure",
      "explore-data",
      "pasture-panel",
    ]) {
      assert.equal(d.getById(removedId), null, `${view.scope}: removed ${removedId}`);
    }
    // Compact sticky nav exposes exactly the five sections and global selectors.
    const navButtons = d.queryAll(".section-nav .nav-button");
    assert.equal(navButtons.length, 5);
    assert.ok(d.getById("farm-select"));
    assert.ok(d.getById("season-select"));
    assert.ok(d.getById("section-vegetation").textContent.includes("Crop development"));
    assert.ok(d.getById("section-climate").textContent.includes("Mapped soil estimates provide general guidance and should be checked against soil sampling."));
    assert.ok(
      d.getById("hvvi-interpretation").textContent.includes(
        "HVVI measures variation in vegetation greenness within a paddock. Greater variability does not necessarily mean poorer crop health."
      )
    );
  }
});

test("Overview: four calculated KPIs, crop-only crop mix, solid crop colours and interactive maps", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "overview");
  assert.equal(d.getById("farm-select").value, "all");
  assert.equal(d.getById("season-select").value, "2026");

  const kpis = d.queryAll(".metric-card").map(compact);
  assert.equal(kpis.length, 4);
  assert.match(kpis[0], /Managed area\s*2,063 ha/);
  assert.match(kpis[1], /Active farms\s*5/);
  assert.match(kpis[2], /Paddocks\s*30/);
  assert.match(kpis[3], /Crop types\s*3/);
  assert.ok(/excluding pasture/i.test(kpis[3]));

  // Crop mix excludes historical pasture from its denominator, and notes it separately.
  const mix = d.lastPlotlyCall("chart-crop-mix");
  assert.ok(mix, "crop mix rendered");
  const cropNames = mix.traces.map((tr) => tr.name || (tr.labels || []).join("|"));
  assert.ok(!cropNames.join(" ").toLowerCase().includes("pasture"), "crop mix excludes pasture");
  const mixText = JSON.stringify(mix.traces) + JSON.stringify(mix.layout || {});
  assert.match(mixText, /55\.1|Canola/);
  assert.match(compact(d.getById("crop-mix-note")), /Historical pasture .* excluded from crop-mix percentages/i);

  // Crop colours are the approved solid palette.
  const appSource = d.html.match(/#F5B700/g) || [];
  assert.ok(appSource.length > 0);
  const area = d.lastPlotlyCall("chart-crop-area-year");
  assert.ok(area && area.traces.length >= 3, "annual crop area chart rendered");

  // Five maps for the five farms with cropping records; Rio is identified as no-record.
  const host = d.getById("overview-map-host");
  assert.ok(host.textContent.includes("No cropping records for Rio in 2026."));
  assert.equal(host.textContent.includes("Kanoona"), true);
  const mapCalls = d.recorded.plotlyCalls.filter((c) => /^overview-map-\d+$/.test(c.id));
  assert.ok(mapCalls.length >= 5);
  // Hover contract: structured customdata + static hovertemplate (never
  // `.text`/hoverinfo text) with paddock, area, crop, variety and sowing date.
  assert.ok(area.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  const firstMap = d.lastPlotlyCall("overview-map-0");
  assert.equal(firstMap.traces[0].text, undefined);
  assert.equal(firstMap.traces[0].hoverinfo, undefined);
  assert.match(firstMap.traces[0].hovertemplate, /Crop: %\{customdata\[3\]\}/);
  const hover = (firstMap.traces[0].customdata || []).find((x) => x && x[3]);
  assert.ok(hover, "map hover data present");
  assert.equal(typeof hover[0], "string");
  assert.match(String(hover[2]), /^\d/);
  assert.ok(hover[4] !== undefined && hover[5] !== undefined);

  // Historical pasture never appears on Overview maps (Kanoona Pump Lane 2026).
  let kanoonaMap = null;
  for (const call of d.recorded.plotlyCalls) {
    if (!/^overview-map-\d+$/.test(call.id)) continue;
    if (JSON.stringify(call.traces).includes("Kanoona")) kanoonaMap = call;
  }
  assert.ok(kanoonaMap, "Kanoona map found");
  assert.ok(!JSON.stringify(kanoonaMap.traces).includes("Pump Lane"));

  // Overview year bars are selectable and update the global season selector.
  d.emitPlotClick("chart-crop-area-year", { x: "2024" });
  assert.equal(d.getById("season-select").value, "2024");
  assert.equal(d.getById("history-year-to").value, "2024");
  assert.equal(d.getById("climate-season").value, "2024");
  assertClean(d, "overview year click");
});

test("Crop History: area toggle, timeline crop toggling, sowing calendar and searchable records", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "history");

  // Area-mode toggle lives in the "Crop area by season" card, not the
  // top history controls panel, while keeping its DOM id and behaviour.
  assert.equal(d.getById("history-controls").querySelector("#history-area-mode"), null);
  let areaCard = d.getById("chart-history-area").parentNode;
  while (areaCard && !(areaCard.classList && areaCard.classList.contains("chart-card"))) areaCard = areaCard.parentNode;
  assert.ok(areaCard && areaCard.querySelector("#history-area-mode"), "area toggle in crop area card");

  // Area in hectares then percentage, using selected seasons and including pasture.
  const ha = d.lastPlotlyCall("chart-history-area");
  assert.equal(ha.layout.yaxis.title.text, "Area (ha)");
  assert.ok(ha.traces.some((tr) => tr.name === "Pasture – Annual Pasture"));
  assert.ok(ha.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  d.setSelect("history-area-mode", "pct");
  const pct = d.lastPlotlyCall("chart-history-area");
  assert.equal(pct.layout.yaxis.title.text, "Share of managed area (%)");
  assert.match(compact(d.getById("history-area-note")), /including pasture/i);

  // Farm/year controls update the visuals.
  d.setSelect("history-year-from", "2024");
  d.setSelect("history-year-to", "2025");
  assert.deepEqual(d.lastPlotlyCall("chart-history-area").traces[0].x, ["2024", "2025"]);
  assert.ok(!d.getById("rotation-timeline-wrap").textContent.includes("2022"));

  // Rotation timeline legend toggles crops without moving cells; reset restores.
  const beforeCells = d.queryAll("#rotation-timeline-wrap .timeline-chip").length;
  assert.ok(beforeCells > 0);
  const legendButtons = d.queryAll("#rotation-timeline-legend .crop-legend-item");
  assert.ok(legendButtons.length >= 5);
  const wheatButton = legendButtons.find((b) => b.textContent.trim() === "Wheat");
  wheatButton.click();
  assert.ok(d.queryAll("#rotation-timeline-wrap .timeline-chip.crop-hidden").length > 0);
  assert.equal(d.queryAll("#rotation-timeline-wrap .timeline-chip").length, beforeCells);
  assert.ok(d.lastPlotlyCall("chart-history-sowing").traces.length >= 1);
  d.clickButton("rotation-reset");
  assert.equal(d.queryAll("#rotation-timeline-wrap .timeline-chip.crop-hidden").length, 0);

  // Sowing calendar: calendar-day x independent of year, crop/variety toggle,
  // actual dates with hover metadata and no optimal-window language.
  const cropSow = d.lastPlotlyCall("chart-history-sowing");
  assert.ok(cropSow.traces.length >= 3);
  assert.ok(cropSow.traces.every((tr) => (tr.x || []).every((v) => typeof v === "number" && v >= 1 && v <= 366)));
  assert.ok(cropSow.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  const sampleCustom = cropSow.traces[0].customdata[0];
  assert.match(cropSow.traces[0].hovertemplate, /Crop: %\{customdata\[3\]\}<br>Variety: %\{customdata\[4\]\}<br>Sown: %\{customdata\[5\]\}<br>Area: %\{customdata\[6\]\} ha/);
  assert.match(sampleCustom[0], /^\d{1,2} \w+ \d{4}$/);
  assert.match(sampleCustom[5], /^\d{4}-\d{2}-\d{2}$/);
  assert.equal(typeof sampleCustom[6], "string");
  const note = compact(d.getById("chart-history-sowing").parentNode.querySelector(".chart-note"));
  assert.match(note, /historical records, not a recommended or optimal sowing window/i);
  // Points are restricted to the selected 2024-2025 seasons after year filtering.
  assert.ok(!/2022/.test(JSON.stringify(cropSow.traces.map((tr) => tr.customdata))));

  d.setSelect("sowing-mode", "variety");
  const varietySow = d.lastPlotlyCall("chart-history-sowing");
  const yVals = new Set(varietySow.traces.flatMap((tr) => tr.y || []));
  assert.ok(yVals.has("Calibre") && yVals.has("44Y94CL"));

  // Paddock records table: required columns, search and crop filter beside it.
  const headers = d.queryAll("#history-table-wrap th").map((th) => th.textContent.trim());
  assert.deepEqual(headers, ["Farm", "Paddock", "Season", "Crop", "Variety", "Sown", "Area (ha)"]);
  const initialRows = d.queryAll("#history-table-wrap tbody tr").length;
  assert.ok(initialRows > 0);
  const search = d.getById("history-search");
  search.value = "Kanoona";
  search.dispatchEvent({ type: "input", target: search });
  const kanoonaRows = d.queryAll("#history-table-wrap tbody tr").length;
  assert.ok(kanoonaRows > 0 && kanoonaRows < initialRows);
  d.setSelect("history-crop-filter", "Canola");
  const canolaRows = d.queryAll("#history-table-wrap tbody tr");
  assert.ok(canolaRows.length > 0 && canolaRows.length <= kanoonaRows);
  assert.ok(canolaRows.every((r) => /Canola/.test(r.textContent)));
  assert.match(compact(d.getById("history-records-count")), /records/);
});

test("Crop Development: NDVI-first, no pasture UI, gap breaks, up to three paddocks, HVVI availability", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "development");

  const section = d.getById("section-vegetation");
  // NDVI card precedes HVVI card, and no pasture analysis UI/text appears for any farm.
  const html = section.innerHTML;
  assert.ok(html.indexOf("Vegetation development (NDVI)") < html.indexOf("Within-paddock variability (HVVI)"));
  assert.ok(!/pasture/i.test(renderedText(section)), "pasture UI excluded from Crop development");

  // NDVI chart uses actual satellite dates and breaks across >30-day gaps.
  assert.equal(d.getById("ndvi-farm").value, "all");
  assert.equal(d.getById("ndvi-season").value, "2026");
  const ndvi = d.lastPlotlyCall("chart-ndvi-series");
  assert.ok(ndvi && ndvi.traces.length >= 1);
  assert.ok(ndvi.traces.every((t) => t.name && /^\w/.test(t.name) && t.hovertemplate && t.text === undefined && t.hoverinfo === undefined));
  assert.match(ndvi.traces[0].name, / · .+ · .+ · 2026$/);
  const tr = ndvi.traces[0];
  assert.ok(tr.x.some((v) => typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v)));
  assert.ok(tr.x.some((v) => v === null) || tr.y.some((v) => v === null), "gap break represented");
  let lastDate = null;
  let hasBreak = false;
  for (let i = 0; i < tr.x.length; i += 1) {
    if (tr.y[i] === null || tr.x[i] === null) {
      hasBreak = true;
      lastDate = null;
      continue;
    }
    const current = new Date(tr.x[i]);
    if (lastDate && (current - lastDate) / 86400000 > 30) {
      assert.ok(false, "line must not connect observations more than 30 days apart");
    }
    lastDate = current;
  }
  assert.ok(hasBreak || tr.x.length < 2);
  assert.match(compact(d.getById("ndvi-card").querySelector(".chart-note")), /Actual satellite observation dates/i);
  const tooltip = section.querySelector(".info-tip .tip-bubble");
  assert.match(compact(tooltip), /NDVI is an indicator of vegetation greenness/);

  // Up to three compatible paddocks; selecting compare paddocks adds traces.
  const p1 = d.getById("ndvi-paddock").value;
  const p2Options = d.getById("ndvi-paddock-2").options.map((o) => o.value).filter((v) => v && v !== p1);
  assert.ok(p2Options.length >= 2);
  d.setSelect("ndvi-paddock-2", p2Options[0]);
  assert.equal(d.lastPlotlyCall("chart-ndvi-series").traces.length, 2);
  const p3Options = d.getById("ndvi-paddock-3").options
    .map((o) => o.value)
    .filter((v) => v && v !== p1 && v !== p2Options[0]);
  d.setSelect("ndvi-paddock-3", p3Options[0]);
  assert.equal(d.lastPlotlyCall("chart-ndvi-series").traces.length, 3);

  // No silent scope broadening: Rio 2026 has no NDVI observations, shown explicitly.
  const rio = loadView("rio");
  assertClean(rio, "rio development");
  assert.match(compact(rio.getById("ndvi-note")), /No NDVI observations are available for the selected farm and season/i);
  const rioNdvi = rio.lastPlotlyCall("chart-ndvi-series");
  assert.ok(!rioNdvi || rioNdvi.traces.length === 0, "no fabricated NDVI traces");
  assert.ok(!/pasture/i.test(renderedText(rio.getById("section-vegetation"))));

  // HVVI windows use plain-English labels; availability and interpretation copy exact.
  const bands = d.getById("hvvi-band").options.map((o) => o.textContent.trim());
  assert.deepEqual(bands, [
    "0–59 days after sowing",
    "60–119 days after sowing",
    "120–179 days after sowing",
  ]);
  const tableHeaders = d.queryAll("#paddock-table-wrap th").map((th) => th.textContent.trim());
  assert.deepEqual(tableHeaders, ["Paddock", "HVVI", "Observations", "Availability"]);
  assert.ok(d.queryAll("#paddock-table-wrap tbody tr").length > 0);
  const hvviWrapper = d.getById("chart-paddock-map");
  const hvviPanels = hvviWrapper.querySelectorAll(".farm-map-panel .farm-map-plot");
  assert.ok(hvviPanels.length >= 1);
  assert.ok(hvviPanels.every((p) => /^hvvi-map-\d+$/.test(p.id)));
  const hvviLegend = compact(d.getById("hvvi-map-legend"));
  assert.match(hvviLegend, /HVVI — within-paddock spatial CV \(%\) · shared scale/);
  assert.match(hvviLegend, /Not available/);
  const hvviMapCall = d.lastPlotlyCall(hvviPanels[0].id);
  assert.ok(hvviMapCall && hvviMapCall.traces.length > 0);
  assert.ok(hvviMapCall.traces.every((t) => t.name && t.hovertemplate && t.text === undefined && t.hoverinfo === undefined));
  assert.match(hvviMapCall.traces[0].hovertemplate, /HVVI: %\{customdata\[4\]\}/);
  assert.match(hvviLegend, /%[\d.]+/);
  assert.ok(d.lastPlotlyCall("chart-paddock-dot"));
  d.setSelect("hvvi-band", "120-179");
  const hvviPanelAfter = d.getById("chart-paddock-map").querySelector(".farm-map-plot");
  assert.ok(d.lastPlotlyCall(hvviPanelAfter.id));

  // No results are stated plainly with the minimum-observation requirement;
  // missing paddocks remain listed as unavailable, never numeric zero.
  assert.equal(
    compact(rio.getById("hvvi-availability")),
    "No variability results are available for these paddocks in this period. At least three usable satellite observations are required."
  );
  const rioTable = compact(rio.getById("paddock-table-wrap"));
  assert.match(rioTable, /No paddocks are recorded for this crop and season/);
  assert.ok(!/0(\.0+)?%/.test(rioTable));
});

test("Climate & Landscape: linked same farm/season, partial December label, soil profiles", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "climate");

  // Three named subsections exist.
  const text = renderedText(d.getById("section-climate"));
  assert.ok(text.includes("Seasonal weather"));
  assert.ok(text.includes("Field-season conditions"));
  assert.ok(text.includes("Field-season weather and vegetation"));
  assert.ok(text.includes("Soil and terrain"));
  assert.ok(!/zadoks|stage ribbon/i.test(text), "no stage model or ribbon wording");

  // Multi-farm weather uses each farm's identity colour; temperature lines
  // also use distinct marker symbols. Every trace uses customdata hovertemplates.
  const FARM_IDENTITY_COLOURS = {
    Brentwood: "#315A96", Caroleese: "#168A83", Kanoona: "#D47732",
    Rio: "#8664A8", "Tullokan / Dalkeith": "#B74F75", Woodlands: "#657F39"
  };
  const initialRain = d.lastPlotlyCall("chart-climate-rain");
  assert.ok(initialRain && initialRain.traces.length >= 6);
  assert.ok(initialRain.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  initialRain.traces.forEach((tr) => {
    assert.equal(tr.marker.color, FARM_IDENTITY_COLOURS[tr.name], `${tr.name} rainfall farm identity colour`);
  });
  const initialTemp = d.lastPlotlyCall("chart-climate-monthly-temp");
  assert.ok(initialTemp && initialTemp.traces.length >= 2);
  assert.ok(initialTemp.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  assert.ok(new Set(initialTemp.traces.map((tr) => tr.line.color)).size > 1, "multi-farm temperature uses farm identity colours");
  assert.ok(new Set(initialTemp.traces.map((tr) => tr.marker.symbol)).size > 1, "multi-farm temperature uses distinct marker symbols");
  const initialMonthlyRain = d.lastPlotlyCall("chart-climate-monthly-rain");
  assert.ok(initialMonthlyRain.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));

  // Rainfall/temperature charts use the selected farm and season.
  d.setSelect("climate-farm", "brentwood");
  d.setSelect("climate-season", "2026");
  assert.equal(d.getById("climate-farm").value, "brentwood");
  assert.equal(d.getById("climate-season").value, "2026");
  assert.ok(d.lastPlotlyCall("chart-climate-rain"));
  assert.ok(d.lastPlotlyCall("chart-climate-monthly-rain"));
  assert.ok(d.lastPlotlyCall("chart-climate-monthly-temp"));
  // Single-farm rainfall/temperature keep their dedicated palette colours.
  assert.ok(d.lastPlotlyCall("chart-climate-rain").traces.every((tr) => tr.marker.color === "#5794D0"));
  assert.ok(d.lastPlotlyCall("chart-climate-monthly-rain").traces.every((tr) => tr.marker.color === "#5794D0"));
  assert.ok(d.lastPlotlyCall("chart-climate-monthly-temp").traces.every((tr) => tr.line.color === "#EF8275" && tr.marker.symbol === "circle"));
  assert.match(compact(d.getById("climate-monthly-rain-caption")), /Brentwood · 2026/);

  // Field-season hero: four stacked panels on one shared calendar axis for the
  // same farm and season (Brentwood 2026), with daily weather, percentile band,
  // event annotations, and no stage inference/ribbon or causal claim.
  const linked = d.lastPlotlyCall("chart-climate-ndvi-rain");
  assert.ok(linked, "field-season hero rendered");
  assert.ok(linked.traces.length >= 8, "four-panel hero traces");
  assert.ok(
    linked.traces.every(
      (t) =>
        t.name &&
        Array.isArray(t.customdata) &&
        t.hovertemplate &&
        /<extra><\/extra>$/.test(t.hovertemplate) &&
        t.text === undefined &&
        t.hoverinfo === undefined
    ),
    "every hero trace has a descriptive name, customdata and static hovertemplate"
  );
  assert.ok(
    linked.traces.every((t) => !/zadoks|stage|ribbon/i.test(t.name || "")),
    "no stage inference trace or ribbon"
  );
  const ndviTrace = linked.traces.find((tr) => /^Paddock NDVI/.test(tr.name || ""));
  const bandTrace = linked.traces.find((tr) => /10th–90th percentile band/.test(tr.name || ""));
  const rainTrace = linked.traces.find((tr) => /^Daily rainfall/.test(tr.name || ""));
  const cumulativeRainTrace = linked.traces.find((tr) => /^Cumulative rainfall/.test(tr.name || ""));
  const tempMeanTrace = linked.traces.find((tr) => /^Daily mean temperature/.test(tr.name || ""));
  const tempRangeTrace = linked.traces.find((tr) => /^Daily temperature range/.test(tr.name || ""));
  const heatTrace = linked.traces.find((tr) => /^Cumulative heat from recorded sowing/.test(tr.name || ""));
  assert.ok(
    ndviTrace && bandTrace && rainTrace && cumulativeRainTrace &&
    tempMeanTrace && tempRangeTrace && heatTrace,
    "NDVI band, rain, cumulative rain, temperature and heat traces present"
  );
  assert.equal(bandTrace.fill, "tonexty");
  assert.equal(tempRangeTrace.fill, "tonexty");
  assert.equal(heatTrace.fill, "tozeroy");
  assert.equal(ndviTrace.xaxis, "x");
  assert.equal(ndviTrace.yaxis, "y");
  assert.equal(rainTrace.xaxis, "x2");
  assert.equal(rainTrace.yaxis, "y2");
  assert.equal(cumulativeRainTrace.xaxis, "x2");
  assert.equal(cumulativeRainTrace.yaxis, "y5");
  assert.equal(linked.layout.yaxis5.overlaying, "y2", "cumulative rain overlays the daily rain axis");
  assert.equal(tempMeanTrace.xaxis, "x3");
  assert.equal(tempMeanTrace.yaxis, "y3");
  assert.equal(heatTrace.xaxis, "x4");
  assert.equal(heatTrace.yaxis, "y4");
  assert.equal(linked.layout.xaxis.matches, "x4");
  assert.equal(linked.layout.xaxis2.matches, "x4");
  assert.equal(linked.layout.xaxis3.matches, "x4");
  assert.equal(linked.layout.xaxis4.type, "date");
  assert.equal(linked.layout.yaxis.title.text, "Paddock NDVI");
  assert.equal(linked.layout.yaxis2.title.text, "Daily rainfall (mm)");
  assert.equal(linked.layout.yaxis5.title.text, "Cumulative rain (mm)");
  assert.equal(linked.layout.yaxis3.title.text, "Temperature (°C)");
  assert.equal(linked.layout.yaxis4.title.text, "Cumulative heat (°C·d)");
  assert.equal(linked.layout.xaxis4.range[0], "2026-04-01");
  assert.equal(linked.layout.xaxis4.range[1], "2026-11-30");
  assert.ok(ndviTrace.connectgaps === false, "NDVI gaps are not bridged");
  assert.ok(ndviTrace.x.includes(null) && ndviTrace.y.includes(null), "explicit NDVI break at >30-day gap");
  assert.ok(
    ndviTrace.x.filter((v) => v !== null).every((v) => /^2026-/.test(String(v))),
    "NDVI observations stay in the selected year"
  );
  assert.ok(
    rainTrace.x.every((v) => /^2026-/.test(String(v))),
    "daily rainfall stays in the selected year"
  );
  assert.equal(rainTrace.x[0], "2026-04-01");
  assert.equal(rainTrace.x[rainTrace.x.length - 1], "2026-11-30");

  // Event reference lines are shapes (not text annotations).
  const refLines = linked.layout.shapes.filter((s) => s.type === "line");
  assert.deepEqual(
    refLines.map((s) => s.y0).sort((a, b) => a - b),
    [0, 30],
    "30 °C and 0 °C reference lines"
  );
  assert.ok(refLines.every((s) => s.yref === "y3"));

  // Event callouts: max six, one per family, labelled with event metadata only.
  const heroMeta = linked.layout.meta && linked.layout.meta.field_season;
  assert.ok(heroMeta, "hero exposes field-season layout metadata");
  assert.equal(heroMeta.farm, "brentwood");
  assert.equal(heroMeta.season, 2026);
  assert.equal(heroMeta.paddock, "Brentwood North");
  assert.equal(heroMeta.crop, "Canola");
  assert.equal(heroMeta.period, "growing_season_apr_nov");
  assert.equal(heroMeta.farm_label, "Brentwood");
  assert.equal(heroMeta.sowing_date, "2026-04-22");
  assert.equal(heroMeta.days_after_sowing_end, 222);
  assert.equal(heroMeta.days_after_sowing_end_date, "2026-11-30");
  assert.ok(heroMeta.accumulated_heat_end > 3000);
  assert.equal(heroMeta.no_stage_inference, true);
  assert.equal(heroMeta.no_causal_claims, true);
  assert.deepEqual(heroMeta.reference_lines_c, [30, 0]);
  assert.equal(heroMeta.max_gap_days, 30);
  assert.ok(
    heroMeta.ndvi_breaks.some(
      (b) => b.reason === "gap_over_max_days" && b.gap_days === 45 && b.from === "2026-05-11" && b.to === "2026-06-25"
    ),
    "45-day gap recorded as a break"
  );
  assert.ok(linked.layout.annotations.length >= 1 && linked.layout.annotations.length <= 6);
  assert.equal(heroMeta.annotation_count, linked.layout.annotations.length);
  assert.equal(heroMeta.selected_events.length, linked.layout.annotations.length);
  const seenFamilies = new Set();
  for (const ann of linked.layout.annotations) {
    assert.match(ann.name || "", /^event:/);
    assert.ok(ann.meta && ann.meta.event_kind, "annotation carries event metadata");
    assert.equal(ann.name, "event:" + ann.meta.event_kind);
    assert.equal(ann.meta.family, ann.meta.event_kind);
    assert.ok(ann.meta.panel >= 1 && ann.meta.panel <= 3);
    assert.ok(ann.meta.event_date >= "2026-04-01" && ann.meta.event_date <= "2026-11-30");
    assert.ok(!seenFamilies.has(ann.meta.family), `one annotation per family: ${ann.meta.family}`);
    seenFamilies.add(ann.meta.family);
    const summary = heroMeta.selected_events.find((e) => e.family === ann.meta.family);
    assert.ok(summary, `summary present for ${ann.meta.family}`);
    assert.equal(ann.text, summary.text);
    assert.ok(!/\bDAS\b|zadoks|stage/i.test(ann.text), "event callout has no stage/DAS wording");
  }

  const linkedCaption = compact(d.getById("climate-linked-caption"));
  assert.match(linkedCaption, /Brentwood · 2026/);
  assert.match(linkedCaption, /Brentwood North · Canola/);
  assert.match(linkedCaption, /Growing season \(Apr–Nov\)/);
  const linkedNote = compact(d.getById("chart-climate-ndvi-rain").parentNode.querySelector(".chart-note"));
  assert.match(linkedNote, /same farm and season/i);
  assert.match(linkedNote, /do not imply that rainfall caused/i);
  const dynamicNote = compact(d.getById("climate-field-season-note"));
  assert.match(dynamicNote, /Daily weather for Brentwood covers the selected period\./);
  assert.match(dynamicNote, /Recorded sowing was 22 Apr 2026; by 30 Nov 2026 this is 222 days after sowing/);
  assert.match(dynamicNote, /Reference lines mark 30 °C and 0 °C\./);
  assert.ok(!/\bDAS\b/.test(dynamicNote), "days after sowing is never abbreviated to DAS");

  // Calendar option exposes partial December 2026 label/note and partial
  // daily-weather cutoff, still using recorded sowing days after sowing.
  d.setSelect("climate-period", "calendar_year");
  assert.equal(compact(d.getById("climate-rain-title")), "Calendar-year rainfall by year");
  assert.match(compact(d.getById("climate-monthly-note")), /December 2026 is partial to 20 December/);
  assert.match(renderedText(d.getById("climate-summary")), /Calendar year \(Jan–Dec\)/);
  const calNote = compact(d.getById("climate-field-season-note"));
  assert.match(calNote, /Daily weather for Brentwood is shown to 20 Dec 2026 within the selected period\./);
  assert.match(calNote, /by 20 Dec 2026 this is 242 days after sowing/);
  const calLinked = d.lastPlotlyCall("chart-climate-ndvi-rain");
  assert.equal(calLinked.layout.meta.field_season.period, "calendar_year");
  assert.equal(calLinked.layout.meta.field_season.weather_date_end, "2026-12-20");

  // Excluded NDVI observations break the line even when the date gap is <=30 days.
  d.setSelect("climate-period", "growing_season_apr_nov");
  d.setSelect("climate-farm", "caroleese");
  d.setSelect("climate-season", "2023");
  const c2Option = d.getById("climate-ndvi-field").options.find((o) => /^C2 /.test(o.textContent));
  assert.ok(c2Option, "C2 paddock option available");
  d.setSelect("climate-ndvi-field", c2Option.value);
  const c2Meta = d.lastPlotlyCall("chart-climate-ndvi-rain").layout.meta.field_season;
  assert.ok(
    c2Meta.ndvi_breaks.some(
      (b) => b.reason === "excluded_observation" && b.from === "2023-10-19" && b.to === "2023-11-08" && b.gap_days === 20
    ),
    "excluded observation creates an explicit break"
  );

  // Farm with no sown-crop NDVI in the selected season shows the empty state,
  // not a substituted or zero-valued chart.
  d.setSelect("climate-farm", "rio");
  d.setSelect("climate-season", "2026");
  const rioLinked = d.lastPlotlyCall("chart-climate-ndvi-rain");
  assert.equal(rioLinked.traces.length, 0);
  assert.equal(d.getById("climate-linked-note").hidden, false);
  assert.match(
    compact(d.getById("climate-linked-note")),
    /No paddock NDVI observations are available for the selected farm and season\./
  );
  assert.equal(compact(d.getById("climate-field-season-note")), "");
  assert.match(rioLinked.layout.annotations[0].text, /No NDVI observations are available for this farm and season\./);

  // No raw monthly climate tables remain.
  assert.equal(d.queryAll("#section-climate table").length, 0, "no raw climate/soil tables");

  // Soil: property-specific title/units, farm unweighted average note, paddock side-by-side.
  assert.equal(compact(d.getById("soil-farm-title")), "Farm summary — average of paddock estimates, not area-weighted");
  // Depth summary bars use farm identity colours (not the earth-tone magnitude ramp).
  d.setSelect("soil-depth-farm", "all");
  d.setSelect("soil-property-select", "CLAY");
  assert.match(compact(d.getById("soil-map-title")), /clay/i);
  assert.match(compact(d.getById("soil-map-caption")), /Clay \(%\)/);
  assert.match(compact(d.getById("soil-map-caption")), /earth-tone shading/i);
  const farmDepth = d.lastPlotlyCall("chart-soil-depth-farm");
  assert.ok(farmDepth);
  assert.ok(farmDepth.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));
  assert.ok(farmDepth.traces.every((tr) => tr.marker.color === FARM_IDENTITY_COLOURS[tr.name]), "depth bars use farm identity colours");
  const padDepth = d.lastPlotlyCall("chart-soil-depth-paddock");
  assert.ok(padDepth && padDepth.traces.every((tr) => tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined));

  // Soil map: one panel per farm with a shared earth-tone magnitude scale.
  const soilWrapper = d.getById("chart-soil-map");
  const soilPanels = soilWrapper.querySelectorAll(".farm-map-panel .farm-map-plot");
  assert.equal(soilPanels.length, 6);
  assert.ok(soilPanels.every((p) => /^soil-map-\d+$/.test(p.id)));
  const soilLegend = d.getById("soil-map-legend");
  const soilLegendText = compact(soilLegend);
  assert.match(soilLegendText, /Clay \(0–30 cm\) · % · shared scale/);
  for (const hex of ["#EEE0CB", "#DCC3A5", "#C4A17D", "#A6805F", "#8D6346"]) {
    assert.ok(soilLegend.innerHTML.includes(hex), `soil legend includes ramp stop ${hex}`);
  }
  assert.match(soilLegendText, /\d/);
  assert.match(compact(d.getById("soil-map-compatibility")), /All 33 mapped paddocks match current audited field boundaries \(2025–2026\)\./);
  const soilMapCalls = d.recorded.plotlyCalls.filter((c) => /^soil-map-\d+$/.test(c.id));
  assert.ok(soilMapCalls.length >= 6);
  const clayRows = d.payload.environment.soil_field_context.filter((r) => r.clay_pct_0_30 !== null && r.clay_pct_0_30 !== undefined);
  const clayByPaddock = new Map(clayRows.map((r) => [r.paddock_name, r]));
  const fillColours = new Set();
  for (const call of soilMapCalls) {
    assert.ok(call.traces.length > 0);
    for (const tr of call.traces) {
      assert.ok(tr.name && tr.hovertemplate && tr.text === undefined && tr.hoverinfo === undefined);
      assert.match(tr.fillcolor, /^rgb\(/);
      if (!/rgb\(227, 233, 240\)/.test(tr.fillcolor)) fillColours.add(tr.fillcolor);
      const paddock = tr.customdata.find((d) => d && d[0])[0];
      const row = clayByPaddock.get(paddock);
      assert.ok(row, `mapped paddock ${paddock} exists`);
      assert.equal(row.current_geometry_compatible, true);
      const feature = d.payload.geometry.features[row.current_geometry_key];
      assert.ok(feature && feature.boundary_source === "runtime_boundary", `exact current boundary for ${paddock}`);
    }
  }
  assert.ok(fillColours.size > 1, "shared soil magnitude scale uses more than one earth tone");
  // All soil rows are explicitly compatible with exact current geometry keys.
  assert.equal(clayRows.length, 33);
  for (const row of clayRows) {
    assert.equal(row.current_geometry_compatible, true);
    const feature = d.payload.geometry.features[row.current_geometry_key];
    assert.ok(feature && feature.boundary_source === "runtime_boundary");
    assert.equal(feature.farm_slug, row.farm_slug);
    assert.equal(Number(feature.year), Number(row.current_geometry_year));
  }
});

test("Farm Insights: evidence-led feature/cards, farm specificity, links and no dev content", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "insights");

  const feature = d.getById("insight-feature");
  assert.ok(feature, "feature card rendered");
  const featureText = compact(feature);
  assert.match(featureText, /Canola accounted for more than half of cropped area in 2026\./);
  assert.match(featureText, /55\.1%/);
  assert.match(featureText, /1,132\.9 ha of 2,056\.4 ha cropped area/);
  assert.match(featureText, /Farm inclusion changes across years/i);

  const cards = d.queryAll(".insight-card");
  assert.ok(cards.length >= 1 && cards.length <= 4);
  const cardText = cards.map(compact).join(" | ");
  assert.match(cardText, /changed crop between 2025 and 2026/);
  assert.match(cardText, /median HVVI of 13\.8%/);
  assert.match(cardText, /rainfall/i);
  assert.match(cardText, /soil|mapped/i);
  for (const card of cards) {
    const text = compact(card);
    assert.match(text, /\./);
    assert.ok(text.length > 40);
  }
  const links = d.queryAll("#insights-wrap button");
  assert.ok(links.length >= 2);
  assert.ok(links.some((b) => /Crop history/i.test(b.textContent)));
  // Buttons navigate to the corresponding section.
  const historyLink = links.find((b) => /Crop history/i.test(b.textContent));
  historyLink.click();
  assert.equal(d.getById("section-history").classList.contains("active"), true);
  // No old build-time/technical dumps.
  const sectionText = renderedText(d.getById("section-intelligence"));
  for (const bad of [/library/i, /template/i, /safeguard/i, /cohort/i, /query/i, /deterministic/i, /payload/i]) {
    assert.ok(!bad.test(sectionText), `insights text clean: ${bad}`);
  }

  // Farm-specific views stay farm-scoped; no unrelated all-farm substitution.
  const brentwood = loadView("brentwood");
  assertClean(brentwood, "brentwood insights");
  const btFeature = compact(brentwood.getById("insight-feature"));
  assert.match(btFeature, /Brentwood/);
  assert.match(btFeature, /Canola accounted for all cropped area in 2026/);
  assert.match(btFeature, /100\.0%/);
  const btText = bsText(brentwood);
  assert.match(btText, /337 mm in 2026, up from 227 mm in 2025/);
  assert.ok(!/All farms/i.test(btText), "farm view does not substitute all-farm figures");

  const rio = loadView("rio");
  assertClean(rio, "rio insights");
  const rioFeature = compact(rio.getById("insight-feature"));
  assert.match(rioFeature, /No cropping records are available for Rio in 2026/);
  assert.ok(!/Canola accounted for more than half/i.test(rioFeature));
  assert.match(bsText(rio), /Rio growing-season rainfall was 341 mm in 2026, up from 238 mm in 2025/);
});

function bsText(d) {
  return compact(d.getById("insights-wrap"));
}

test("Global farm and season selectors update every section and clear stale content", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "propagation");

  d.setSelect("farm-select", "brentwood");
  d.setSelect("season-select", "2026");
  const kpis = d.queryAll(".metric-card").map(compact);
  assert.match(kpis[0], /Managed area\s*649 ha\s*Brentwood · 2026/);
  assert.match(kpis[1], /Active farms\s*1/);
  assert.equal(d.getById("history-farm").value, "brentwood");
  assert.equal(d.getById("ndvi-farm").value, "brentwood");
  assert.equal(d.getById("hvvi-farm").value, "brentwood");
  assert.equal(d.getById("climate-farm").value, "brentwood");
  assert.equal(d.getById("soil-depth-farm").value, "brentwood");
  assert.match(compact(d.getById("climate-linked-caption")), /Brentwood · 2026/);
  assert.match(compact(d.getById("insight-feature")), /Brentwood · 2026/);

  // Changing season updates overview, history, development, climate and insights
  // with no stale 2026 content in the main KPI/feature blocks.
  d.setSelect("season-select", "2025");
  assert.match(compact(d.getById("overview-kpis")), /2025/);
  assert.ok(!/2026/.test(compact(d.getById("overview-kpis"))));
  assert.equal(d.getById("history-year-to").value, "2025");
  assert.equal(d.getById("ndvi-season").value, "2025");
  assert.equal(d.getById("hvvi-season").value, "2025");
  assert.equal(d.getById("climate-season").value, "2025");
  assert.match(compact(d.getById("climate-linked-caption")), /Brentwood · 2025/);
  assert.match(compact(d.getById("insight-feature")), /Brentwood · 2025/);
  assertClean(d, "propagation after change");
});

test("Overview year bar updates the global season while preserving explicit history choices", (t) => {
  if (!viewAvailable("all")) return t.skip("dashboard runtime outputs not built");
  const d = loadView("all");
  assertClean(d, "global season click");

  // Explicit local history range and controls.
  d.setSelect("history-year-from", "2023");
  d.setSelect("history-year-to", "2025");
  d.setSelect("history-area-mode", "pct");
  const wheatButton = d.queryAll("#rotation-timeline-legend .crop-legend-item")
    .find((b) => b.textContent.trim() === "Wheat");
  assert.ok(wheatButton);
  wheatButton.click();
  assert.ok(d.queryAll("#rotation-timeline-wrap .timeline-chip.crop-hidden").length > 0);
  d.setSelect("sowing-mode", "variety");
  const search = d.getById("history-search");
  search.value = "Kanoona";
  search.dispatchEvent({ type: "input", target: search });
  d.setSelect("history-crop-filter", "Canola");

  d.emitPlotClick("chart-crop-area-year", { x: "2024" });

  assert.equal(d.getById("season-select").value, "2024");
  assert.match(compact(d.getById("overview-kpis")), /2024/);
  assert.equal(d.getById("ndvi-season").value, "2024");
  assert.equal(d.getById("hvvi-season").value, "2024");
  assert.equal(d.getById("climate-season").value, "2024");
  assert.match(compact(d.getById("insight-feature")), /2024/);

  // Explicit history selections are preserved.
  assert.equal(d.getById("history-year-from").value, "2023");
  assert.equal(d.getById("history-year-to").value, "2025");
  assert.equal(d.getById("history-area-mode").value, "pct");
  assert.equal(d.getById("sowing-mode").value, "variety");
  assert.equal(d.getById("history-search").value, "Kanoona");
  assert.equal(d.getById("history-crop-filter").value, "Canola");
  assert.equal(d.lastPlotlyCall("chart-history-area").layout.yaxis.title.text, "Share of managed area (%)");
  assert.deepEqual(d.lastPlotlyCall("chart-history-area").traces[0].x, ["2023", "2024", "2025"]);
  assert.ok(d.queryAll("#rotation-timeline-wrap .timeline-chip.crop-hidden").length > 0);
  assertClean(d, "after overview bar click with explicit history choices");
});
