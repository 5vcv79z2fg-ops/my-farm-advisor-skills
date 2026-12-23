#!/usr/bin/env node
"use strict";

/*
 * Real-browser dashboard regression (Stage 4A/4B).
 *
 * Requires externally installed Playwright/Chromium (not a repo dependency):
 *   NODE_PATH=<external node_modules> node tests/browser/rescue_smoke.js
 *
 * Reads the seven rebuilt runtime HTML views via file:// in an offline
 * context, checks every view across all five sections on desktop and mobile,
 * verifies deferred chart rendering, resize handling, hover contracts,
 * per-farm map panels, legends, soil compatibility, Overview bar clicks and
 * banned wording, and captures review screenshots under the runtime
 * stage3d directory.
 */

const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");

let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (err) {
  console.error("Playwright not resolvable; set NODE_PATH to external node_modules.");
  process.exit(2);
}

const RUNTIME_ROOT = path.join(
  process.env.DATA_PIPELINE_DATA_ROOT || path.join(process.env.HOME, "my-farm-advisor-runtime"),
  "row-crop-intelligence-dashboard"
);
const DASHBOARD_DIR = path.join(RUNTIME_ROOT, "dashboard");
const OUT_DIR = path.join(
  RUNTIME_ROOT,
  "stage3d",
  process.env.STAGE4_OUT_SUBDIR || "stage4b_browser_20261222"
);
const SHOT_DIR = path.join(OUT_DIR, "screenshots");

const SCOPES = ["all", "brentwood", "caroleese", "kanoona", "rio", "tullokan", "woodlands"];
const SECTIONS = [
  { id: "section-overview", target: "section-overview", title: "Your farm at a glance" },
  { id: "section-history", target: "section-history", title: "Crop history" },
  { id: "section-vegetation", target: "section-vegetation", title: "Crop development" },
  { id: "section-climate", target: "section-climate", title: "Climate & landscape" },
  { id: "section-intelligence", target: "section-intelligence", title: "Farm insights" },
];

const EXPECTED_HEADINGS = [
  "Your farm at a glance",
  "Crop history",
  "Crop development",
  "Climate & landscape",
  "Farm insights",
];

const BANNED = [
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
  /\bprovenance\b/i,
  /\bruntime_field_id\b/i,
  /\bvalid_base\b/i,
  /\.csv\b/i,
  /\bunit_key\b/i,
  /\bfarm_slug\b/i,
  /\bcrop_history\b/i,
  /\barea_ha\b/i,
  /\bdecision_grade\b/i,
  /\bgeometry reconciliation\b/i,
  /\bstructured query\b/i,
  /explore your data/i,
];

const FARM_IDENTITY_COLOURS = {
  Brentwood: "#315A96",
  Caroleese: "#168A83",
  Kanoona: "#D47732",
  Rio: "#8664A8",
  "Tullokan / Dalkeith": "#B74F75",
  Woodlands: "#657F39",
};

function htmlPath(scope) {
  return path.join(DASHBOARD_DIR, `row_crop_intelligence_dashboard_${scope}.html`);
}

function screenshotName(scope, sectionId, mode) {
  return `${scope}_${sectionId.replace(/^section-/, "")}_${mode}.png`;
}

async function waitPlotsInSection(page, sectionId) {
  await page.waitForFunction(
    (selector) => {
      const sec = document.querySelector(selector);
      if (!sec || sec.hidden) return false;
      const hosts = [...sec.querySelectorAll(".plot-container, .overview-map-plot, .farm-map-plot")];
      if (!hosts.length) return false;
      return hosts.every((el) => Boolean(el.querySelector(".main-svg")));
    },
    sectionId,
    { timeout: 20000 }
  );
  await page.waitForTimeout(200);
}

async function auditSection(page, sectionId, context) {
  const audit = await page.evaluate((selector) => {
    const sec = document.querySelector(selector);
    const hosts = [...sec.querySelectorAll(".plot-container, .overview-map-plot, .farm-map-plot")];
    const plots = hosts.map((el) => {
      const rect = el.getBoundingClientRect();
      const svg = el.querySelector(".main-svg");
      const svgRect = svg ? svg.getBoundingClientRect() : null;
      const data = Array.isArray(el.data) ? el.data : [];
      const contractIssues = [];
      data.forEach((tr, idx) => {
        if (!tr || typeof tr !== "object") return;
        const name = tr.name;
        if (!name || /^trace\s*\d+$/i.test(String(name))) contractIssues.push(`trace ${idx}: missing descriptive name (${name})`);
        if (typeof tr.hovertemplate !== "string" || !tr.hovertemplate.includes("<extra></extra>")) {
          contractIssues.push(`trace ${idx}: missing static hovertemplate with <extra></extra>`);
        }
        if (tr.hoverinfo === "text") contractIssues.push(`trace ${idx}: hoverinfo text`);
        if (tr.text !== undefined) contractIssues.push(`trace ${idx}: text array present`);
        if (!Array.isArray(tr.customdata)) contractIssues.push(`trace ${idx}: customdata missing`);
      });
      return {
        id: el.id || null,
        width: Math.round(rect.width),
        height: Math.round(rect.height),
        left: Math.round(rect.left),
        right: Math.round(rect.right),
        svg: Boolean(svg && svgRect && svgRect.width > 0 && svgRect.height > 0),
        traceCount: data.length,
        textLen: (el.textContent || "").replace(/\s+/g, " ").trim().length,
        contractIssues,
      };
    });
    return {
      sectionVisible: !sec.hidden && sec.offsetWidth > 0,
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
      bartextCount: document.querySelectorAll(".bartext").length,
      plots,
    };
  }, sectionId);

  assert.equal(audit.sectionVisible, true, `${context}: section visible`);
  assert.ok(audit.scrollWidth <= audit.innerWidth + 1, `${context}: no horizontal page overflow (${audit.scrollWidth} > ${audit.innerWidth})`);
  assert.equal(audit.bartextCount, 0, `${context}: no visible bar text`);
  assert.ok(audit.plots.length > 0 || sectionId === "#section-intelligence", `${context}: section has plot hosts`);
  for (const plot of audit.plots) {
    const label = `${context} ${plot.id || "plot"}`;
    assert.ok(plot.width > 40 && plot.height > 40, `${label}: non-zero size (${plot.width}x${plot.height})`);
    assert.equal(plot.svg, true, `${label}: Plotly SVG rendered`);
    assert.ok(plot.left >= -1 && plot.right <= audit.innerWidth + 1, `${label}: fits viewport horizontally (${plot.left}..${plot.right} vs ${audit.innerWidth})`);
    if (plot.traceCount === 0) {
      assert.ok(plot.textLen > 0, `${label}: empty plot shows a message`);
    }
    assert.deepEqual(plot.contractIssues, [], `${label}: hover contract`);
  }
  return audit;
}

async function checkBannedText(page, context) {
  const text = await page.evaluate(() => {
    const parts = [];
    document.querySelectorAll(".dashboard-section, header, nav, footer").forEach((el) => {
      parts.push(el.textContent || "");
    });
    return parts.join("\n").replace(/\s+/g, " ");
  });
  for (const re of BANNED) assert.ok(!re.test(text), `${context}: banned rendered text ${re}`);
}

async function checkOverview(page, scope, context, isAll) {
  const kpis = await page.locator(".metric-card").allInnerTexts();
  assert.equal(kpis.length, 4, `${context}: four KPIs`);
  if (isAll) {
    assert.match(kpis[0], /managed area\s*2,063 ha/i);
    assert.match(kpis[1], /active farms\s*5/i);
    assert.match(kpis[2], /paddocks\s*30/i);
    assert.match(kpis[3], /crop types\s*3/i);
  }
  assert.ok((await page.locator("#chart-crop-mix .plotly .main-svg").count()) >= 1, `${context}: crop mix rendered`);
  assert.ok((await page.locator("#chart-crop-area-year .plotly .main-svg").count()) >= 1, `${context}: annual crop area rendered`);
  const expectedMaps = await page.locator("#overview-map-host .overview-map-plot").count();
  if (isAll) assert.equal(expectedMaps, 5, `${context}: five overview maps`);
  if (!isAll && expectedMaps === 0) {
    const emptyText = await page.locator("#overview-map-host .overview-map-empty").innerText();
    assert.match(emptyText, /No cropping records for .+ in 2026/, `${context}: empty overview map explains no records`);
  } else {
    assert.ok(expectedMaps >= 1, `${context}: at least one overview map`);
    assert.equal(await page.locator("#overview-map-host .overview-map-plot .plotly").count(), expectedMaps, `${context}: overview map panels rendered`);
    const firstMapData = await page.evaluate(() => {
      const el = document.querySelector("#overview-map-host .overview-map-plot");
      return el && el.data ? el.data.map((tr) => ({ name: tr.name, template: tr.hovertemplate, custom: Array.isArray(tr.customdata) ? tr.customdata.length : 0, text: tr.text, hoverinfo: tr.hoverinfo })) : [];
    });
    assert.ok(firstMapData.length > 0, `${context}: overview map has traces`);
    assert.ok(firstMapData.every((tr) => tr.name && tr.template && tr.custom >= 1 && tr.text === undefined && tr.hoverinfo !== "text"), `${context}: overview map hover contract`);
  }
}

async function checkHistory(page, context, isAll) {
  // Area-mode toggle lives in the crop area card, not the top controls panel.
  const placement = await page.evaluate(() => {
    const select = document.getElementById("history-area-mode");
    const controls = document.getElementById("history-controls");
    const chart = document.getElementById("chart-history-area");
    let card = chart ? chart.parentElement : null;
    while (card && !card.classList.contains("chart-card")) card = card.parentElement;
    return {
      inControls: Boolean(controls && controls.contains(select)),
      inAreaCard: Boolean(card && card.contains(select)),
    };
  });
  assert.equal(placement.inControls, false, `${context}: area toggle not in top history controls`);
  assert.equal(placement.inAreaCard, true, `${context}: area toggle in crop area card`);

  await page.selectOption("#history-area-mode", "pct");
  assert.match(await page.locator("#history-area-caption").innerText(), /Share of managed area/);
  await page.selectOption("#history-area-mode", "ha");
  assert.match(await page.locator("#history-area-caption").innerText(), /Managed area|No records/i);
  if (!isAll) return;

  const beforeHidden = await page.locator("#rotation-timeline-wrap .crop-hidden").count();
  await page.locator("#rotation-timeline-legend .crop-legend-item").first().click();
  assert.ok((await page.locator("#rotation-timeline-wrap .crop-hidden").count()) > beforeHidden, `${context}: rotation legend hides crop`);
  await page.click("#rotation-reset");
  assert.equal(await page.locator("#rotation-timeline-wrap .crop-hidden").count(), 0, `${context}: rotation reset restores crops`);
  await page.selectOption("#sowing-mode", "variety");
  assert.ok((await page.locator("#chart-history-sowing .plotly .main-svg").count()) >= 1, `${context}: sowing chart rendered`);
  if (!(await page.locator("#history-records-disclosure").getAttribute("open"))) {
    await page.locator("#history-records-disclosure summary").click();
  }
  await page.fill("#history-search", "Kanoona");
  const count = await page.locator("#history-records-count").innerText();
  assert.match(count, /records/, `${context}: record count shown`);
  assert.ok((await page.locator("#history-table-wrap tbody tr").count()) > 0, `${context}: search returns rows`);
  await page.fill("#history-search", "");
}

async function checkDevelopment(page, context, isAll) {
  const sectionText = await page.locator("#section-vegetation").innerText();
  assert.ok(!/pasture/i.test(sectionText), `${context}: no pasture UI in crop development`);
  const cardOrder = await page.locator("#section-vegetation .chart-card h3").allInnerTexts();
  assert.match(cardOrder[0], /Vegetation development \(NDVI\)/, `${context}: NDVI is first card`);
  assert.ok(cardOrder.some((x) => /Within-paddock variability \(HVVI\)/.test(x)), `${context}: HVVI card present`);
  assert.ok((await page.locator("#chart-ndvi-series .plotly .main-svg").count()) >= 1, `${context}: NDVI chart rendered`);
  const hvviPanels = await page.locator("#chart-paddock-map .farm-map-panel .farm-map-plot").count();
  assert.ok(hvviPanels >= 1, `${context}: HVVI panels rendered`);
  assert.equal(await page.locator("#chart-paddock-map .farm-map-panel .farm-map-plot .plotly").count(), hvviPanels, `${context}: each HVVI panel has Plotly`);
  assert.ok((await page.locator("#chart-paddock-dot .plotly .main-svg").count()) >= 1, `${context}: HVVI dot plot rendered`);
  const legendText = await page.locator("#hvvi-map-legend").innerText();
  assert.match(legendText, /HVVI — within-paddock spatial CV \(%\) · shared scale/, `${context}: HVVI legend title`);
  assert.match(legendText, /Not available/, `${context}: HVVI legend missing key`);
  if (isAll) {
    const opts = await page.locator("#ndvi-paddock-2 option").evaluateAll((els) => els.map((e) => e.value).filter(Boolean));
    const p1 = await page.locator("#ndvi-paddock").inputValue();
    await page.selectOption("#ndvi-paddock-2", opts.find((v) => v !== p1));
    await page.waitForTimeout(300);
    assert.ok((await page.locator("#chart-ndvi-series .scatterlayer .trace").count()) >= 2, `${context}: compare paddock adds trace`);
    const fills = await page.evaluate(() => {
      const plots = [...document.querySelectorAll("#chart-paddock-map .farm-map-plot")];
      const out = [];
      plots.forEach((el) => (el.data || []).forEach((tr) => { if (tr.fillcolor) out.push(tr.fillcolor); }));
      return out;
    });
    assert.ok(fills.length > 0, `${context}: HVVI map fills present`);
    assert.ok(fills.some((c) => /^rgb\(/.test(c)), `${context}: HVVI map uses blue ramp fills`);
    assert.match(await page.locator("#hvvi-interpretation").innerText(), /HVVI measures variation in vegetation greenness within a paddock\. Greater variability does not necessarily mean poorer crop health\./);
  }
}

async function checkClimate(page, context, isAll) {
  assert.ok((await page.locator("#chart-climate-rain .plotly .main-svg").count()) >= 1, `${context}: seasonal rainfall rendered`);
  assert.ok((await page.locator("#chart-climate-monthly-rain .plotly .main-svg").count()) >= 1, `${context}: monthly rainfall rendered`);
  assert.ok((await page.locator("#chart-climate-monthly-temp .plotly .main-svg").count()) >= 1, `${context}: monthly temperature rendered`);
  assert.ok((await page.locator("#chart-climate-ndvi-rain .plotly .main-svg").count()) >= 1, `${context}: linked weather/vegetation chart rendered`);

  if (isAll) {
    const multiColours = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-rain");
      return (el && el.data ? el.data : []).map((tr) => ({ name: tr.name, colour: tr.marker && tr.marker.color }));
    });
    assert.ok(multiColours.length >= 6, `${context}: multi-farm rainfall traces`);
    multiColours.forEach((tr) => {
      assert.equal(tr.colour, FARM_IDENTITY_COLOURS[tr.name], `${context}: ${tr.name} farm identity colour`);
    });
    const tempTraits = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-monthly-temp");
      return (el && el.data ? el.data : []).map((tr) => ({ colour: tr.line && tr.line.color, symbol: tr.marker && tr.marker.symbol }));
    });
    assert.ok(tempTraits.length >= 2, `${context}: multi-farm temperature traces`);
    assert.ok(new Set(tempTraits.map((t) => t.colour)).size > 1, `${context}: multi-farm temperature colours`);
    assert.ok(new Set(tempTraits.map((t) => t.symbol)).size > 1, `${context}: multi-farm temperature marker symbols`);
  }

  if (isAll) await page.selectOption("#climate-farm", "brentwood");
  await page.selectOption("#climate-season", "2026");
  await page.waitForTimeout(300);
  if (isAll) assert.match(await page.locator("#climate-linked-caption").innerText(), /Brentwood · 2026/, `${context}: linked caption`);
  else assert.match(await page.locator("#climate-linked-caption").innerText(), /· 2026/, `${context}: linked caption`);
  const singleColours = await page.evaluate(() => {
    const rain = [...(document.getElementById("chart-climate-rain").data || [])].map((t) => t.marker && t.marker.color);
    const temp = [...(document.getElementById("chart-climate-monthly-temp").data || [])].map((t) => ({ c: t.line && t.line.color, s: t.marker && t.marker.symbol }));
    return { rain, temp };
  });
  assert.ok(singleColours.rain.every((c) => c === "#5794D0"), `${context}: single-farm rainfall dedicated colour`);
  assert.ok(singleColours.temp.every((t) => t.c === "#EF8275" && t.s === "circle"), `${context}: single-farm temperature dedicated colour`);
  // Field-season hero: four stacked panels on one shared calendar axis.
  const hero = await page.evaluate(() => {
    const el = document.getElementById("chart-climate-ndvi-rain");
    const layout = (el && el.layout) || {};
    const meta = layout.meta && layout.meta.field_season;
    return {
      traces: (el && el.data ? el.data : []).map((tr) => ({
        name: tr.name,
        type: tr.type,
        xaxis: tr.xaxis,
        yaxis: tr.yaxis,
        x: Array.isArray(tr.x) ? tr.x : [],
        y: Array.isArray(tr.y) ? tr.y : [],
        fill: tr.fill,
        connectgaps: tr.connectgaps,
        customdata: tr.customdata,
        template: tr.hovertemplate,
        text: tr.text,
        hoverinfo: tr.hoverinfo,
      })),
      annotations: (layout.annotations || []).map((a) => ({
        name: a.name, meta: a.meta, text: a.text, x: a.x, y: a.y, xref: a.xref, yref: a.yref,
      })),
      shapes: (layout.shapes || []).map((s) => ({ type: s.type, yref: s.yref, y0: s.y0, y1: s.y1, text: s.text })),
      meta: meta || null,
      axes: {
        x: layout.xaxis, x2: layout.xaxis2, x3: layout.xaxis3, x4: layout.xaxis4,
        y: layout.yaxis, y2: layout.yaxis2, y3: layout.yaxis3, y4: layout.yaxis4, y5: layout.yaxis5,
      },
      svgAnnotationCount: el ? el.querySelectorAll("g.annotation").length : 0,
    };
  });
  if (hero.traces.length === 0) {
    const linkedNote = await page.locator("#climate-linked-note").innerText();
    assert.match(linkedNote, /No (paddock )?NDVI observations are available/, `${context}: empty hero explains no observations`);
    assert.equal(await page.locator("#climate-linked-note").isVisible(), true, `${context}: empty hero note visible`);
    assert.match(
      (hero.annotations[0] && hero.annotations[0].text) || "",
      /No NDVI observations are available for this farm and season\./,
      `${context}: empty hero chart message`
    );
    assert.equal((await page.locator("#climate-field-season-note").innerText()).trim(), "", `${context}: no dynamic note when empty`);
  } else {
    const byName = (re) => hero.traces.find((tr) => re.test(tr.name || ""));
    const ndvi = byName(/^Paddock NDVI/);
    const band = byName(/10th–90th percentile band/);
    const rain = byName(/^Daily rainfall/);
    const cumulativeRain = byName(/^Cumulative rainfall/);
    const tempRange = byName(/^Daily temperature range/);
    const tempMean = byName(/^Daily mean temperature/);
    const heat = byName(/^Cumulative heat from recorded sowing/);
    assert.ok(hero.traces.length >= 8, `${context}: four-panel hero traces (${hero.traces.length})`);
    assert.ok(ndvi && band && rain && cumulativeRain && tempRange && tempMean, `${context}: hero NDVI, rain and temperature traces`);
    assert.ok(hero.traces.every((tr) => tr.name && Array.isArray(tr.customdata) && typeof tr.template === "string" && tr.template.includes("<extra></extra>") && tr.text === undefined && tr.hoverinfo === undefined), `${context}: hero hover contract`);
    assert.ok(hero.traces.every((tr) => !/zadoks|stage|ribbon/i.test(tr.name || "")), `${context}: no stage/ribbon trace`);
    assert.equal(band.fill, "tonexty", `${context}: NDVI percentile band fill`);
    assert.equal(tempRange.fill, "tonexty", `${context}: temperature range fill`);
    assert.equal(ndvi.xaxis, "x");
    assert.equal(ndvi.yaxis, "y");
    assert.equal(rain.xaxis, "x2");
    assert.equal(rain.yaxis, "y2");
    assert.equal(cumulativeRain.xaxis, "x2");
    assert.equal(cumulativeRain.yaxis, "y5");
    assert.equal(hero.axes.y5 && hero.axes.y5.overlaying, "y2", `${context}: cumulative rain overlays daily rainfall axis`);
    assert.equal(tempMean.xaxis, "x3");
    assert.equal(tempMean.yaxis, "y3");
    assert.equal(ndvi.connectgaps, false, `${context}: NDVI gaps are not bridged`);
    assert.ok(ndvi.x.some((v) => v === null) && ndvi.y.some((v) => v === null), `${context}: explicit NDVI gap break`);
    assert.ok(ndvi.x.filter((v) => v !== null).every((v) => String(v).startsWith("2026-")), `${context}: NDVI x in 2026`);
    assert.equal(rain.x[0], "2026-04-01", `${context}: daily rain starts 1 April`);
    assert.equal(rain.x[rain.x.length - 1], "2026-11-30", `${context}: daily rain ends 30 November`);
    assert.equal(hero.axes.x && hero.axes.x.matches, "x4", `${context}: panel 1 shares x4`);
    assert.equal(hero.axes.x2 && hero.axes.x2.matches, "x4", `${context}: panel 2 shares x4`);
    assert.equal(hero.axes.x3 && hero.axes.x3.matches, "x4", `${context}: panel 3 shares x4`);
    assert.equal(hero.axes.x4 && hero.axes.x4.type, "date", `${context}: panel 4 calendar date axis`);
    assert.equal(hero.axes.y && hero.axes.y.title && hero.axes.y.title.text, "Paddock NDVI", `${context}: panel 1 title`);
    assert.equal(hero.axes.y2 && hero.axes.y2.title && hero.axes.y2.title.text, "Daily rainfall (mm)", `${context}: panel 2 title`);
    assert.equal(hero.axes.y5 && hero.axes.y5.title && hero.axes.y5.title.text, "Cumulative rain (mm)", `${context}: secondary rain title`);
    assert.equal(hero.axes.y3 && hero.axes.y3.title && hero.axes.y3.title.text, "Temperature (°C)", `${context}: panel 3 title`);
    assert.equal(hero.axes.y4 && hero.axes.y4.title && hero.axes.y4.title.text, "Cumulative heat (°C·d)", `${context}: panel 4 title`);
    const refShapes = hero.shapes.filter((s) => s.type === "line");
    assert.deepEqual(refShapes.map((s) => s.y0).sort((a, b) => a - b), [0, 30], `${context}: 30 °C and 0 °C reference shapes`);
    assert.ok(refShapes.every((s) => s.yref === "y3" && s.text === undefined), `${context}: reference lines are shapes, not text`);

    const meta = hero.meta;
    assert.ok(meta, `${context}: field-season layout metadata`);
    assert.equal(meta.season, 2026, `${context}: metadata season`);
    assert.equal(meta.period, "growing_season_apr_nov", `${context}: metadata period`);
    assert.equal(meta.date_start, "2026-04-01", `${context}: metadata start`);
    assert.equal(meta.date_end, "2026-11-30", `${context}: metadata end`);
    assert.equal(meta.no_stage_inference, true, `${context}: no stage inference flag`);
    assert.equal(meta.no_causal_claims, true, `${context}: no causal claims flag`);
    assert.equal(meta.max_gap_days, 30, `${context}: max NDVI gap`);
    assert.ok(Array.isArray(meta.ndvi_breaks), `${context}: NDVI breaks recorded`);
    assert.deepEqual(meta.reference_lines_c, [30, 0], `${context}: reference lines recorded`);
    assert.equal(meta.annotation_count, hero.annotations.length, `${context}: annotation count`);
    assert.ok(hero.annotations.length >= 1 && hero.annotations.length <= 6, `${context}: at most six event annotations`);
    assert.equal(meta.selected_events.length, hero.annotations.length, `${context}: selected events match annotations`);
    if (meta.sowing_date) {
      assert.ok(heat, `${context}: accumulated heat trace from recorded sowing`);
      assert.equal(heat.xaxis, "x4");
      assert.equal(heat.yaxis, "y4");
      assert.equal(heat.fill, "tozeroy");
      assert.ok(heat.y.every((v) => typeof v === "number" && isFinite(v) && v >= 0), `${context}: cumulative heat non-negative`);
      assert.ok(heat.x.every((v) => String(v) >= meta.sowing_date && String(v) <= meta.date_end), `${context}: heat only from recorded sowing`);
      assert.ok(Number.isInteger(meta.days_after_sowing_end) && meta.days_after_sowing_end >= 0, `${context}: days-after-sowing end context`);
      assert.ok(meta.accumulated_heat_end > 0, `${context}: accumulated heat end context`);
    } else {
      assert.equal(heat, undefined, `${context}: no accumulated heat without recorded sowing`);
      assert.equal(meta.days_after_sowing_end, null, `${context}: no days-after-sowing without recorded sowing`);
    }
    const families = new Set();
    for (const ann of hero.annotations) {
      assert.match(ann.name || "", /^event:/, `${context}: annotation name`);
      assert.ok(ann.meta && ann.meta.event_kind, `${context}: annotation meta survives rendering`);
      assert.equal(ann.name, "event:" + ann.meta.event_kind, `${context}: annotation name matches event kind`);
      assert.equal(ann.meta.family, ann.meta.event_kind, `${context}: annotation family`);
      assert.ok(ann.meta.panel >= 1 && ann.meta.panel <= 3, `${context}: annotation panel`);
      assert.ok(ann.meta.event_date >= "2026-04-01" && ann.meta.event_date <= "2026-11-30", `${context}: annotation date in period`);
      assert.ok(!families.has(ann.meta.family), `${context}: one annotation per family ${ann.meta.family}`);
      families.add(ann.meta.family);
      const expectedRefs = ann.meta.panel === 1 ? ["x", "y"] : ann.meta.panel === 2 ? ["x2", "y2"] : ["x3", "y3"];
      assert.deepEqual([ann.xref, ann.yref], expectedRefs, `${context}: annotation panel reference ${ann.name}`);
      const summary = meta.selected_events.find((ev) => ev.family === ann.meta.family);
      assert.ok(summary, `${context}: selected event summary for ${ann.meta.family}`);
      assert.equal(ann.text, summary.text, `${context}: annotation text matches summary`);
      assert.ok(!/\bDAS\b|zadoks|stage/i.test(ann.text || ""), `${context}: annotation has no stage/DAS wording`);
    }
    assert.ok(hero.svgAnnotationCount >= hero.annotations.length, `${context}: event annotations drawn in SVG`);

    const caption = await page.locator("#climate-linked-caption").innerText();
    assert.match(caption, /2026/, `${context}: hero caption year`);
    assert.match(caption, /Growing season \(Apr–Nov\)/, `${context}: hero caption period`);
    assert.match(caption, new RegExp(meta.paddock.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")), `${context}: hero caption paddock`);
    const staticNote = await page.locator("#chart-climate-ndvi-rain + .chart-note").innerText();
    assert.match(staticNote, /same farm and season/i, `${context}: static hero note context`);
    assert.match(staticNote, /do not imply that rainfall caused/i, `${context}: static hero note no causal claim`);
    const dynamicNote = (await page.locator("#climate-field-season-note").innerText()).replace(/\s+/g, " ").trim();
    assert.match(dynamicNote, /Reference lines mark 30 °C and 0 °C\./, `${context}: dynamic note reference lines`);
    assert.ok(!/\bDAS\b/.test(dynamicNote), `${context}: dynamic note never uses DAS acronym`);
    if (meta.sowing_date) {
      assert.match(dynamicNote, /days after sowing/, `${context}: dynamic note days-after-sowing wording`);
    } else {
      assert.match(dynamicNote, /No recorded sowing date is available/, `${context}: dynamic note explains missing recorded sowing`);
    }
  }
  const sectionClimateText = await page.locator("#section-climate").innerText();
  assert.ok(!/zadoks|stage ribbon/i.test(sectionClimateText), `${context}: climate section has no stage/ribbon wording`);

  // Calendar option exposes partial December 2026 labels and partial daily-weather cutoff.
  await page.selectOption("#climate-period", "calendar_year");
  await page.waitForTimeout(350);
  assert.match(await page.locator("#climate-monthly-note").innerText(), /December 2026 is partial to 20 December/, `${context}: partial December note`);
  const calNote = (await page.locator("#climate-field-season-note").innerText()).replace(/\s+/g, " ").trim();
  if (hero.traces.length > 0) {
    assert.match(calNote, /shown to 20 Dec 2026 within the selected period\./, `${context}: partial weather cutoff note`);
    const calMeta = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-ndvi-rain");
      return el && el.layout && el.layout.meta && el.layout.meta.field_season;
    });
    assert.equal(calMeta && calMeta.period, "calendar_year", `${context}: calendar-year metadata`);
    assert.equal(calMeta && calMeta.weather_date_end, "2026-12-20", `${context}: partial calendar-year weather end`);
  }
  await page.selectOption("#climate-period", "growing_season_apr_nov");
  await page.waitForTimeout(350);

  if (isAll) {
    // Excluded NDVI observations break the line even when the date gap is <=30 days.
    await page.selectOption("#climate-farm", "caroleese");
    await page.selectOption("#climate-season", "2023");
    await page.waitForTimeout(300);
    const c2Value = await page.locator("#climate-ndvi-field option", { hasText: /^C2 \(/ }).first().getAttribute("value");
    assert.ok(c2Value, "C2 paddock option available for excluded-observation break check");
    await page.selectOption("#climate-ndvi-field", c2Value);
    await page.waitForTimeout(350);
    const breakMeta = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-ndvi-rain");
      return el && el.layout && el.layout.meta && el.layout.meta.field_season;
    });
    assert.ok(
      breakMeta && (breakMeta.ndvi_breaks || []).some((b) => b.reason === "excluded_observation" && b.from === "2023-10-19" && b.to === "2023-11-08" && b.gap_days === 20),
      `${context}: excluded observation creates an explicit break`
    );
    // Farm with no sown-crop NDVI in 2026 shows the empty state, not a zero chart.
    await page.selectOption("#climate-farm", "rio");
    await page.selectOption("#climate-season", "2026");
    await page.waitForTimeout(350);
    const emptyHero = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-ndvi-rain");
      return {
        traceCount: (el && el.data ? el.data : []).length,
        annotationText: (el && el.layout && el.layout.annotations && el.layout.annotations[0] && el.layout.annotations[0].text) || "",
      };
    });
    assert.equal(emptyHero.traceCount, 0, `${context}: Rio 2026 has no sown-crop NDVI traces`);
    assert.match(await page.locator("#climate-linked-note").innerText(), /No paddock NDVI observations are available for the selected farm and season\./, `${context}: Rio 2026 empty note`);
    assert.match(emptyHero.annotationText, /No NDVI observations are available for this farm and season\./, `${context}: Rio 2026 empty chart message`);
    // Restore the representative Brentwood 2026 hero for the screenshot.
    await page.selectOption("#climate-farm", "brentwood");
    await page.selectOption("#climate-season", "2026");
    await page.waitForTimeout(350);
  }

  await page.selectOption("#soil-property-select", "CLAY");
  if (isAll) await page.selectOption("#soil-depth-farm", "all");
  await page.waitForTimeout(300);
  assert.match(await page.locator("#soil-map-title").innerText(), /clay/i, `${context}: soil map title`);
  const soilPanels = await page.locator("#chart-soil-map .farm-map-panel .farm-map-plot").count();
  assert.ok(soilPanels >= 1, `${context}: soil panels rendered`);
  assert.equal(await page.locator("#chart-soil-map .farm-map-panel .farm-map-plot .plotly").count(), soilPanels, `${context}: each soil panel has Plotly`);
  const soilLegend = await page.locator("#soil-map-legend").innerHTML();
  const soilLegendText = await page.locator("#soil-map-legend").innerText();
  for (const hex of ["#EEE0CB", "#DCC3A5", "#C4A17D", "#A6805F", "#8D6346"]) {
    assert.ok(soilLegend.includes(hex), `${context}: soil legend includes ${hex}`);
  }
  assert.match(soilLegendText, /Clay \(0–30 cm\) · % · shared scale/, `${context}: soil legend text`);
  if (isAll) {
    assert.match(await page.locator("#soil-map-compatibility").innerText(), /All 33 mapped paddocks match current audited field boundaries \(2025–2026\)\./, `${context}: soil compatibility note`);
  } else {
    assert.match(await page.locator("#soil-map-compatibility").innerText(), /match current audited field boundaries/, `${context}: soil compatibility note`);
  }
  const soilFills = await page.evaluate(() => {
    const out = [];
    document.querySelectorAll("#chart-soil-map .farm-map-plot").forEach((el) => {
      (el.data || []).forEach((tr) => { if (tr.fillcolor) out.push(tr.fillcolor); });
    });
    return out;
  });
  assert.ok(soilFills.length > 0, `${context}: soil map fills present`);
  if (isAll) assert.ok(new Set(soilFills).size > 1, `${context}: soil map shared earth-tone scale`);
  assert.ok(soilFills.every((c) => /^rgb\(/.test(c)), `${context}: soil map rgb earth-tone fills`);
  assert.ok(!soilFills.includes("rgb(31, 194, 135)") && !soilFills.includes("rgb(32, 52, 108)"), `${context}: soil map does not use mint/navy`);
  const depthBarColours = await page.evaluate(() => {
    const el = document.getElementById("chart-soil-depth-farm");
    return (el && el.data ? el.data : []).map((tr) => ({ name: tr.name, colour: tr.marker && tr.marker.color }));
  });
  assert.ok(depthBarColours.length >= 1, `${context}: farm depth bars present`);
  if (isAll) assert.ok(depthBarColours.length >= 6, `${context}: farm depth bars present for all farms`);
  depthBarColours.forEach((t) => {
    assert.equal(t.colour, FARM_IDENTITY_COLOURS[t.name], `${context}: depth bar farm identity colour`);
  });
  if (isAll) {
    assert.equal(soilPanels, 6, `${context}: one soil panel per farm`);
    assert.equal(await page.locator("#section-climate table").count(), 0, `${context}: no raw climate/soil tables`);
  }
}

async function checkInsights(page, context, isAll) {
  const feature = await page.locator("#insight-feature").innerText();
  assert.ok(feature.length > 0, `${context}: insight feature present`);
  const cards = await page.locator(".insight-card").count();
  assert.ok(cards <= 4, `${context}: at most four supporting cards`);
  assert.ok((await page.locator("#insights-wrap button").count()) >= 1, `${context}: insight links present`);
  const links = await page.locator("#insights-wrap button").count();
  assert.ok(links >= 2, `${context}: at least two insight links`);
  // Ensure links navigate.
  await page.locator("#insights-wrap button").first().click();
  await page.waitForTimeout(200);
  const active = await page.evaluate(() => document.querySelector(".dashboard-section.active, .dashboard-section:not([hidden])")?.id || null);
  assert.ok(active, `${context}: insight link navigates to a section`);
  await page.click('.nav-button[data-target="section-intelligence"]');
  await page.waitForTimeout(150);
  if (isAll) {
    assert.match(feature, /Canola accounted for more than half of cropped area in 2026\./);
    assert.match(feature, /55\.1%/);
  }
}

async function main() {
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  const results = {
    htmlDir: DASHBOARD_DIR,
    checks: [],
    screenshots: [],
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
    externalRequests: [],
    views: {},
  };
  const browser = await chromium.launch({ headless: true, args: ["--no-sandbox", "--disable-dev-shm-usage"] });
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, offline: true });
  const page = await context.newPage();
  let currentContext = "boot";
  page.on("console", (msg) => {
    if (msg.type() === "error") results.consoleErrors.push(`${currentContext}: ${msg.text()}`);
  });
  page.on("pageerror", (err) => results.pageErrors.push(`${currentContext}: ${String(err)}`));
  page.on("request", (req) => {
    const url = req.url();
    if (!url.startsWith("file:") && !url.startsWith("data:") && !url.startsWith("blob:")) results.externalRequests.push(url);
  });
  page.on("requestfailed", (req) => {
    if (!req.url().startsWith("file:")) results.failedRequests.push(req.url());
  });
  const check = async (name, fn) => {
    await fn();
    results.checks.push({ name, pass: true });
  };

  // ---------------------------------------------------------------
  // All-farm view: detailed Stage 4A interaction and interaction/resize checks
  // ---------------------------------------------------------------
  currentContext = "all";
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("file://" + htmlPath("all"), { waitUntil: "load", timeout: 120000 });
  await page.waitForTimeout(700);

  await check("all view: five headings, default scope and deferred hidden charts", async () => {
    const headings = await page.locator(".dashboard-section h2").allInnerTexts();
    assert.deepEqual(headings, EXPECTED_HEADINGS);
    assert.equal(await page.locator(".nav-button").count(), 5);
    assert.equal(await page.locator("#farm-select").inputValue(), "all");
    assert.equal(await page.locator("#season-select").inputValue(), "2026");
    const deferred = await page.evaluate(() => {
      const ids = ["chart-history-area", "chart-ndvi-series", "chart-climate-rain", "chart-climate-ndvi-rain", "chart-soil-map"];
      return ids.map((id) => {
        const el = document.getElementById(id);
        return { id, hasPlotly: Boolean(el && (el.querySelector(".main-svg") || el.querySelector(".plotly") || el.data)) };
      });
    });
    for (const item of deferred) assert.equal(item.hasPlotly, false, `hidden chart not rendered before section opens: ${item.id}`);
  });

  await check("all view: Overview renders KPIs, crop mix, annual chart and five maps", async () => {
    await checkOverview(page, "all", "all overview", true);
    await page.locator("#section-overview").screenshot({ path: path.join(SHOT_DIR, screenshotName("all", "section-overview", "desktop")) });
    results.screenshots.push(path.join(SHOT_DIR, screenshotName("all", "section-overview", "desktop")));
  });

  await check("all view: Crop history controls, area toggle relocation and sowing calendar", async () => {
    await page.click('.nav-button[data-target="section-history"]');
    await waitPlotsInSection(page, "#section-history");
    await auditSection(page, "#section-history", "all history desktop");
    await checkHistory(page, "all history", true);
    await page.locator("#section-history").screenshot({ path: path.join(SHOT_DIR, screenshotName("all", "section-history", "desktop")) });
    results.screenshots.push(path.join(SHOT_DIR, screenshotName("all", "section-history", "desktop")));
  });

  await check("all view: Crop development NDVI-first, HVVI per-farm panels and legends", async () => {
    await page.click('.nav-button[data-target="section-vegetation"]');
    await waitPlotsInSection(page, "#section-vegetation");
    await auditSection(page, "#section-vegetation", "all development desktop");
    await checkDevelopment(page, "all development", true);
    await page.locator("#section-vegetation").screenshot({ path: path.join(SHOT_DIR, screenshotName("all", "section-vegetation", "desktop")) });
    results.screenshots.push(path.join(SHOT_DIR, screenshotName("all", "section-vegetation", "desktop")));
  });

  await check("all view: Climate weather colours/layout and soil map panels/legends/compatibility", async () => {
    await page.click('.nav-button[data-target="section-climate"]');
    await waitPlotsInSection(page, "#section-climate");
    await auditSection(page, "#section-climate", "all climate desktop");
    await checkClimate(page, "all climate", true);
    await page.locator("#section-climate").screenshot({ path: path.join(SHOT_DIR, screenshotName("all", "section-climate", "desktop")) });
    results.screenshots.push(path.join(SHOT_DIR, screenshotName("all", "section-climate", "desktop")));
  });

  await check("all view: Farm insights feature/cards and link navigation", async () => {
    await page.click('.nav-button[data-target="section-intelligence"]');
    await page.waitForTimeout(250);
    await auditSection(page, "#section-intelligence", "all insights desktop");
    await checkInsights(page, "all insights", true);
    await page.locator("#section-intelligence").screenshot({ path: path.join(SHOT_DIR, screenshotName("all", "section-intelligence", "desktop")) });
    results.screenshots.push(path.join(SHOT_DIR, screenshotName("all", "section-intelligence", "desktop")));
  });

  await check("all view: Overview year bar click updates global season and preserves explicit history choices", async () => {
    await page.click('.nav-button[data-target="section-history"]');
    await waitPlotsInSection(page, "#section-history");
    await page.selectOption("#history-year-from", "2023");
    await page.selectOption("#history-year-to", "2025");
    await page.selectOption("#history-area-mode", "pct");
    const wheat = page.locator("#rotation-timeline-legend .crop-legend-item", { hasText: "Wheat" }).first();
    await wheat.click();
    assert.ok((await page.locator("#rotation-timeline-wrap .crop-hidden").count()) > 0, "crop hidden before click");
    await page.selectOption("#sowing-mode", "variety");
    await page.fill("#history-search", "Kanoona");
    await page.selectOption("#history-crop-filter", "Canola");
    await page.click('.nav-button[data-target="section-overview"]');
    await page.waitForTimeout(350);
    // 2024 is point index 2 within each trace's five-year bar series.
    await page.locator("#chart-crop-area-year .bars .point").nth(2).click({ force: true });
    await page.waitForTimeout(450);
    assert.equal(await page.locator("#season-select").inputValue(), "2024");
    assert.match(await page.locator("#overview-kpis").innerText(), /2024/);
    await page.click('.nav-button[data-target="section-history"]');
    await waitPlotsInSection(page, "#section-history");
    assert.equal(await page.locator("#history-year-from").inputValue(), "2023");
    assert.equal(await page.locator("#history-year-to").inputValue(), "2025");
    assert.equal(await page.locator("#history-area-mode").inputValue(), "pct");
    assert.equal(await page.locator("#sowing-mode").inputValue(), "variety");
    assert.equal(await page.locator("#history-search").inputValue(), "Kanoona");
    assert.equal(await page.locator("#history-crop-filter").inputValue(), "Canola");
    assert.ok((await page.locator("#rotation-timeline-wrap .crop-hidden").count()) > 0, "hidden crop preserved");
    const areaAxis = await page.evaluate(() => {
      const el = document.getElementById("chart-history-area");
      return el && el.layout ? el.layout.yaxis.title.text : null;
    });
    assert.equal(areaAxis, "Share of managed area (%)");
    // Restore a clean state for later checks.
    await page.selectOption("#history-area-mode", "ha");
    await page.click("#rotation-reset");
    await page.selectOption("#sowing-mode", "crop");
    await page.fill("#history-search", "");
    await page.selectOption("#history-crop-filter", "all");
    await page.selectOption("#season-select", "2026");
    await page.waitForTimeout(200);
  });

  await check("all view: window resize triggers Plotly resize and keeps charts non-blank", async () => {
    await page.click('.nav-button[data-target="section-climate"]');
    await waitPlotsInSection(page, "#section-climate");
    await page.evaluate(() => {
      window.__resizeIds = [];
      const orig = window.Plotly.Plots.resize;
      window.Plotly.Plots.resize = function (el) {
        window.__resizeIds.push(el && el.id ? el.id : null);
        return orig.apply(this, arguments);
      };
    });
    await page.setViewportSize({ width: 1120, height: 900 });
    await page.waitForTimeout(500);
    const resized = await page.evaluate(() => window.__resizeIds || []);
    for (const id of ["chart-climate-rain", "chart-climate-monthly-rain", "chart-climate-monthly-temp", "chart-climate-ndvi-rain"]) {
      assert.ok(resized.includes(id), `resize included ${id}: ${JSON.stringify(resized)}`);
    }
    await auditSection(page, "#section-climate", "all climate resized 1120");
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.waitForTimeout(400);
    await auditSection(page, "#section-climate", "all climate resized back 1440");
  });

  await check("all view: banned wording and no console/page/network errors", async () => {
    await checkBannedText(page, "all view");
  });

  // Mobile checks and screenshots for the all-farm view.
  await check("all view: mobile 390px all sections fit, render and show no console errors", async () => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);
    for (const section of SECTIONS) {
      await page.click(`.nav-button[data-target="${section.target}"]`);
      const sel = `#${section.id}`;
      if (section.id !== "section-intelligence") {
        await waitPlotsInSection(page, sel);
      } else {
        await page.waitForTimeout(200);
      }
      await auditSection(page, sel, `all ${section.id} mobile`);
      const file = path.join(SHOT_DIR, screenshotName("all", section.id, "mobile"));
      await page.locator(sel).screenshot({ path: file });
      results.screenshots.push(file);
    }
    await checkBannedText(page, "all view mobile");
  });

  // ---------------------------------------------------------------
  // Remaining six farm-scoped views: desktop + mobile every section
  // ---------------------------------------------------------------
  for (const scope of SCOPES.filter((s) => s !== "all")) {
    currentContext = scope;
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.goto("file://" + htmlPath(scope), { waitUntil: "load", timeout: 120000 });
    await page.waitForTimeout(600);
    await check(`${scope}: desktop boot, headings and deferred hidden charts`, async () => {
      const headings = await page.locator(".dashboard-section h2").allInnerTexts();
      assert.deepEqual(headings, EXPECTED_HEADINGS);
      assert.equal(await page.locator("#farm-select").inputValue(), scope);
      const deferred = await page.evaluate(() => {
        const el = document.getElementById("chart-climate-rain");
        return Boolean(el && (el.querySelector(".main-svg") || el.data));
      });
      assert.equal(deferred, false, `${scope}: hidden climate chart deferred`);
    });

    for (const section of SECTIONS) {
      await check(`${scope}: desktop ${section.id} renders`, async () => {
        await page.click(`.nav-button[data-target="${section.target}"]`);
        const sel = `#${section.id}`;
        if (section.id !== "section-intelligence") await waitPlotsInSection(page, sel);
        else await page.waitForTimeout(200);
        await auditSection(page, sel, `${scope} ${section.id} desktop`);
        if (section.id === "section-overview") await checkOverview(page, scope, `${scope} overview desktop`, false);
        if (section.id === "section-history") await checkHistory(page, `${scope} history desktop`, false);
        if (section.id === "section-vegetation") await checkDevelopment(page, `${scope} development desktop`, false);
        if (section.id === "section-climate") await checkClimate(page, `${scope} climate desktop`, false);
        if (section.id === "section-intelligence") await checkInsights(page, `${scope} insights desktop`, false);
        const file = path.join(SHOT_DIR, screenshotName(scope, section.id, "desktop"));
        await page.locator(sel).screenshot({ path: file });
        results.screenshots.push(file);
      });
    }

    await check(`${scope}: banned wording and no errors desktop`, async () => {
      await checkBannedText(page, `${scope} desktop`);
    });

    await check(`${scope}: mobile 390px all sections render without overflow`, async () => {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.reload({ waitUntil: "load", timeout: 120000 });
      await page.waitForTimeout(500);
      for (const section of SECTIONS) {
        await page.click(`.nav-button[data-target="${section.target}"]`);
        const sel = `#${section.id}`;
        if (section.id !== "section-intelligence") await waitPlotsInSection(page, sel);
        else await page.waitForTimeout(200);
        await auditSection(page, sel, `${scope} ${section.id} mobile`);
      }
      await checkBannedText(page, `${scope} mobile`);
    });
  }

  await browser.close();
  assert.deepEqual(results.consoleErrors, [], "console errors detected");
  assert.deepEqual(results.pageErrors, [], "page errors detected");
  assert.deepEqual(results.failedRequests, [], "failed network requests detected");
  assert.deepEqual(results.externalRequests, [], "external requests detected");
  results.status = "pass";
  results.completedAt = new Date().toISOString();
  fs.writeFileSync(path.join(OUT_DIR, "browser_regression_results.json"), JSON.stringify(results, null, 2) + "\n");
  console.log(`PASS ${results.checks.length} browser regression checks across ${SCOPES.length} views`);
  console.log(`Results: ${path.join(OUT_DIR, "browser_regression_results.json")}`);
  console.log(`Screenshots: ${results.screenshots.length} under ${SHOT_DIR}`);
}

main().catch((err) => {
  console.error(err && err.stack ? err.stack : String(err));
  process.exit(1);
});
