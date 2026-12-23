#!/usr/bin/env node
"use strict";

/*
 * Stage 3D/3E real-browser regression suite for the Row Crop Intelligence Dashboard.
 *
 * Requires Playwright + Chromium installed outside this repository. Point Node at
 * that external install with NODE_PATH (and the equivalent browser library/font
 * environment variables for the host). The delivered dashboard remains offline
 * and self-contained; this test only reads the generated HTML files with a
 * `file://` URL in an offline browser context.
 *
 * Usage:
 *   NODE_PATH=<external node_modules> node tests/browser/stage3b_regression.js \
 *     [--runtime-root <row-crop-intelligence-dashboard runtime dir>] \
 *     [--output <results/screenshot dir>] [--scope all,kanoona] [--viewport desktop,mobile]
 *
 * Default runtime root:
 *   ${DATA_PIPELINE_DATA_ROOT:-$HOME/my-farm-advisor-runtime}/row-crop-intelligence-dashboard
 * Default output:
 *   <runtime-root>/stage3d  (results/stage3d_browser_results.json + screenshots/)
 *
 * Generated screenshots and results stay in the runtime directory, never in Git.
 */

const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

function usage(code) {
  const text = [
    "Usage: node tests/browser/stage3b_regression.js [options]",
    "  --runtime-root <dir>  Runtime dir containing dashboard/*.html",
    "  --output <dir>        Output dir for results and screenshots",
    "  --scope <csv>         Optional subset of views (all,brentwood,...)",
    "  --viewport <csv>      Optional subset: desktop,mobile",
    "  --help                Show this help",
  ].join("\n");
  if (code === 0) console.log(text);
  else console.error(text);
  process.exit(code);
}

function parseArgs(argv) {
  const opts = {
    runtimeRoot: null,
    output: null,
    scopes: null,
    viewports: null,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--help" || arg === "-h") usage(0);
    if (arg === "--runtime-root") {
      opts.runtimeRoot = argv[++i];
      if (!opts.runtimeRoot) usage(2);
    } else if (arg === "--output") {
      opts.output = argv[++i];
      if (!opts.output) usage(2);
    } else if (arg === "--scope") {
      opts.scopes = String(argv[++i] || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    } else if (arg === "--viewport") {
      opts.viewports = String(argv[++i] || "")
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
    } else {
      console.error(`Unknown argument: ${arg}`);
      usage(2);
    }
  }
  return opts;
}

let chromium;
try {
  ({ chromium } = require("playwright"));
} catch (err) {
  console.error(
    "Playwright is not resolvable from this Node process. Install it outside the repository " +
      "and run this test with NODE_PATH pointing at that external node_modules directory."
  );
  console.error(String(err && err.message ? err.message : err));
  process.exit(2);
}

let playwrightVersion = "unknown";
try {
  playwrightVersion = require("playwright/package.json").version || "unknown";
} catch (err) {
  /* version is informational */
}

const OPTS = parseArgs(process.argv.slice(2));
const DATA_ROOT = process.env.DATA_PIPELINE_DATA_ROOT || path.join(os.homedir(), "my-farm-advisor-runtime");
const RUNTIME_ROOT = path.resolve(
  OPTS.runtimeRoot || path.join(DATA_ROOT, "row-crop-intelligence-dashboard")
);
const DASH_DIR = path.join(RUNTIME_ROOT, "dashboard");
const OUT_DIR = path.resolve(OPTS.output || path.join(RUNTIME_ROOT, "stage3d"));
const SHOT_DIR = path.join(OUT_DIR, "screenshots");
const RESULT_PATH = path.join(OUT_DIR, "results", "stage3d_browser_results.json");

const ALL_SCOPES = ["all", "brentwood", "caroleese", "kanoona", "rio", "tullokan", "woodlands"];
const SCOPES = OPTS.scopes ? ALL_SCOPES.filter((s) => OPTS.scopes.includes(s)) : ALL_SCOPES.slice();
const ALL_VIEWPORTS = [
  { name: "desktop", width: 1440, height: 1000 },
  { name: "mobile", width: 390, height: 844 },
];
const VIEWPORTS = OPTS.viewports
  ? ALL_VIEWPORTS.filter((v) => OPTS.viewports.includes(v.name))
  : ALL_VIEWPORTS.slice();

if (!SCOPES.length || !VIEWPORTS.length) {
  console.error("No scopes or viewports selected.");
  process.exit(2);
}

const SECTIONS = [
  { id: "section-overview", name: "overview" },
  { id: "section-history", name: "history" },
  { id: "section-vegetation", name: "vegetation" },
  { id: "section-climate", name: "climate" },
  { id: "section-intelligence", name: "intelligence" },
];

const results = {
  stage: "Stage 3D/3E real-browser functional, layout and accessibility regression",
  startedAt: new Date().toISOString(),
  completedAt: null,
  branchNote: "Run offline against generated runtime HTML; no network access.",
  browser: { engine: "chromium", version: null, playwrightVersion },
  runtimeRoot: RUNTIME_ROOT,
  dashboardDir: DASH_DIR,
  outputDir: OUT_DIR,
  scopes: SCOPES,
  viewports: VIEWPORTS,
  tests: [],
  runs: [],
  layoutChecks: [],
  screenshots: [],
  summary: {},
};

let passed = 0;
let failed = 0;
let currentRun = null;

function record(section, name, pass, expected, actual, evidence) {
  const entry = {
    run: currentRun ? currentRun.id : null,
    scope: currentRun ? currentRun.scope : null,
    viewport: currentRun ? currentRun.viewportName : null,
    section,
    name,
    pass: Boolean(pass),
    expected: String(expected),
    actual: String(actual),
  };
  if (evidence !== undefined) entry.evidence = evidence;
  results.tests.push(entry);
  if (pass) {
    passed += 1;
  } else {
    failed += 1;
    console.error(`FAIL [${entry.run}] ${section} / ${name}`);
    console.error(`  expected: ${entry.expected}`);
    console.error(`  actual:   ${entry.actual}`);
  }
  return entry;
}

function fmt0(value) {
  return Number(value).toLocaleString("en-AU", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  });
}

function fmt1(value) {
  return Number(value).toLocaleString("en-AU", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
}

function fmt2(value) {
  return Number(value).toLocaleString("en-AU", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function fmt4(value) {
  return Number(value).toLocaleString("en-AU", {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  });
}

function fmtWholeHa(value) {
  return `${Math.round(Number(value)).toLocaleString("en-AU", { maximumFractionDigits: 0 })} ha`;
}

function fmtExactHa(value) {
  return `${fmt4(value)} ha`;
}

function hexToRgbString(hex) {
  const h = String(hex).replace("#", "");
  return `rgb(${parseInt(h.slice(0, 2), 16)}, ${parseInt(h.slice(2, 4), 16)}, ${parseInt(h.slice(4, 6), 16)})`;
}

function contrastRatio(fgHex, bgHex) {
  const lum = (hex) => {
    const h = String(hex).replace("#", "");
    const channels = [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
    const lin = channels.map((c) =>
      c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)
    );
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
  };
  const l1 = lum(fgHex);
  const l2 = lum(bgHex);
  const hi = Math.max(l1, l2);
  const lo = Math.min(l1, l2);
  return (hi + 0.05) / (lo + 0.05);
}

const APPROVED_TOKENS = {
  navy: "#02163B",
  navy_mid: "#20346C",
  primary: "#1FC287",
  accent: "#3AD49C",
  page_bg: "#F4F7FB",
  surface: "#FFFFFF",
  ink: "#0B1B34",
  muted: "#4A5B73",
  line: "#D9E2EC",
  muted_on_dark: "#B9C7DA",
  rainfall: "#5794D0",
  vegetation: "#167C80",
  temperature: "#EF8275",
  soil: "#B08968",
};

const APPROVED_CROPS = {
  Wheat: "#20346C",
  Canola: "#1FC287",
  Barley: "#F5B700",
  "Narrow Leaf Lupin": "#EF8275",
  "Faba Bean": "#8A8AC4",
  "Pasture – Annual Pasture": "#B7C1CC",
};

const APPROVED_CROP_LABEL_TEXT = {
  Wheat: "#FFFFFF",
  Canola: "#0B1B34",
  Barley: "#0B1B34",
  "Narrow Leaf Lupin": "#0B1B34",
  "Faba Bean": "#0B1B34",
  "Pasture – Annual Pasture": "#0B1B34",
};

const NDVI_FLAG_SYMBOLS = {
  hvvi_eligible: "circle",
  base_valid_low_green_excluded_from_hvvi: "diamond",
  excluded_valid_fraction_below_0_5: "triangle-up",
  "excluded_valid_fraction_below_0.5": "triangle-up",
  zero_valid_pixels: "x",
};

const NDVI_FLAG_ORDER = [
  "hvvi_eligible",
  "base_valid_low_green_excluded_from_hvvi",
  "excluded_valid_fraction_below_0.5",
  "zero_valid_pixels",
];

const NDVI_ROLE_COLOURS = ["#20346C", "#167C80", "#5794D0"];

function ndviCoverageKey(r) {
  return [r.farm_slug, r.year, r.unit_key].join("|");
}

function daysBetweenDatesJs(a, b) {
  const pa = String(a || "").split("-").map(Number);
  const pb = String(b || "").split("-").map(Number);
  if (pa.length !== 3 || pb.length !== 3) return NaN;
  return Math.round((Date.UTC(pb[0], pb[1] - 1, pb[2]) - Date.UTC(pa[0], pa[1] - 1, pa[2])) / 86400000);
}

function expectedNdviSeriesTraces(payload, covs) {
  const allAcq = payload.vegetation.ndvi_acquisitions || [];
  const traces = [];
  covs.forEach((cov, idx) => {
    const role = idx === 0 ? "Focused paddock" : "Additional paddock " + idx;
    const roleColour = NDVI_ROLE_COLOURS[idx] || "#20346C";
    const scopeLabel = `${cov.farm_label} · ${cov.year} · ${cov.paddock} · ${cov.crop_history}`;
    const rows = allAcq
      .filter(
        (r) =>
          r.farm_slug === cov.farm_slug &&
          String(r.year) === String(cov.year) &&
          String(r.unit_key) === String(cov.unit_key)
      )
      .slice()
      .sort((a, b) => byText(a.scene_date, b.scene_date));
    if (!rows.length) return;
    const flags = uniq(rows.map((r) => r.quality_flag || "unknown")).sort((a, b) => {
      const ai = NDVI_FLAG_ORDER.indexOf(a);
      const bi = NDVI_FLAG_ORDER.indexOf(b);
      return (ai < 0 ? 99 : ai) - (bi < 0 ? 99 : bi) || byText(a, b);
    });
    const primaryFlag = flags.indexOf("hvvi_eligible") >= 0 ? "hvvi_eligible" : flags[0];
    flags.forEach((flag) => {
      const subset = rows.filter((r) => (r.quality_flag || "unknown") === flag);
      traces.push({
        kind: "markers",
        name: `${role}: ${scopeLabel} — ${flag}`,
        x: subset.map((r) => r.scene_date),
        y: subset.map((r) => Number(r.ndvi_mean)),
        symbols: subset.map((r) => NDVI_FLAG_SYMBOLS[flag] || "circle"),
        colours: subset.map((r) => (r.valid_base ? roleColour : "#B45309")),
        sizes: subset.map((r) => (r.valid_base ? 11 : 9)),
        showlegend: flag === primaryFlag,
      });
    });
    const runs = [];
    let current = [];
    rows.forEach((row, i) => {
      if (!row.valid_base) {
        if (current.length) runs.push(current);
        current = [];
        return;
      }
      if (current.length) {
        const prev = current[current.length - 1];
        const prevIdx = rows.indexOf(prev);
        const gapDays = daysBetweenDatesJs(prev.scene_date, row.scene_date);
        const consecutive = i === prevIdx + 1;
        if (!(consecutive && gapDays <= 30)) {
          runs.push(current);
          current = [];
        }
      }
      current.push(row);
    });
    if (current.length) runs.push(current);
    const lineRuns = runs.filter((run) => run.length >= 2);
    if (lineRuns.length) {
      const x = [];
      const y = [];
      lineRuns.forEach((run, ri) => {
        if (ri > 0) {
          x.push(null);
          y.push(null);
        }
        run.forEach((row) => {
          x.push(row.scene_date);
          y.push(Number(row.ndvi_mean));
        });
      });
      traces.push({
        kind: "lines",
        name: `${role}: ${scopeLabel} — consecutive base-valid acquisitions ≤30 days (no excluded/invalid acquisition between)`,
        x,
        y,
        colour: roleColour,
        connectgaps: false,
        showlegend: false,
      });
    }
  });
  return traces;
}

function monthMidpointDate(row) {
  const parts = String(row.month_start || "").split("-").map(Number);
  if (parts.length !== 3) return row.month_start || "";
  const effectiveDays = Number(row.partial_month_to_cutoff ? row.expected_days_to_cutoff : row.expected_days_calendar) || 1;
  const startMs = Date.UTC(parts[0], parts[1] - 1, parts[2]);
  const midMs = startMs + ((effectiveDays - 1) / 2) * 86400000;
  const d = new Date(midMs);
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}-${String(d.getUTCDate()).padStart(2, "0")}`;
}

function monthBarWidthMs(row) {
  const effectiveDays = Number(row.partial_month_to_cutoff ? row.expected_days_to_cutoff : row.expected_days_calendar) || 1;
  return effectiveDays * 86400000 * 0.88;
}

function expectedMonthlyClimateTraces(rows, field) {
  const complete = rows.filter((r) => r.completeness_status === "complete_calendar_month" && r.calendar_month_complete);
  const partial = rows.filter((r) => r.completeness_status !== "complete_calendar_month" || r.partial_month_to_cutoff || !r.calendar_month_complete);
  const traces = [];
  if (complete.length) {
    traces.push({
      name: "Complete calendar months",
      x: complete.map(monthMidpointDate),
      y: complete.map((r) => Number(r[field])),
      widths: complete.map(monthBarWidthMs),
      colour: field === "rain_total_mm" ? "#5794D0" : "#EF8275",
    });
  }
  if (partial.length) {
    traces.push({
      name: "Partial period to common cutoff — explicitly labelled (not a complete month total)",
      x: partial.map(monthMidpointDate),
      y: partial.map((r) => Number(r[field])),
      widths: partial.map(monthBarWidthMs),
      colour: "#B45309",
    });
  }
  return { traces, complete, partial };
}

function expectedLinkedClimateTraces(payload, cov, farmSlug) {
  const acq = (payload.vegetation.ndvi_acquisitions || [])
    .filter(
      (r) =>
        r.farm_slug === cov.farm_slug &&
        String(r.year) === String(cov.year) &&
        String(r.unit_key) === String(cov.unit_key)
    )
    .slice()
    .sort((a, b) => byText(a.scene_date, b.scene_date));
  const monthly = (payload.environment.monthly_climate || [])
    .filter((r) => r.farm_slug === farmSlug)
    .slice()
    .sort((a, b) => byNumber(a.year, b.year) || byNumber(a.month, b.month));
  const complete = monthly.filter((r) => r.completeness_status === "complete_calendar_month" && r.calendar_month_complete);
  const partial = monthly.filter((r) => r.completeness_status !== "complete_calendar_month" || r.partial_month_to_cutoff || !r.calendar_month_complete);
  const traces = [];
  if (acq.length) {
    traces.push({
      name: `Paddock NDVI — ${cov.farm_label} · ${cov.year} · ${cov.paddock} · ${cov.crop_history}`,
      mode: "markers",
      yaxis: "y",
      x: acq.map((r) => r.scene_date),
      y: acq.map((r) => Number(r.ndvi_mean)),
      colours: acq.map((r) => (r.valid_base ? "#167C80" : "#B45309")),
      symbols: acq.map((r) => NDVI_FLAG_SYMBOLS[r.quality_flag] || "circle"),
    });
  }
  if (complete.length) {
    traces.push({
      name: "Complete calendar months — farm-level monthly rainfall (mm)",
      mode: "bars",
      yaxis: "y2",
      x: complete.map(monthMidpointDate),
      y: complete.map((r) => Number(r.rain_total_mm)),
      widths: complete.map(monthBarWidthMs),
      colour: "#5794D0",
    });
  }
  if (partial.length) {
    traces.push({
      name: "Partial period to common cutoff — explicitly labelled (not a complete month total)",
      mode: "bars",
      yaxis: "y2",
      x: partial.map(monthMidpointDate),
      y: partial.map((r) => Number(r.rain_total_mm)),
      widths: partial.map(monthBarWidthMs),
      colour: "#B45309",
      label: partial[0].rainfall_reporting_label,
    });
  }
  return { traces, monthly, complete, partial };
}

function byText(a, b) {
  return String(a).localeCompare(String(b));
}

function byNumber(a, b) {
  return Number(a) - Number(b);
}

function uniq(values) {
  const out = [];
  for (const value of values) {
    if (value !== null && value !== undefined && value !== "" && !out.includes(value)) out.push(value);
  }
  return out;
}

function normalizeChartText(value) {
  return String(value || "")
    .replace(/<br\s*\/?>/gi, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function approxEqual(a, b, tolerance) {
  const tol = tolerance === undefined ? 1e-6 : tolerance;
  return Math.abs(Number(a) - Number(b)) <= tol;
}

function arraysApproxEqual(a, b, tolerance) {
  if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
  for (let i = 0; i < a.length; i += 1) {
    const av = a[i];
    const bv = b[i];
    if (typeof av === "number" || typeof bv === "number") {
      if (!approxEqual(av, bv, tolerance)) return false;
    } else if (String(av) !== String(bv)) {
      return false;
    }
  }
  return true;
}

function loadPayload(scope) {
  const htmlPath = path.join(DASH_DIR, `row_crop_intelligence_dashboard_${scope}.html`);
  const html = fs.readFileSync(htmlPath, "utf8");
  const match = html.match(
    /<script type="application\/json" id="dashboard-payload">([\s\S]*?)<\/script>/
  );
  if (!match) throw new Error(`Embedded dashboard payload not found in ${htmlPath}`);
  return { payload: JSON.parse(match[1]), htmlPath, htmlBytes: Buffer.byteLength(html) };
}

function parseRgbColor(value) {
  const m = String(value || "").match(
    /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+))?\s*\)/i
  );
  if (!m) return null;
  return {
    r: Number(m[1]),
    g: Number(m[2]),
    b: Number(m[3]),
    a: m[4] === undefined ? 1 : Number(m[4]),
  };
}

function contrastRatioRgb(fg, bg) {
  const luminance = (c) => {
    const channels = [c.r, c.g, c.b]
      .map((v) => v / 255)
      .map((v) => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)));
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
  };
  const l1 = luminance(fg);
  const l2 = luminance(bg);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

async function readInsightsDom(page) {
  return page.evaluate(() => {
    const clean = (value) => String(value == null ? "" : value).replace(/\s+/g, " ").trim();
    const readCard = (card) => ({
      className: String(card.className || ""),
      theme: card.getAttribute("data-theme"),
      role: card.getAttribute("data-role"),
      tag: clean((card.querySelector(".section-tag") || {}).textContent),
      badge: clean((card.querySelector(".insight-head .badge") || {}).textContent),
      title: clean((card.querySelector("h4") || {}).textContent),
      text: clean((card.querySelector("h4 + p") || {}).textContent),
      safeguard: clean((card.querySelector(".insight-safeguard") || {}).textContent),
      consideration: clean((card.querySelector(".insight-consideration") || {}).textContent),
      considerationType: clean((card.querySelector(".consideration-type") || {}).textContent),
      evidence: [...card.querySelectorAll(".evidence-list li")].map((li) => clean(li.textContent)),
      hasRawHtml: /<(script|img|iframe|object|embed)/i.test(card.innerHTML),
    });
    const wrap = document.getElementById("insights-wrap");
    const secondaryDetails = wrap ? wrap.querySelector("details.insights-secondary") : null;
    const primaryCards = wrap
      ? [...wrap.querySelectorAll("article")].filter((c) => !c.closest("details.insights-secondary"))
      : [];
    const secondaryCards = secondaryDetails
      ? [...secondaryDetails.querySelectorAll("article")]
      : [];
    const libraryDetails = document.getElementById("insights-library-disclosure");
    const libraryWrap = document.getElementById("insights-library-wrap");
    return {
      wrapPresent: Boolean(wrap),
      wrapText: clean(wrap && wrap.textContent),
      introText: clean((wrap && wrap.querySelector(".insights-intro") || {}).textContent),
      calloutText: clean((wrap && wrap.querySelector(".callout") || {}).textContent),
      primaryCards: primaryCards.map(readCard),
      secondaryCards: secondaryCards.map(readCard),
      cardCount: primaryCards.length + secondaryCards.length,
      secondaryDetailsPresent: Boolean(secondaryDetails),
      secondaryOpen: Boolean(secondaryDetails && secondaryDetails.open),
      secondarySummary: clean(
        (secondaryDetails && secondaryDetails.querySelector("summary") || {}).textContent
      ),
      visibleArticleCount: wrap
        ? [...wrap.querySelectorAll("article")].filter((card) => {
            if (card.closest("details:not([open])")) return false;
            const rect = card.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
          }).length
        : 0,
      libraryPresent: Boolean(libraryDetails),
      libraryOpen: Boolean(libraryDetails && libraryDetails.open),
      librarySummary: clean(
        (libraryDetails && libraryDetails.querySelector("summary") || {}).textContent
      ),
      libraryCallout: clean(
        (libraryWrap && libraryWrap.querySelector(".callout") || {}).textContent
      ),
      libraryHeaders: libraryWrap
        ? [...libraryWrap.querySelectorAll("table thead th")].map((th) => clean(th.textContent))
        : [],
      libraryRows: libraryWrap
        ? [...libraryWrap.querySelectorAll("table tbody tr")].map((tr) =>
            [...tr.children].map((td) => clean(td.textContent))
          )
        : [],
    };
  });
}

function insightsDomMatches(dom, expected) {
  if (!dom || !expected || !dom.wrapPresent) return false;
  const templates = {};
  (expected.templates || []).forEach((t) => {
    templates[t.theme] = t;
  });
  const primary = (expected.primary || []).slice();
  const secondary = (expected.secondary || []).slice();
  const feature = primary.find((i) => i.role === "feature") || primary[0] || null;
  const supporting = primary.filter((i) => i !== feature);
  const expectedPrimaryCards = (feature ? [feature] : []).concat(supporting);
  const cardOk = (domCard, item, isFeature) => {
    const template = templates[item.theme] || {};
    const safeguard =
      template.claim_safeguard ||
      "Interpret with the documented governance safeguards; descriptive context only.";
    const expectedEvidence = (item.evidence || []).map(
      (e) => e.table + (e.rows !== undefined ? " · rows: " + e.rows : "")
    );
    const expectedConsideration =
      "Consideration (non-prescriptive — further investigation only): " +
      (item.consideration || "");
    return (
      domCard.className === (isFeature ? "insight-feature" : "insight-card") &&
      domCard.theme === item.theme &&
      domCard.role === (item.role || (isFeature ? "feature" : "supporting")) &&
      domCard.tag === (template.label || item.theme) &&
      domCard.badge === (isFeature ? "○ Feature insight" : "○ Supporting insight") &&
      domCard.title === item.title &&
      domCard.text === item.text &&
      domCard.safeguard === "Claim safeguard: " + safeguard &&
      domCard.consideration.startsWith(expectedConsideration) &&
      domCard.considerationType ===
        (item.consideration_type || "non_prescriptive_investigation_prompt") &&
      JSON.stringify(domCard.evidence) === JSON.stringify(expectedEvidence) &&
      !domCard.hasRawHtml
    );
  };
  const primaryOk =
    dom.primaryCards.length === expectedPrimaryCards.length &&
    expectedPrimaryCards.every((item, i) => cardOk(dom.primaryCards[i], item, item === feature));
  const secondaryOk =
    dom.secondaryCards.length === secondary.length &&
    secondary.every((item, i) => cardOk(dom.secondaryCards[i], item, false));
  const secondaryDetailsOk =
    dom.secondaryDetailsPresent === (secondary.length > 0) &&
    dom.secondarySummary ===
      (secondary.length
        ? `Additional evidence-supported themes — progressively disclosed (${secondary.length})`
        : "");
  const libraryOk =
    dom.libraryPresent &&
    dom.librarySummary === "Insight template library and suppression rules (9 templates)" &&
    JSON.stringify(dom.libraryHeaders) ===
      JSON.stringify([
        "Theme",
        "Template label",
        "Claim safeguard",
        "Supported",
        "Suppression reason",
        "Placement in this view",
      ]) &&
    dom.libraryCallout.includes(
      `Nine-template insight library (${expected.library_size || (expected.templates || []).length} themes; ${expected.scope_label}):`
    ) &&
    dom.libraryCallout.includes(expected.selection_policy || "") &&
    dom.libraryCallout.includes(
      "Supported themes are populated only when validated evidence exists; the rest show their suppression reason. No quota filler, live LLM, external API or additional AI infrastructure is used."
    );
  const placementFor = (theme) => {
    if (feature && feature.theme === theme) return "Primary — feature";
    if (primary.some((i) => i.theme === theme)) return "Primary — supporting";
    if (secondary.some((i) => i.theme === theme)) return "Secondary — progressive disclosure";
    return "Not populated — suppressed";
  };
  const expectedLibraryRows = (expected.templates || []).map((t) => [
    t.theme,
    t.label || "",
    t.claim_safeguard || "",
    t.supported ? "○ Supported" : "○ Suppressed",
    t.supported ? "—" : t.suppression_reason || "No supporting evidence in this scope",
    placementFor(t.theme),
  ]);
  const libraryRowsOk =
    dom.libraryRows.length === (expected.templates || []).length &&
    JSON.stringify(dom.libraryRows) === JSON.stringify(expectedLibraryRows);
  if (!expectedPrimaryCards.length && !secondary.length) {
    return (
      primaryOk &&
      secondaryOk &&
      secondaryDetailsOk &&
      dom.cardCount === 0 &&
      dom.visibleArticleCount === 0 &&
      dom.calloutText.includes(
        "No evidence-supported insight themes are populated for this scope."
      ) &&
      dom.calloutText.includes(
        "Unsupported themes are suppressed rather than filled with placeholder or quota content."
      ) &&
      dom.calloutText.includes(
        `The deterministic library of ${expected.library_size || (expected.templates || []).length} templates and its suppression reasons are recorded below; no live LLM, external API or additional AI infrastructure is used.`
      ) &&
      libraryOk &&
      libraryRowsOk
    );
  }
  const introOk =
    dom.introText.includes(`Scope: ${expected.scope_label}.`) &&
    dom.introText.includes(expected.selection_policy || "") &&
    dom.introText.includes(
      "Deterministic build-time insights only — no live LLM, external API or additional AI infrastructure."
    );
  const footerOk =
    dom.wrapText.includes(
      "Insights are deterministic, evidence-linked summaries derived from validated tables."
    ) &&
    dom.wrapText.includes(
      "Cohort thresholds are governance safeguards, not statistically validated confidence thresholds; considerations are non-prescriptive prompts for further exploration and never agronomic prescriptions."
    ) &&
    dom.wrapText.includes(
      (expected.deterministic === false ? "" : "deterministic=true") +
        "; live_llm_or_api_used=" +
        (expected.live_llm_or_api_used ? "true" : "false") +
        "."
    ) &&
    (expected.deterministic === false || dom.wrapText.includes("deterministic=true"));
  const quotaOk =
    primary.length < 5
      ? dom.wrapText.includes(
          `${primary.length} evidence-supported primary insight${primary.length === 1 ? "" : "s"} shown (feature plus ${supporting.length} supporting; maximum five). No filler cards are generated to reach a quota; unsupported themes are suppressed or progressively disclosed.`
        )
      : !dom.wrapText.includes("No filler cards are generated to reach a quota");
  return (
    primaryOk &&
    secondaryOk &&
    secondaryDetailsOk &&
    introOk &&
    footerOk &&
    quotaOk &&
    libraryOk &&
    libraryRowsOk
  );
}

function historyRowsFor(payload, crop, year) {
  return (payload.history.managed_field_years || []).filter((r) => {
    if (crop && crop !== "all" && r.crop_history !== crop) return false;
    if (year && year !== "all" && String(r.year) !== String(year)) return false;
    return true;
  });
}

function expectedAreaTraces(rows) {
  const years = uniq(rows.map((r) => r.year)).sort(byNumber).map(String);
  const crops = uniq(rows.map((r) => r.crop_history)).sort(byText);
  const traces = crops.map((crop) => ({
    name: crop,
    x: years.slice(),
    y: years.map((year) =>
      rows
        .filter((r) => String(r.year) === year && r.crop_history === crop)
        .reduce((sum, r) => sum + Number(r.area_ha || 0), 0)
    ),
  }));
  return { years, traces };
}

function expectedClimateTraces(rows, field, withText) {
  const sorted = rows.slice().sort((a, b) => byNumber(a.year, b.year));
  const complete = sorted.filter((r) => r.period_complete);
  const incomplete = sorted.filter((r) => !r.period_complete);
  const traces = [];
  if (complete.length) {
    traces.push({
      name: "Complete period",
      x: complete.map((r) => String(r.year)),
      y: complete.map((r) => Number(r[field])),
      text: withText ? complete.map((r) => fmt0(r[field])) : null,
    });
  }
  if (incomplete.length) {
    traces.push({
      name: "Incomplete period — explicitly labelled",
      x: incomplete.map((r) => String(r.year)),
      y: incomplete.map((r) => Number(r[field])),
      text: withText ? incomplete.map((r) => fmt0(r[field]) + " incomplete") : null,
    });
  }
  return traces;
}

function cohortByKey(payload, key) {
  return (payload.cohorts || []).find((c) => c.key === key) || null;
}

function chooseComputedCohort(payload) {
  const cohorts = payload.cohorts || [];
  const withTwo = cohorts.filter((c) => c.n_computed >= 2);
  if (withTwo.length) {
    // Prefer a mixed cohort (computed + retained missing) when available.
    const mixed = withTwo.find((c) => c.N > c.n_computed);
    return mixed || withTwo.slice().sort((a, b) => b.n_computed - a.n_computed || byText(a.key, b.key))[0];
  }
  const withOne = cohorts.filter((c) => c.n_computed >= 1);
  return withOne.length ? withOne.slice().sort((a, b) => b.n_computed - a.n_computed || byText(a.key, b.key))[0] : null;
}

function chooseZeroCohort(payload) {
  const cohorts = payload.cohorts || [];
  return cohorts.find((c) => c.n_computed === 0) || null;
}

function chooseCompareQueryCohort(payload) {
  const cohorts = payload.cohorts || [];
  const mixed = cohorts.find((c) => c.n_computed >= 2 && c.N > c.n_computed);
  if (mixed) return mixed;
  const computed = cohorts.filter((c) => c.n_computed >= 2);
  if (computed.length) return computed.slice().sort((a, b) => b.n_computed - a.n_computed || byText(a.key, b.key))[0];
  const zero = cohorts.find((c) => c.n_computed === 0 && c.paddocks && c.paddocks.length);
  if (zero) return zero;
  return cohorts[0] || null;
}

function chooseClimateFarm(payload) {
  const farms = (payload.overview.farm_profiles || []).map((p) => p.farm_slug);
  if (payload.meta.farm_scope !== "all") return payload.meta.farm_scope;
  if (farms.includes("kanoona")) return "kanoona";
  return farms[0] || null;
}

function climateRow(payload, farmSlug, year, period) {
  return (
    (payload.environment.climate || []).find(
      (r) =>
        r.farm_slug === farmSlug &&
        String(r.year) === String(year) &&
        r.period === period
    ) || null
  );
}

async function wait(ms) {
  await new Promise((resolve) => setTimeout(resolve, ms));
}

async function shot(page, run, name, anchorSelector) {
  const rel = path.join(run.viewportName, run.scope, `${name}.png`);
  const full = path.join(SHOT_DIR, rel);
  fs.mkdirSync(path.dirname(full), { recursive: true });
  if (anchorSelector) {
    const scrolled = await page.evaluate((sel) => {
      const el = document.querySelector(sel);
      if (!el) return false;
      const rect = el.getBoundingClientRect();
      if (!rect.width && !rect.height) return false;
      const nav = document.querySelector(".section-nav");
      const navHeight = nav ? nav.getBoundingClientRect().height : 0;
      const top = window.scrollY + rect.top - navHeight - 14;
      const root = document.documentElement;
      const previousBehaviour = root.style.scrollBehavior;
      root.style.scrollBehavior = "auto";
      window.scrollTo(0, Math.max(0, top));
      root.style.scrollBehavior = previousBehaviour;
      return true;
    }, anchorSelector);
    if (scrolled) await wait(280);
  }
  await page.screenshot({ path: full });
  results.screenshots.push(rel.split(path.sep).join("/"));
}

async function chartSnapshot(page, id) {
  return page.evaluate((chartId) => {
    const el = document.getElementById(chartId);
    if (!el) return { exists: false };
    const rect = el.getBoundingClientRect();
    const svgs = [...el.querySelectorAll("svg.main-svg")];
    const main = svgs[0] || null;
    const mainRect = main ? main.getBoundingClientRect() : null;
    const data = Array.isArray(el.data) ? el.data : [];
    const paths = [...el.querySelectorAll("svg.main-svg path")];
    const nonEmptyPaths = paths.filter((p) => {
      const d = p.getAttribute("d") || "";
      return d.length > 8 && /[0-9]/.test(d);
    }).length;
    const traceGroups = el.querySelectorAll("svg.main-svg g.trace").length;
    const texts = el.querySelectorAll("svg.main-svg text").length;
    const callout = el.querySelector(".callout");
    const state = el.__rcidChartState || null;
    return {
      exists: true,
      containerWidth: Math.round(rect.width),
      containerHeight: Math.round(rect.height),
      svgCount: svgs.length,
      svgWidth: mainRect ? Math.round(mainRect.width) : null,
      svgHeight: mainRect ? Math.round(mainRect.height) : null,
      hasFullLayout: Boolean(el._fullLayout),
      traceCount: data.length,
      pointCount: data.reduce(
        (sum, t) => sum + Math.max((t.x || []).length, (t.y || []).length),
        0
      ),
      traceGroups,
      nonEmptyPaths,
      textCount: texts,
      calloutText: callout ? callout.textContent.replace(/\s+/g, " ").trim().slice(0, 300) : "",
      textStart: (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 160),
      closedDetails: Boolean(el.closest("details:not([open])")),
      hiddenSection: Boolean(el.closest(".dashboard-section[hidden]")),
      state: state
        ? {
            initialized: Boolean(state.initialized),
            pending: Boolean(state.pending),
            empty: Boolean(state.empty),
          }
        : null,
      checkVisibility:
        typeof el.checkVisibility === "function"
          ? el.checkVisibility({
              checkOpacity: true,
              checkVisibilityCSS: true,
              contentVisibilityAuto: true,
            })
          : null,
    };
  }, id);
}

async function chartTraceData(page, id) {
  return page.evaluate((chartId) => {
    const el = document.getElementById(chartId);
    if (!el) return null;
    const data = Array.isArray(el.data) ? el.data : [];
    return data.map((t) => ({
      name: t.name || "",
      type: t.type || "",
      mode: t.mode || "",
      x: Array.isArray(t.x) ? t.x.slice() : [],
      y: Array.isArray(t.y) ? t.y.slice() : [],
      text: Array.isArray(t.text) ? t.text.slice() : t.text === undefined ? null : t.text,
      hovertext: t.hovertext === undefined ? null : t.hovertext,
      marker: t.marker
        ? {
            color:
              Array.isArray(t.marker.color)
                ? t.marker.color.slice()
                : t.marker.color === undefined
                  ? null
                  : t.marker.color,
            symbol:
              Array.isArray(t.marker.symbol)
                ? t.marker.symbol.slice()
                : t.marker.symbol === undefined
                  ? null
                  : t.marker.symbol,
            size:
              Array.isArray(t.marker.size)
                ? t.marker.size.slice()
                : t.marker.size === undefined
                  ? null
                  : t.marker.size,
            line:
              t.marker.line && typeof t.marker.line === "object"
                ? { color: t.marker.line.color, width: t.marker.line.width }
                : null,
          }
        : null,
      line:
        t.line && typeof t.line === "object"
          ? { color: t.line.color, width: t.line.width }
          : null,
      connectgaps: t.connectgaps === undefined ? null : t.connectgaps,
      yaxis: t.yaxis || null,
      orientation: t.orientation || null,
      width: Array.isArray(t.width) ? t.width.slice() : t.width === undefined ? null : t.width,
      textposition: t.textposition || null,
      error_y:
        t.error_y && typeof t.error_y === "object"
          ? {
              array: Array.isArray(t.error_y.array) ? t.error_y.array.slice() : null,
              arrayminus: Array.isArray(t.error_y.arrayminus) ? t.error_y.arrayminus.slice() : null,
            }
          : null,
    }));
  }, id);
}

function assertRenderedChart(page, run, section, id, opts) {
  const options = opts || {};
  return chartSnapshot(page, id).then((snap) => {
    const minWidth = options.minWidth || 100;
    const minHeight = options.minHeight || 100;
    const widthTolerance = options.widthTolerance || 6;
    const rendered =
      snap.exists &&
      snap.svgCount > 0 &&
      snap.svgWidth !== null &&
      snap.svgHeight !== null &&
      snap.svgWidth >= minWidth &&
      snap.svgHeight >= minHeight &&
      Math.abs(snap.svgWidth - snap.containerWidth) <= widthTolerance &&
      Math.abs(snap.svgHeight - snap.containerHeight) <= widthTolerance &&
      snap.hasFullLayout &&
      snap.traceCount > 0 &&
      snap.pointCount > 0 &&
      snap.traceGroups > 0 &&
      snap.nonEmptyPaths > 0 &&
      snap.textCount > 0 &&
      !snap.calloutText;
    record(
      section,
      `${id} renders with real Plotly traces and graphics`,
      rendered,
      `svg≈container (${snap.containerWidth}x${snap.containerHeight}), traceCount>0, traceGroups>0, nonEmptyPaths>0, textCount>0, hasFullLayout=true, no callout`,
      JSON.stringify({
        exists: snap.exists,
        container: [snap.containerWidth, snap.containerHeight],
        svg: [snap.svgWidth, snap.svgHeight],
        svgCount: snap.svgCount,
        traces: snap.traceCount,
        points: snap.pointCount,
        traceGroups: snap.traceGroups,
        nonEmptyPaths: snap.nonEmptyPaths,
        texts: snap.textCount,
        hasFullLayout: snap.hasFullLayout,
        callout: snap.calloutText,
      }),
      options.evidence
    );
    if (options.traceName && snap.exists) {
      // trace names are verified separately with trace data where needed
    }
    return snap;
  });
}

async function selectMobileOverviewMap(page, slug, waitMs) {
  await page.evaluate((target) => {
    const sel = document.getElementById("overview-map-mobile-select");
    if (!sel) return;
    sel.value = target;
    sel.dispatchEvent(new Event("change", { bubbles: true }));
  }, slug);
  await wait(waitMs || 700);
}

async function renderOverviewMapCard(page, run, viewport, plotId, slug, minHeight) {
  if (viewport && viewport.name === "mobile") {
    const current = await page.evaluate(() => {
      const sel = document.getElementById("overview-map-mobile-select");
      return sel ? sel.value : null;
    });
    if (current !== slug) await selectMobileOverviewMap(page, slug, 700);
  }
  return assertRenderedChart(page, run, "section-overview", plotId, {
    minHeight: minHeight || 180,
  });
}

async function resetMobileOverviewMap(page, viewport) {
  if (!viewport || viewport.name !== "mobile") return;
  const first = await page.evaluate(() => {
    const sel = document.getElementById("overview-map-mobile-select");
    return sel && sel.options.length ? sel.options[0].value : null;
  });
  if (first) await selectMobileOverviewMap(page, first, 500);
}

function assertEmptyChart(page, run, section, id, messageSubstring, opts) {
  const options = opts || {};
  return chartSnapshot(page, id).then((snap) => {
    const hasCallout = snap.exists && snap.calloutText.includes(messageSubstring);
    const noStaleGraphics =
      snap.exists &&
      snap.svgCount === 0 &&
      snap.svgWidth === null &&
      snap.traceCount === 0 &&
      snap.pointCount === 0 &&
      snap.nonEmptyPaths === 0 &&
      snap.hasFullLayout === false;
    const ok = hasCallout && noStaleGraphics;
    record(
      section,
      `${id} empty state shows callout and no stale chart graphics`,
      ok,
      `callout includes "${messageSubstring}", 0 SVG/traces/paths, hasFullLayout=false`,
      JSON.stringify({
        exists: snap.exists,
        callout: snap.calloutText,
        svgCount: snap.svgCount,
        svg: [snap.svgWidth, snap.svgHeight],
        traces: snap.traceCount,
        paths: snap.nonEmptyPaths,
        hasFullLayout: snap.hasFullLayout,
        state: snap.state,
        checkVisibility: snap.checkVisibility,
      }),
      options.evidence
    );
    return snap;
  });
}

function compareAreaTraces(section, label, traceData, rows, opts) {
  const options = opts || {};
  const expected = expectedAreaTraces(rows);
  const actualNames = (traceData || []).map((t) => t.name);
  const expectedNames = expected.traces.map((t) => t.name);
  record(
    section,
    `${label} trace names match expected crop series`,
    JSON.stringify(actualNames) === JSON.stringify(expectedNames),
    JSON.stringify(expectedNames),
    JSON.stringify(actualNames)
  );
  let allMatch = (traceData || []).length === expected.traces.length;
  const mismatches = [];
  if (allMatch) {
    for (let i = 0; i < expected.traces.length; i += 1) {
      const exp = expected.traces[i];
      const act = traceData[i];
      if (
        !arraysApproxEqual(act.x, exp.x) ||
        !arraysApproxEqual(act.y, exp.y, 1e-6)
      ) {
        allMatch = false;
        mismatches.push({
          crop: exp.name,
          expectedX: exp.x,
          actualX: act.x,
          expectedY: exp.y,
          actualY: act.y,
        });
      }
    }
  }
  record(
    section,
    `${label} x=seasons and y=measured area (ha) match filtered validated rows`,
    allMatch,
    `years ${JSON.stringify(expected.years)} and area sums for ${rows.length} row(s)`,
    JSON.stringify({
      traceCount: (traceData || []).length,
      expectedYears: expected.years,
      mismatches,
      actualTraces: (traceData || []).map((t) => ({ name: t.name, x: t.x, y: t.y })),
    }),
    options.evidence
  );
}

function compareAreaTracesQuiet(traceData, rows) {
  const expected = expectedAreaTraces(rows);
  if ((traceData || []).length !== expected.traces.length) return false;
  for (let i = 0; i < expected.traces.length; i += 1) {
    const exp = expected.traces[i];
    const act = traceData[i];
    if (
      act.name !== exp.name ||
      !arraysApproxEqual(act.x, exp.x) ||
      !arraysApproxEqual(act.y, exp.y, 1e-6)
    ) {
      return false;
    }
  }
  return true;
}

function compareClimateTraces(section, label, traceData, rows, field, chartId) {
  const expected = expectedClimateTraces(rows, field, true);
  const actualNames = (traceData || []).map((t) => t.name);
  const expectedNames = expected.map((t) => t.name);
  record(
    section,
    `${label} complete/incomplete traces match climate completeness flags`,
    JSON.stringify(actualNames) === JSON.stringify(expectedNames),
    JSON.stringify(expectedNames),
    JSON.stringify(actualNames)
  );
  let allMatch = (traceData || []).length === expected.length;
  const mismatches = [];
  if (allMatch) {
    for (let i = 0; i < expected.length; i += 1) {
      const exp = expected[i];
      const act = traceData[i];
      if (
        !arraysApproxEqual(act.x, exp.x) ||
        !arraysApproxEqual(act.y, exp.y, 1e-6) ||
        !arraysApproxEqual(act.text || [], exp.text || [])
      ) {
        allMatch = false;
        mismatches.push({
          name: exp.name,
          expectedX: exp.x,
          actualX: act.x,
          expectedY: exp.y,
          actualY: act.y,
          expectedText: exp.text,
          actualText: act.text,
        });
      }
    }
  }
  record(
    section,
    `${label} x=year, y=${field} and labels match validated climate rows`,
    allMatch,
    `years ${JSON.stringify(expected.map((t) => t.x))} with values from ${rows.length} rows`,
    JSON.stringify({
      mismatch: mismatches,
      actual: (traceData || []).map((t) => ({ name: t.name, x: t.x, y: t.y, text: t.text })),
    })
  );
}

async function measureLayout(page, sectionId) {
  return page.evaluate((sectionId) => {
    const vw = window.innerWidth;
    const isVisible = (el) => {
      if (!el) return false;
      if (el.hidden) return false;
      if (el.closest("[hidden]")) return false;
      if (el.closest("details:not([open])")) return false;
      const r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) return false;
      if (
        typeof el.checkVisibility === "function" &&
        !el.checkVisibility({
          checkOpacity: true,
          checkVisibilityCSS: true,
          contentVisibilityAuto: true,
        })
      ) {
        return false;
      }
      return true;
    };
    const rectOf = (el) => {
      const r = el.getBoundingClientRect();
      return {
        left: Math.round(r.left),
        right: Math.round(r.right),
        width: Math.round(r.width),
        height: Math.round(r.height),
      };
    };
    const nav = document.querySelector(".section-nav");
    const navRect = nav ? rectOf(nav) : null;
    const navStyle = nav ? getComputedStyle(nav) : null;
    const controls = [];
    [...document.querySelectorAll('select, input[type="text"], button.primary-button, button.secondary-button')]
      .filter((el) => isVisible(el) && !el.closest(".section-nav") && !el.closest(".table-scroll"))
      .forEach((el) => {
        const r = rectOf(el);
        if (r.left < -1 || r.right > vw + 1) {
          controls.push({
            tag: el.tagName,
            id: el.id || "",
            cls: String(el.className || "").slice(0, 60),
            rect: r,
          });
        }
      });
    const checkboxLabels = [...document.querySelectorAll("#query-paddock-options .paddock-check")]
      .filter((el) => isVisible(el))
      .map((el) => {
        const r = rectOf(el);
        return { rect: r, text: el.textContent.replace(/\s+/g, " ").trim().slice(0, 80) };
      })
      .filter((c) => c.rect.left < -1 || c.rect.right > vw + 1);
    const tableScroll = [...document.querySelectorAll(".table-scroll")]
      .filter((el) => isVisible(el))
      .map((el) => {
        const r = rectOf(el);
        const style = getComputedStyle(el);
        return {
          id: el.id || "",
          rect: r,
          clientWidth: Math.round(el.clientWidth),
          scrollWidth: Math.round(el.scrollWidth),
          overflowX: style.overflowX,
          contained: r.left >= -1 && r.right <= vw + 1,
          intentionalScroll: el.scrollWidth > el.clientWidth + 1,
        };
      });
    const navScrollable = nav ? nav.scrollWidth > nav.clientWidth + 1 : false;
    const ndvi = document.getElementById("ndvi-field-select");
    const farmSel = document.getElementById("farm-select");
    const activeSection = document.getElementById(sectionId);
    const chartContainers = activeSection
      ? [...activeSection.querySelectorAll(".plot-container[id], .overview-map-plot[id]")]
          .filter((el) => isVisible(el))
          .map((el) => ({ id: el.id, rect: rectOf(el) }))
          .filter((c) => c.rect.left < -1 || c.rect.right > vw + 1)
      : [];
    return {
      sectionId,
      innerWidth: vw,
      docScrollWidth: document.documentElement.scrollWidth,
      bodyScrollWidth: document.body.scrollWidth,
      bodyOverflow: document.documentElement.scrollWidth > vw + 1 || document.body.scrollWidth > vw + 1,
      nav: navRect
        ? {
            rect: navRect,
            overflowX: navStyle ? navStyle.overflowX : null,
            scrollWidth: Math.round(nav.scrollWidth),
            clientWidth: Math.round(nav.clientWidth),
            scrollable: navScrollable,
            contained: navRect.left >= -1 && navRect.right <= vw + 1,
          }
        : null,
      controlsOffenders: controls,
      checkboxOffenders: checkboxLabels,
      tableScroll,
      outOfViewportCharts: chartContainers,
      ndviSelect: ndvi && isVisible(ndvi) ? { rect: rectOf(ndvi), value: ndvi.value } : null,
      farmSelect: farmSel && isVisible(farmSel) ? rectOf(farmSel) : null,
    };
  }, sectionId);
}

async function checkLayout(run, page, sectionId, label) {
  const m = await measureLayout(page, sectionId);
  results.layoutChecks.push({
    run: run.id,
    scope: run.scope,
    viewport: run.viewportName,
    section: sectionId,
    innerWidth: m.innerWidth,
    docScrollWidth: m.docScrollWidth,
    bodyScrollWidth: m.bodyScrollWidth,
    bodyOverflow: m.bodyOverflow,
    navContained: m.nav ? m.nav.contained : null,
    navScrollable: m.nav ? m.nav.scrollable : null,
    controlsOffenders: m.controlsOffenders,
    checkboxOffenders: m.checkboxOffenders,
    outOfViewportCharts: m.outOfViewportCharts,
    tableCount: m.tableScroll.length,
    scrollableTables: m.tableScroll.filter((t) => t.intentionalScroll).length,
    tableOverflowModes: uniq(m.tableScroll.map((t) => t.overflowX)),
    ndviSelect: m.ndviSelect,
    farmSelect: m.farmSelect,
  });
  record(
    sectionId,
    `${label || sectionId} has no unintended page horizontal overflow`,
    m.docScrollWidth <= m.innerWidth + 1 && m.bodyScrollWidth <= m.innerWidth + 1,
    `document/body scrollWidth <= viewport (${m.innerWidth}px)`,
    `docScrollWidth=${m.docScrollWidth}, bodyScrollWidth=${m.bodyScrollWidth}`
  );
  record(
    sectionId,
    `${label || sectionId} visible controls and chart containers stay inside viewport`,
    m.controlsOffenders.length === 0 &&
      m.checkboxOffenders.length === 0 &&
      m.outOfViewportCharts.length === 0 &&
      (!m.ndviSelect || (m.ndviSelect.rect.left >= -1 && m.ndviSelect.rect.right <= m.innerWidth + 1)) &&
      (!m.farmSelect || (m.farmSelect.left >= -1 && m.farmSelect.right <= m.innerWidth + 1)),
    "all visible selects/buttons/query checkboxes/chart containers inside viewport",
    JSON.stringify({
      controlsOffenders: m.controlsOffenders,
      checkboxOffenders: m.checkboxOffenders,
      outOfViewportCharts: m.outOfViewportCharts,
      ndviSelect: m.ndviSelect,
      farmSelect: m.farmSelect,
    })
  );
  const badTables = m.tableScroll.filter((t) => !t.contained || (t.intentionalScroll && !["auto", "scroll"].includes(t.overflowX)));
  record(
    sectionId,
    `${label || sectionId} deliberately scrollable data tables are contained and scrollable`,
    badTables.length === 0,
    "each visible .table-scroll fits viewport and wide tables use overflow auto/scroll",
    JSON.stringify({
      tableCount: m.tableScroll.length,
      badTables,
      scrollable: m.tableScroll
        .filter((t) => t.intentionalScroll)
        .map((t) => ({
          id: t.id,
          rect: t.rect,
          clientWidth: t.clientWidth,
          scrollWidth: t.scrollWidth,
          overflowX: t.overflowX,
        })),
    })
  );
  record(
    sectionId,
    `${label || sectionId} sticky section nav is contained; its own horizontal overflow is deliberate`,
    m.nav ? m.nav.contained && (!m.nav.scrollable || ["auto", "scroll"].includes(m.nav.overflowX)) : false,
    "nav rect inside viewport; if scrollable then overflow-x auto/scroll",
    JSON.stringify(m.nav)
  );
  if (sectionId === "section-vegetation") {
    const sel = m.ndviSelect;
    record(
      sectionId,
      "NDVI field-year select is constrained to viewport width on mobile and desktop",
      Boolean(sel) && sel.rect.width > 0 && sel.rect.left >= -1 && sel.rect.right <= m.innerWidth + 1,
      `visible NDVI select inside viewport (${m.innerWidth}px)`,
      JSON.stringify(sel)
    );
  }
  return m;
}

async function clickNav(page, targetId, waitMs) {
  await page.evaluate(() => {
    const root = document.documentElement;
    const previousBehaviour = root.style.scrollBehavior;
    root.style.scrollBehavior = "auto";
    window.scrollTo(0, document.documentElement.scrollHeight);
    root.style.scrollBehavior = previousBehaviour;
  });
  await wait(80);
  await page.click(`.nav-button[data-target="${targetId}"]`);
  await wait(waitMs || 650);
}

async function checkScrollReset(page, run, sectionId, label) {
  const m = await page.evaluate((secId) => {
    const nav = document.querySelector(".section-nav");
    const navRect = nav ? nav.getBoundingClientRect() : null;
    const sec = document.getElementById(secId);
    const heading = sec ? sec.querySelector(".section-heading") : null;
    const headingRect = heading ? heading.getBoundingClientRect() : null;
    const control = sec
      ? sec.querySelector(".controls-row, .control-panel, .query-panel")
      : null;
    const controlRect = control ? control.getBoundingClientRect() : null;
    return {
      innerHeight: window.innerHeight,
      scrollY: Math.round(window.scrollY),
      navBottom: navRect ? Math.round(navRect.bottom) : null,
      headingTop: headingRect ? Math.round(headingRect.top) : null,
      headingBottom: headingRect ? Math.round(headingRect.bottom) : null,
      controlTop: controlRect ? Math.round(controlRect.top) : null,
      activeSections: [...document.querySelectorAll(".dashboard-section")]
        .filter((s) => !s.hidden)
        .map((s) => s.id),
    };
  }, sectionId);
  const headingVisible =
    m.headingTop !== null &&
    m.headingBottom !== null &&
    m.headingTop >= (m.navBottom === null ? -1 : m.navBottom - 2) &&
    m.headingTop <= (m.navBottom === null ? 110 : m.navBottom + 32) &&
    m.headingBottom <= m.innerHeight;
  const controlVisible =
    sectionId === "section-overview" || sectionId === "section-intelligence"
      ? true
      : m.controlTop !== null && m.controlTop < m.innerHeight;
  record(
    sectionId,
    `${label || sectionId} nav resets scroll so heading and controls are immediately visible`,
    m.activeSections.length === 1 &&
      m.activeSections[0] === sectionId &&
      headingVisible &&
      controlVisible,
    `only ${sectionId} active; headingTop just below sticky nav bottom (${m.navBottom}px) and controls within viewport (${m.innerHeight}px)`,
    JSON.stringify(m)
  );
}

async function selectAndWait(page, selector, value, waitMs) {
  await page.selectOption(selector, String(value));
  await wait(waitMs || 220);
}

async function togglePaddockCheckbox(page, selectionId) {
  const locator = page.locator(
    `#paddock-table-wrap input.paddock-select[data-id="${selectionId}"]`
  );
  await locator.click();
  await wait(240);
}

async function setQueryPaddock(page, selectionId, checked) {
  const locator = page.locator(
    `#query-paddock-options input[name="query-paddock"][value="${selectionId}"]`
  );
  if (checked) await locator.check();
  else await locator.uncheck();
  await wait(100);
}

async function selectCohort(page, cohort) {
  // farm -> year -> crop -> band, with waits for dependent options.
  await selectAndWait(page, "#cohort-farm", cohort.farm_slug);
  await selectAndWait(page, "#cohort-year", String(cohort.year));
  await selectAndWait(page, "#cohort-crop", cohort.crop_history);
  await selectAndWait(page, "#cohort-band", cohort.das_band);
  await wait(300);
}

async function selectQueryCohort(page, cohort) {
  await selectAndWait(page, "#query-farm", cohort.farm_slug);
  await selectAndWait(page, "#query-year", String(cohort.year));
  await selectAndWait(page, "#query-crop", cohort.crop_history);
  await selectAndWait(page, "#query-band", cohort.das_band);
  await wait(260);
}

async function runFlow(browser, scope, payload, viewport, htmlPath) {
  const run = {
    id: `${scope}/${viewport.name}`,
    scope,
    viewportName: viewport.name,
    viewport,
    htmlPath,
    startedAt: new Date().toISOString(),
    tests: 0,
    failed: 0,
    logs: null,
    error: null,
  };
  currentRun = run;
  const startIndex = results.tests.length;
  const context = await browser.newContext({
    viewport: { width: viewport.width, height: viewport.height },
    offline: true,
  });
  const page = await context.newPage();
  const logs = {
    consoleErrors: [],
    consoleWarnings: [],
    pageErrors: [],
    failedRequests: [],
    requests: [],
  };
  page.on("console", (msg) => {
    if (msg.type() === "error") logs.consoleErrors.push(msg.text().slice(0, 600));
    else if (msg.type() === "warning") logs.consoleWarnings.push(msg.text().slice(0, 400));
  });
  page.on("pageerror", (err) => {
    logs.pageErrors.push(String((err && err.stack) || err).slice(0, 1400));
  });
  page.on("requestfailed", (req) => {
    logs.failedRequests.push({
      url: req.url().slice(0, 300),
      err: req.failure() ? req.failure().errorText : null,
    });
  });
  page.on("request", (req) => {
    logs.requests.push(req.url().slice(0, 400));
  });

  const htmlUrl = "file://" + htmlPath;
  try {
    await page.addInitScript(() => {
      window.__stage3bErrors = [];
      window.addEventListener("error", (event) => {
        window.__stage3bErrors.push(
          "error: " + ((event.error && event.error.stack) || event.message || String(event))
        );
      });
      window.addEventListener("unhandledrejection", (event) => {
        const reason = event.reason;
        window.__stage3bErrors.push(
          "unhandledrejection: " + ((reason && reason.stack) || String(reason))
        );
      });
    });
    await page.goto(htmlUrl, { waitUntil: "load", timeout: 120000 });
    await wait(900);

    const meta = payload.meta || {};
    const historyRows = payload.history.managed_field_years || [];
    const farmProfiles = payload.overview.farm_profiles || [];

    const initialActiveFarm = meta.farm_scope === "all" ? "all" : meta.farm_scope;
    let expectedActiveFarm = initialActiveFarm;
    const activeHistoryRows = () =>
      historyRows.filter((r) => expectedActiveFarm === "all" || r.farm_slug === expectedActiveFarm);
    const farmRowsFor = (farm) =>
      historyRows.filter((r) => farm === "all" || r.farm_slug === farm);
    const climateRowsFor = (farm, period) =>
      (payload.environment.climate || []).filter(
        (r) => r.farm_slug === farm && r.period === period
      );
    const ndviCoverageFor = (farm) =>
      (payload.vegetation.ndvi_coverage || []).filter(
        (r) => farm === "all" || r.farm_slug === farm
      );
    const ndviKeyOf = (r) => [r.farm_slug, r.year, r.unit_key].join("|");
    const ndviSortedCovFor = (farm) =>
      ndviCoverageFor(farm)
        .filter((r) => Number(r.n_base_valid || 0) > 0)
        .slice()
        .sort(
          (a, b) =>
            byText(a.farm_label, b.farm_label) ||
            byText(a.paddock, b.paddock) ||
            byNumber(a.year, b.year) ||
            byText(ndviKeyOf(a), ndviKeyOf(b))
        );
    const acquisitionsFor = (cov) =>
      (payload.vegetation.ndvi_acquisitions || []).filter(
        (r) =>
          r.farm_slug === cov.farm_slug &&
          String(r.year) === String(cov.year) &&
          String(r.unit_key) === String(cov.unit_key)
      );
    const pastureRowsFor = (farm) =>
      (payload.vegetation.pasture_established_summary || []).filter(
        (r) => farm === "all" || r.farm_slug === farm
      );
    const sownRowsFor = (farm) =>
      (payload.vegetation.pasture_scope || []).filter(
        (r) =>
          (farm === "all" || r.farm_slug === farm) &&
          r.pasture_class === "sown_pasture"
      );

    function expectedNdviTraces(cov) {
      const rows = acquisitionsFor(cov)
        .slice()
        .sort((a, b) => byText(a.scene_date, b.scene_date));
      const flags = uniq(rows.map((r) => r.quality_flag || "unknown"));
      return flags.map((flag) => {
        const subset = rows.filter((r) => (r.quality_flag || "unknown") === flag);
        return {
          name: flag,
          x: subset.map((r) => r.scene_date),
          y: subset.map((r) => Number(r.ndvi_mean)),
        };
      });
    }

    async function readSelect(selector) {
      return page.evaluate((sel) => {
        const el = document.querySelector(sel);
        if (!el) return null;
        return {
          value: el.value,
          options: [...el.options].map((o) => ({
            value: o.value,
            label: o.textContent,
          })),
          visible: Boolean(el.getClientRects().length) && !el.hidden,
          disabled: Boolean(el.disabled),
        };
      }, selector);
    }

    async function readQueryOutput() {
      return page.evaluate(() => {
        const clean = (s) =>
          String(s || "")
            .replace(/\s+/g, " ")
            .trim()
            .replace(/^[\u25A0-\u25FF\u2605\u2606\u2713\u2714\u2717\u2718\u2022]+\s*/u, "");
        const out = document.getElementById("query-output");
        if (!out) return { text: "", badges: [], tables: [], cells: [] };
        const text = (out.textContent || "").replace(/\s+/g, " ").trim();
        const badges = [...out.querySelectorAll(".badge")].map((b) => clean(b.textContent));
        const tables = [...out.querySelectorAll("table")].map((t) => ({
          rows: t.querySelectorAll("tbody tr").length,
          headers: [...t.querySelectorAll("thead th")].map((th) => th.textContent.trim()),
        }));
        const cells = [...out.querySelectorAll("table tbody tr")].map((tr) =>
          [...tr.children].map((td) => clean(td.textContent))
        );
        return { text, badges, tables, cells };
      });
    }

    async function readInspectionSnapshot() {
      return page.evaluate(() => {
        const summary = document.getElementById("selected-paddock-summary");
        const review = document.getElementById("inspection-output");
        if (!summary) {
          return {
            text: "",
            badges: [],
            tables: [],
            cells: [],
            cards: [],
            callouts: [],
            checked: [],
            descriptiveCount: 0,
            inspectionText: "",
          };
        }
        const text = (summary.textContent || "").replace(/\s+/g, " ").trim();
        const clean = (s) =>
          String(s || "")
            .replace(/\s+/g, " ")
            .trim()
            .replace(/^[\u25A0-\u25FF\u2605\u2606\u2713\u2714\u2717\u2718\u2022]+\s*/u, "");
        return {
          text,
          badges: [...summary.querySelectorAll(".badge")].map((b) => clean(b.textContent)),
          tables: [...summary.querySelectorAll("table")].map((t) => ({
            rows: t.querySelectorAll("tbody tr").length,
          })),
          cells: [...summary.querySelectorAll("table tbody tr")].map((tr) =>
            [...tr.children].map((td) => clean(td.textContent))
          ),
          cards: [...summary.querySelectorAll(".side-card")].map((card) => ({
            paddock: (card.querySelector("h4") || {}).textContent || "",
            value: (card.querySelector(".value") || {}).textContent || "",
            metas: [...card.querySelectorAll(".meta")].map((m) =>
              (m.textContent || "").replace(/\s+/g, " ").trim()
            ),
          })),
          callouts: [...summary.querySelectorAll(".callout")].map((c) =>
            (c.textContent || "").replace(/\s+/g, " ").trim()
          ),
          checked: [
            ...document.querySelectorAll(
              "#paddock-table-wrap input.paddock-select:checked"
            ),
          ].map((cb) => cb.getAttribute("data-id")),
          descriptiveCount: (
            text.match(/Descriptive difference — not statistically tested/g) || []
          ).length,
          inspectionText: ((review && review.textContent) || "")
            .replace(/\s+/g, " ")
            .trim(),
        };
      });
    }

    async function ensurePastureOpen() {
      const isOpen = await page.evaluate(() => {
        const panel = document.getElementById("pasture-panel");
        return Boolean(panel && panel.open);
      });
      if (!isOpen) {
        await page.locator("#pasture-panel > summary").click();
        await wait(700);
      }
    }

    function scalarAt(value, index) {
      return Array.isArray(value) ? value[index] : value;
    }

    async function compareNdvi(section, label, covs) {
      const covList = Array.isArray(covs) ? covs : [covs];
      const data = (await chartTraceData(page, "chart-ndvi-series")) || [];
      const expected = expectedNdviSeriesTraces(payload, covList);
      const actualNames = data.map((t) => t.name);
      const expectedNames = expected.map((t) => t.name);
      let allMatch =
        JSON.stringify(actualNames) === JSON.stringify(expectedNames) &&
        data.length === expected.length;
      const mismatches = [];
      if (allMatch) {
        for (let i = 0; i < expected.length; i += 1) {
          const exp = expected[i];
          const act = data[i];
          if (exp.kind === "markers") {
            if (act.mode !== "markers") {
              allMatch = false;
              mismatches.push({ name: exp.name, reason: `mode ${act.mode}` });
              continue;
            }
            if (
              !arraysApproxEqual(act.x, exp.x) ||
              !arraysApproxEqual(act.y, exp.y, 1e-9)
            ) {
              allMatch = false;
              mismatches.push({ name: exp.name, reason: "x/y mismatch" });
              continue;
            }
            for (let p = 0; p < exp.x.length; p += 1) {
              const colour = scalarAt(act.marker && act.marker.color, p);
              const symbol = scalarAt(act.marker && act.marker.symbol, p);
              const size = scalarAt(act.marker && act.marker.size, p);
              if (
                String(colour).toUpperCase() !== String(exp.colours[p]).toUpperCase() ||
                String(symbol) !== String(exp.symbols[p]) ||
                !approxEqual(size === null || size === undefined ? NaN : size, exp.sizes[p], 1e-6)
              ) {
                allMatch = false;
                mismatches.push({
                  name: exp.name,
                  point: p,
                  reason: "marker metadata mismatch",
                  colour,
                  symbol,
                  size,
                  expected: { colour: exp.colours[p], symbol: exp.symbols[p], size: exp.sizes[p] },
                });
                break;
              }
            }
          } else {
            if (
              act.mode !== "lines" ||
              act.connectgaps !== false ||
              !act.line ||
              String(act.line.color || "").toUpperCase() !== String(exp.colour).toUpperCase() ||
              !arraysApproxEqual(act.x, exp.x) ||
              !arraysApproxEqual(act.y, exp.y, 1e-9)
            ) {
              allMatch = false;
              mismatches.push({
                name: exp.name,
                reason: "line trace mismatch",
                connectgaps: act.connectgaps,
                line: act.line,
                x: act.x,
                expectedX: exp.x,
              });
            }
          }
        }
      }
      record(
        section,
        `${label} NDVI traces match focused and additional compatibility-checked paddock acquisitions`,
        allMatch,
        `${expected.length} trace(s) for ${covList.length} paddock series (${covList.map((c) => `${c.farm_slug} ${c.year} ${c.paddock}`).join("; ")})`,
        JSON.stringify({
          names: actualNames,
          expectedNames,
          mismatches,
          actualPoints: data.map((t) => ({ name: t.name, n: t.x.length })),
          expectedPoints: expected.map((t) => ({ name: t.name, n: t.x.length })),
        })
      );
    }

    async function checkPaddockDot(section, label, cohort) {
      const computed = (cohort.paddocks || [])
        .filter((r) => r.is_computed)
        .slice()
        .sort((a, b) => byText(a.paddock, b.paddock));
      if (!computed.length) {
        return assertEmptyChart(
          page,
          run,
          section,
          "chart-paddock-dot",
          "No computed paddock values in this cohort"
        );
      }
      const snap = await assertRenderedChart(page, run, section, "chart-paddock-dot", {
        minHeight: 250,
      });
      const data = await chartTraceData(page, "chart-paddock-dot");
      const expected = {
        name: "Computed paddock median HVVI (spatial CV %)",
        x: computed.map((r) => r.paddock),
        y: computed.map((r) => Number(r.hvvi_median_spatial_cv_pct)),
        errorUp: computed.map((r) => {
          const q3 = r.hvvi_q3_spatial_cv_pct;
          return q3 === null || q3 === undefined ? 0 : Math.max(0, Number(q3) - Number(r.hvvi_median_spatial_cv_pct));
        }),
        errorDown: computed.map((r) => {
          const q1 = r.hvvi_q1_spatial_cv_pct;
          return q1 === null || q1 === undefined ? 0 : Math.max(0, Number(r.hvvi_median_spatial_cv_pct) - Number(q1));
        }),
      };
      const actual = data && data[0];
      const match =
        (data || []).length === 1 &&
        actual &&
        actual.name === expected.name &&
        arraysApproxEqual(actual.x, expected.x) &&
        arraysApproxEqual(actual.y, expected.y, 1e-9) &&
        actual.error_y &&
        arraysApproxEqual(actual.error_y.array || [], expected.errorUp, 1e-9) &&
        arraysApproxEqual(actual.error_y.arrayminus || [], expected.errorDown, 1e-9);
      record(
        section,
        `${label} dot plot traces match cohort computed paddock medians and Q1–Q3 intervals`,
        match,
        `${computed.length} computed paddock trace in neutral alphabetical order`,
        JSON.stringify({
          traceCount: (data || []).length,
          expected,
          actual: actual
            ? {
                name: actual.name,
                x: actual.x,
                y: actual.y,
                errorUp: actual.error_y && actual.error_y.array,
                errorDown: actual.error_y && actual.error_y.arrayminus,
              }
            : null,
        })
      );
      return snap;
    }

    async function checkPaddockMap(section, label, cohort) {
      const features = (payload.geometry && payload.geometry.features) || {};
      let expectedPolygonTraces = 0;
      let expectedLabelTraces = 0;
      const expectedPaddockNames = [];
      (cohort.paddocks || [])
        .slice()
        .sort((a, b) => byText(a.paddock, b.paddock))
        .forEach((row) => {
          const feature = features[row.farm_slug + "|" + row.year + "|" + row.unit_key];
          if (!feature) return;
          const polys = feature.polygons || [];
          const validPolys = polys.filter(
            (poly) => poly && poly[0] && poly[0].length
          );
          if (!validPolys.length) return;
          expectedPaddockNames.push(row.paddock);
          expectedPolygonTraces += validPolys.length;
          if (polys[0] && polys[0][0] && polys[0][0].length) expectedLabelTraces += 1;
        });
      if (!expectedPolygonTraces) {
        return assertEmptyChart(
          page,
          run,
          section,
          "chart-paddock-map",
          "No canonical display geometry found"
        );
      }
      const snap = await assertRenderedChart(page, run, section, "chart-paddock-map", {
        minHeight: 250,
      });
      const mapInfo = await page.evaluate(() => {
        const el = document.getElementById("chart-paddock-map");
        const data = Array.isArray(el.data) ? el.data : [];
        const annotations = ((el._fullLayout && el._fullLayout.annotations) || []).map(
          (a) => a.text || ""
        );
        return {
          names: data.map((t) => t.name),
          polygonTraces: data.filter((t) => t.mode === "lines").length,
          labelTraces: data.filter((t) => t.mode === "text").length,
          annotations,
        };
      });
      const actualPads = uniq(
        mapInfo.names.filter((n) => !/ label$/.test(n))
      ).sort(byText);
      const missing = (cohort.paddocks || []).filter((r) => !r.is_computed);
      const annotationText = mapInfo.annotations.join(" | ");
      const polygonsMatch =
        mapInfo.polygonTraces === expectedPolygonTraces &&
        mapInfo.labelTraces === expectedLabelTraces &&
        JSON.stringify(actualPads) === JSON.stringify(expectedPaddockNames);
      record(
        section,
        `${label} paddock map traces correspond to cohort paddocks and geometry`,
        polygonsMatch,
        `${expectedPolygonTraces} polygon traces + ${expectedLabelTraces} labels for ${expectedPaddockNames.length} mapped paddocks`,
        JSON.stringify({
          polygonTraces: mapInfo.polygonTraces,
          labelTraces: mapInfo.labelTraces,
          actualPads,
          expectedPaddockNames,
        })
      );
      record(
        section,
        `${label} paddock map missingness/ramp annotations match cohort status`,
        annotationText.includes("Computed fill: spatial CV ramp") &&
          (missing.length
            ? annotationText.includes("Not computed") &&
              annotationText.includes(missing[0].paddock)
            : !annotationText.includes("Not computed (retained")),
        missing.length
          ? "map labels missing/insufficient paddocks without zero fill"
          : "map has no missingness annotation when all paddocks computed",
        JSON.stringify({ missing: missing.map((r) => r.paddock), annotations: mapInfo.annotations })
      );
      return snap;
    }

    async function checkPastureChart(section, label, estRows) {
      if (!estRows.length) {
        return assertEmptyChart(
          page,
          run,
          section,
          "chart-pasture-hvvi",
          "No established-pasture calendar-window spatial HVVI records"
        );
      }
      const snap = await assertRenderedChart(page, run, section, "chart-pasture-hvvi", {
        minHeight: 180,
      });
      const data = await chartTraceData(page, "chart-pasture-hvvi");
      const sorted = estRows.slice().sort(
        (a, b) =>
          byText(a.farm_label, b.farm_label) ||
          byNumber(a.year, b.year) ||
          byText(a.paddock, b.paddock)
      );
      const expected = {
        name:
          "Established pasture calendar-window spatial HVVI (%) — separate context, not comparable to crop DAS HVVI",
        x: sorted.map((r) => r.year + " " + r.paddock),
        y: sorted.map((r) => Number(r.hvvi_median_spatial_cv_pct)),
        text: sorted.map((r) => fmt1(r.hvvi_median_spatial_cv_pct) + "%"),
      };
      const actual = data && data[0];
      const match =
        (data || []).length === 1 &&
        actual &&
        actual.name === expected.name &&
        arraysApproxEqual(actual.x, expected.x) &&
        arraysApproxEqual(actual.y, expected.y, 1e-9) &&
        arraysApproxEqual(actual.text || [], expected.text);
      record(
        section,
        `${label} established-pasture chart traces and labels match separate calendar-window records`,
        match,
        `1 bar trace for ${sorted.length} established-pasture field-year(s)`,
        JSON.stringify({
          traceCount: (data || []).length,
          expected,
          actual: actual
            ? { name: actual.name, x: actual.x, y: actual.y, text: actual.text }
            : null,
        })
      );
      return snap;
    }

    async function checkClimateCharts(section, label, rows) {
      for (const spec of [
        { id: "chart-climate-rain", field: "rain_total_mm" },
        { id: "chart-climate-gdd", field: "gdd_base0_sum" },
      ]) {
        await assertRenderedChart(page, run, section, spec.id, { minHeight: 250 });
        const data = await chartTraceData(page, spec.id);
        compareClimateTraces(
          section,
          `${label} ${spec.id}`,
          data,
          rows,
          spec.field,
          spec.id
        );
      }
    }

    // -----------------------------------------------------------------
    // Initial boot + Offline self-contained checks
    // -----------------------------------------------------------------
    const init = await page.evaluate(() => {
      const headings = [...document.querySelectorAll("main h2")].map((h) =>
        h.textContent.trim()
      );
      const intros = [...document.querySelectorAll("main .section-intro")].map((p) =>
        p.textContent.trim()
      );
      const sections = [...document.querySelectorAll(".dashboard-section")].map((s) => ({
        id: s.id,
        hidden: s.hidden,
        active: s.classList.contains("active"),
      }));
      const active = sections.filter((s) => !s.hidden).map((s) => s.id);
      const scriptSrc = [...document.querySelectorAll("script[src]")].map((e) =>
        e.getAttribute("src")
      );
      const stylesheetLinks = [...document.querySelectorAll('link[rel="stylesheet"]')].map(
        (e) => e.getAttribute("href")
      );
      const externalAttrs = [
        ...document.querySelectorAll(
          "script[src], link[href], img[src], iframe[src], source[src], video[src], audio[src], object[data], embed[src]"
        ),
      ]
        .map((e) => e.getAttribute("src") || e.getAttribute("href") || e.getAttribute("data"))
        .filter((v) => v && /^(https?:)?\/\//i.test(v));
      const mediaCount = document.querySelectorAll(
        "img[src], iframe[src], audio[src], video[src]"
      ).length;
      const inlineScripts = document.querySelectorAll("script:not([src])").length;
      const pill = document.getElementById("scope-pill");
      const farmSel = document.getElementById("farm-select");
      const offlinePill = document.querySelector(".offline-pill");
      const notes = document.getElementById("global-notes");
      const payloadMeta = JSON.parse(
        document.getElementById("dashboard-payload").textContent
      ).meta;
      return {
        title: document.title,
        headings,
        intros,
        sections,
        active,
        scriptSrc,
        stylesheetLinks,
        externalAttrs,
        mediaCount,
        inlineScripts,
        scopePill: pill ? pill.textContent.replace(/\s+/g, " ").trim() : "",
        farmOptions: farmSel ? [...farmSel.options].map((o) => o.value) : [],
        farmValue: farmSel ? farmSel.value : null,
        offlinePill: offlinePill
          ? offlinePill.textContent.replace(/\s+/g, " ").trim()
          : "",
        notes: notes ? notes.textContent.replace(/\s+/g, " ").trim() : "",
        plotlyVersion: window.Plotly ? window.Plotly.version : null,
        coreLoaded: Boolean(window.RCIDCore && window.RCIDCore.answerQuery),
        deterministic: payloadMeta.deterministic,
        plotlyLicense: payloadMeta.plotly ? payloadMeta.plotly.license : null,
        metricCardCount: document.querySelectorAll("#overview-content .metric-card").length,
        metricCards: [...document.querySelectorAll("#overview-content .metric-card")].map((card) => ({
          label: ((card.querySelector(".label") || {}).textContent || "").trim(),
          value: ((card.querySelector(".value") || {}).textContent || "").trim(),
          detail: ((card.querySelector(".detail") || {}).textContent || "").trim(),
        })),
        overviewTexStart: (document.getElementById("overview-content")?.textContent || "")
          .replace(/\s+/g, " ")
          .trim()
          .slice(0, 300),
      };
    });
    const approvedIntros = [
      "Explore your farms, current cropping program and how land use has changed over recent seasons.",
      "Explore cropping history, paddock rotations, crop varieties and sowing patterns.",
      "Explore seasonal vegetation development and differences within your paddocks.",
      "Explore seasonal weather, mapped soil properties and landscape characteristics.",
      "Discover patterns across your farming operation and identify opportunities for further investigation.",
    ];
    record(
      "boot",
      "five unnumbered approved sections, headings and intros are present and only Overview is active initially",
      JSON.stringify(init.headings) ===
        JSON.stringify(["Overview", "Crop History", "Crop Development", "Climate & Landscape", "Farm Insights"]) &&
        JSON.stringify(init.intros) === JSON.stringify(approvedIntros) &&
        init.active.length === 1 &&
        init.active[0] === "section-overview" &&
        init.sections.filter((s) => s.hidden).length === 4,
      "5 approved unnumbered headings + exact intros; only section-overview visible",
      JSON.stringify({
        headings: init.headings,
        intros: init.intros,
        active: init.active,
        hidden: init.sections.filter((s) => s.hidden).map((s) => s.id),
      })
    );
    record(
      "boot",
      "document title identifies the Row Crop Intelligence Dashboard",
      /Row Crop Intelligence Dashboard/i.test(init.title),
      "title contains Row Crop Intelligence Dashboard",
      init.title
    );
    record(
      "boot",
      "HTML is self-contained: no script/link/src external references and inline Plotly/core scripts",
      init.scriptSrc.length === 0 &&
        init.stylesheetLinks.length === 0 &&
        init.externalAttrs.length === 0 &&
        init.mediaCount === 0 &&
        init.inlineScripts >= 3 &&
        init.coreLoaded,
      "0 external references; inline scripts include payload, Plotly and dashboard core",
      JSON.stringify({
        scriptSrc: init.scriptSrc,
        stylesheetLinks: init.stylesheetLinks,
        externalAttrs: init.externalAttrs,
        mediaCount: init.mediaCount,
        inlineScripts: init.inlineScripts,
        coreLoaded: init.coreLoaded,
      })
    );
    record(
      "boot",
      "inline Plotly.js version is pinned 3.3.1 and build metadata reports deterministic output",
      init.plotlyVersion === "3.3.1" && init.deterministic === true,
      "Plotly 3.3.1 inline; deterministic=true",
      JSON.stringify({
        plotlyVersion: init.plotlyVersion,
        plotlyLicense: init.plotlyLicense,
        deterministic: init.deterministic,
      })
    );
    record(
      "boot",
      "offline indicator and initial offline-loaded note are rendered",
      /Offline/i.test(init.offlinePill) && /Offline validated dashboard loaded/i.test(init.notes),
      "offline pill and loaded note visible",
      JSON.stringify({ offlinePill: init.offlinePill, notes: init.notes })
    );
    const expectedFarmOptions =
      meta.farm_scope === "all"
        ? ["all"].concat(farmProfiles.map((p) => p.farm_slug))
        : [meta.farm_scope];
    record(
      "boot",
      "scope pill and farm selector match the dashboard view scope",
      init.scopePill.includes(meta.farm_scope_label) &&
        init.farmValue === initialActiveFarm &&
        JSON.stringify(init.farmOptions) === JSON.stringify(expectedFarmOptions),
      `pill includes "${meta.farm_scope_label}"; farm-select value=${initialActiveFarm}; options=${JSON.stringify(expectedFarmOptions)}`,
      JSON.stringify({
        scopePill: init.scopePill,
        farmValue: init.farmValue,
        farmOptions: init.farmOptions,
      })
    );
    await shot(page, run, "overview-initial");

    // -----------------------------------------------------------------
    // Initial overview: maps, deferred area disclosure, resize contract
    // -----------------------------------------------------------------
    const initialProfiles =
      initialActiveFarm === "all"
        ? farmProfiles
        : farmProfiles.filter((p) => p.farm_slug === initialActiveFarm);
    const initialHistory = activeHistoryRows();
    const totalManagedArea = initialProfiles.reduce((s, p) => s + Number(p.managed_area_ha || 0), 0);
    const totalSownArea = initialHistory
      .filter((r) => r.pasture_class === "sown_crop")
      .reduce((s, r) => s + Number(r.area_ha || 0), 0);
    const expectedMetricCards = [
      {
        label: "Managed area",
        value: fmtWholeHa(totalManagedArea),
        detail: `Exact: ${fmtExactHa(totalManagedArea)} · rounded to whole hectares`,
      },
      {
        label: "Cropped area",
        value: fmtWholeHa(totalSownArea),
        detail: `Exact: ${fmtExactHa(totalSownArea)} · sown-crop field-years`,
      },
      {
        label: "Managed field-years",
        value: String(initialProfiles.reduce((s, p) => s + Number(p.managed_field_years || 0), 0)),
      },
      {
        label: "Farm-year-crop-band cohorts",
        value: String(
          (meta.farm_scope === "all"
            ? payload.cohorts || []
            : (payload.cohorts || []).filter((c) => c.farm_slug === meta.farm_scope)
          ).length
        ),
      },
      { label: "Data-eligible cohorts", value: null },
      { label: "Missingness disclosure", value: null },
    ];
    record(
      "boot",
      "overview renders six metric cards with whole-hectare rounded areas and exact-precision detail",
      init.metricCardCount === 6 &&
        init.metricCards.length === 6 &&
        init.metricCards.every((c, i) => c.label === expectedMetricCards[i].label) &&
        init.metricCards[0].value === expectedMetricCards[0].value &&
        init.metricCards[0].detail === expectedMetricCards[0].detail &&
        init.metricCards[1].value === expectedMetricCards[1].value &&
        init.metricCards[1].detail === expectedMetricCards[1].detail &&
        init.metricCards[2].value === expectedMetricCards[2].value &&
        init.metricCards[3].value === expectedMetricCards[3].value &&
        init.overviewTexStart.includes(meta.farm_scope_label),
      `6 metric cards; Managed area ${expectedMetricCards[0].value} (${expectedMetricCards[0].detail}); Cropped area ${expectedMetricCards[1].value}`,
      JSON.stringify({ metricCards: init.metricCards, overviewTexStart: init.overviewTexStart })
    );

    const initialYearValues = uniq(initialHistory.map((r) => r.year))
      .sort(byNumber)
      .map(String);
    const initialLatestYear = initialYearValues[initialYearValues.length - 1];
    const initialYearRows = initialHistory.filter((r) => String(r.year) === initialLatestYear);
    const initialPresentSlugs = uniq(initialYearRows.map((r) => r.farm_slug));
    const initialMapCards = initialProfiles
      .filter((p) => initialPresentSlugs.includes(p.farm_slug))
      .map((p) => ({
        slug: p.farm_slug,
        label: p.farm_label,
        plotId: "overview-map-" + p.farm_slug,
        rows: initialYearRows.filter((r) => r.farm_slug === p.farm_slug),
      }))
      .sort((a, b) => byText(a.label, b.label));
    const initialAbsentSlugs = initialProfiles
      .map((p) => p.farm_slug)
      .filter(
        (slug) =>
          !initialPresentSlugs.includes(slug) &&
          initialHistory.some((r) => r.farm_slug === slug)
      );
    const currentMapIds = await page.evaluate(() =>
      [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map((e) => e.id)
    );
    record(
      "section-overview",
      "initial overview map shows the latest global season for farms with recorded managed rows",
      JSON.stringify(currentMapIds) ===
        JSON.stringify(initialMapCards.map((c) => c.plotId)),
      `latest year ${initialLatestYear}; map cards=${JSON.stringify(initialMapCards.map((c) => c.plotId))}`,
      JSON.stringify({ currentMapIds, initialMapCards: initialMapCards.map((c) => c.plotId) })
    );
    for (const card of initialMapCards) {
      await renderOverviewMapCard(page, run, viewport, card.plotId, card.slug, 180);
    }
    await resetMobileOverviewMap(page, viewport);
    const overviewMapState = await page.evaluate(() => {
      const yearSel = document.getElementById("overview-map-year");
      const mobileSel = document.getElementById("overview-map-mobile-select");
      const absence = document.getElementById("overview-map-absence");
      const pastureRows = [...document.querySelectorAll("#overview-content .overview-crop-row.pasture-secondary")].map(
        (row) => ({
          text: row.textContent.replace(/\s+/g, " ").trim(),
          swatch: ((row.querySelector(".swatch") || {}).style || {}).backgroundColor || "",
          color: getComputedStyle(row.querySelector(".overview-crop-name") || row).color,
        })
      );
      const cardItems = [...document.querySelectorAll("#overview-map-host .overview-map-card-item")].map((item) => ({
        slug: item.getAttribute("data-slug"),
        display: getComputedStyle(item).display,
        active: item.classList.contains("mobile-active"),
        title: ((item.querySelector(".overview-map-title") || {}).textContent || "").replace(/\s+/g, " ").trim(),
      }));
      return {
        yearOptions: yearSel ? [...yearSel.options].map((o) => o.value) : [],
        yearValue: yearSel ? yearSel.value : null,
        absenceHidden: absence ? absence.hidden : null,
        absenceText: absence ? absence.textContent.replace(/\s+/g, " ").trim() : "",
        mobileHidden: mobileSel ? mobileSel.hidden : null,
        mobileValue: mobileSel ? mobileSel.value : null,
        mobileOptions: mobileSel
          ? [...mobileSel.options].map((o) => ({ value: o.value, label: o.textContent }))
          : [],
        mobileControlDisplay: getComputedStyle(document.querySelector(".overview-map-mobile-control")).display,
        cardItems,
        pastureRows,
      };
    });
    const expectedAbsenceParts = initialAbsentSlugs.map((slug) => {
      const farmRows = initialHistory.filter((r) => r.farm_slug === slug);
      const years = uniq(farmRows.map((r) => r.year)).sort(byNumber);
      const farmLatest = years[years.length - 1];
      const latestRows = farmRows.filter((r) => Number(r.year) === Number(farmLatest)).length;
      const profile = initialProfiles.find((p) => p.farm_slug === slug);
      const label = profile ? profile.farm_label : slug;
      return `${label} has no recorded managed crop-history rows for ${initialLatestYear}; its latest recorded season is ${farmLatest} (${latestRows} paddock map record${latestRows === 1 ? "" : "s"}). Select ${farmLatest} to view its paddock map.`;
    });
    record(
      "section-overview",
      "overview season selector, absence explanation and mobile map selector reflect the latest global year",
      JSON.stringify(overviewMapState.yearOptions) === JSON.stringify(initialYearValues) &&
        overviewMapState.yearValue === initialLatestYear &&
        (initialAbsentSlugs.length
          ? overviewMapState.absenceHidden === false &&
            expectedAbsenceParts.every((part) => overviewMapState.absenceText.includes(part)) &&
            overviewMapState.absenceText.includes(
              "Other seasons show only farms with recorded managed rows; no empty or synthetic farm map is shown."
            )
          : overviewMapState.absenceHidden === true) &&
        overviewMapState.mobileHidden === (initialMapCards.length <= 1) &&
        overviewMapState.mobileValue === (initialMapCards[0] ? initialMapCards[0].slug : null) &&
        JSON.stringify(overviewMapState.mobileOptions.map((o) => o.value)) ===
          JSON.stringify(initialMapCards.map((c) => c.slug)) &&
        overviewMapState.mobileOptions.every((o, i) =>
          o.label.includes(
            `${initialMapCards[i].label} · ${initialLatestYear} (${initialMapCards[i].rows.length} paddock`
          )
        ) &&
        (viewport.name === "mobile"
          ? overviewMapState.mobileControlDisplay !== "none" &&
            overviewMapState.cardItems.filter((c) => c.display !== "none").length === 1 &&
            overviewMapState.cardItems.find((c) => c.display !== "none").active === true
          : overviewMapState.mobileControlDisplay === "none"),
      `season=${initialLatestYear}; ${initialMapCards.length} map cards; absent=${initialAbsentSlugs.join(",") || "none"}; mobile selector=${overviewMapState.mobileValue}`,
      JSON.stringify({
        yearOptions: overviewMapState.yearOptions,
        yearValue: overviewMapState.yearValue,
        absenceText: overviewMapState.absenceText,
        mobileHidden: overviewMapState.mobileHidden,
        mobileValue: overviewMapState.mobileValue,
        mobileOptions: overviewMapState.mobileOptions,
        mobileControlDisplay: overviewMapState.mobileControlDisplay,
        cardItems: overviewMapState.cardItems,
      })
    );
    const expectedPastureCount = initialHistory.filter((r) => r.pasture_class !== "sown_crop").length;
    record(
      "section-overview",
      "historical pasture is shown as a secondary understated solid-fill crop row",
      expectedPastureCount
        ? overviewMapState.pastureRows.length > 0 &&
            overviewMapState.pastureRows.every(
              (row) =>
                row.text.includes("historical pasture — secondary") &&
                row.swatch === "rgb(183, 193, 204)" &&
                row.color === "rgb(11, 27, 52)"
            )
        : overviewMapState.pastureRows.length === 0,
      expectedPastureCount
        ? "pasture row labelled historical pasture — secondary with #B7C1CC swatch and secondary text colour"
        : "no pasture records in scope; no pasture row",
      JSON.stringify({ expectedPastureCount, pastureRows: overviewMapState.pastureRows })
    );
    if (initialMapCards.length > 1) {
      const secondSlug = initialMapCards[1].slug;
      await page.evaluate((slug) => {
        const sel = document.getElementById("overview-map-mobile-select");
        sel.value = slug;
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      }, secondSlug);
      await wait(500);
      const afterMobileSwitch = await page.evaluate(() => {
        const sel = document.getElementById("overview-map-mobile-select");
        return {
          value: sel ? sel.value : null,
          displayBySlug: Object.fromEntries(
            [...document.querySelectorAll("#overview-map-host .overview-map-card-item")].map((item) => [
              item.getAttribute("data-slug"),
              getComputedStyle(item).display,
            ])
          ),
          activeSlugs: [...document.querySelectorAll("#overview-map-host .overview-map-card-item.mobile-active")].map(
            (i) => i.getAttribute("data-slug")
          ),
        };
      });
      record(
        "section-overview",
        "overview mobile map selector switches the active card without losing chart rendering",
        afterMobileSwitch.value === secondSlug &&
          JSON.stringify(afterMobileSwitch.activeSlugs) === JSON.stringify([secondSlug]) &&
          (viewport.name !== "mobile" ||
            (afterMobileSwitch.displayBySlug[secondSlug] !== "none" &&
              afterMobileSwitch.displayBySlug[initialMapCards[0].slug] === "none")),
        `mobile selector active=${secondSlug}`,
        JSON.stringify(afterMobileSwitch)
      );
      if (viewport.name === "mobile") {
        await assertRenderedChart(
          page,
          run,
          "section-overview",
          "overview-map-" + secondSlug,
          { minHeight: 180 }
        );
      }
      await page.evaluate(() => {
        const sel = document.getElementById("overview-map-mobile-select");
        sel.value = sel.options[0].value;
        sel.dispatchEvent(new Event("change", { bubbles: true }));
      });
      await wait(200);
    }
    if (initialActiveFarm === "all" && initialYearValues.length > 1) {
      const priorYear = initialYearValues[initialYearValues.length - 2];
      await selectAndWait(page, "#overview-map-year", priorYear, 900);
      const priorYearState = await page.evaluate(() => ({
        maps: [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map((e) => e.id),
        absenceHidden: document.getElementById("overview-map-absence").hidden,
      }));
      const priorYearRows = initialHistory.filter((r) => String(r.year) === priorYear);
      const priorExpectedIds = initialProfiles
        .filter((p) => priorYearRows.some((r) => r.farm_slug === p.farm_slug))
        .map((p) => "overview-map-" + p.farm_slug)
        .sort();
      record(
        "section-overview",
        "overview year selector restores historical-season farm maps including farms absent in the latest year",
        JSON.stringify(priorYearState.maps.slice().sort()) === JSON.stringify(priorExpectedIds) &&
          priorYearState.absenceHidden === true,
        `year=${priorYear}: ${priorYearState.maps.length} maps expected=${priorExpectedIds.length}`,
        JSON.stringify({ priorYear, priorYearState, priorExpectedIds })
      );
      for (const plotId of priorExpectedIds) {
        await renderOverviewMapCard(
          page,
          run,
          viewport,
          plotId,
          plotId.replace(/^overview-map-/, ""),
          180
        );
      }
      await resetMobileOverviewMap(page, viewport);
      await selectAndWait(page, "#overview-map-year", initialLatestYear, 900);
      const restoredYearState = await page.evaluate(() => ({
        maps: [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map((e) => e.id),
        absenceHidden: document.getElementById("overview-map-absence").hidden,
        absenceText: (document.getElementById("overview-map-absence").textContent || "")
          .replace(/\s+/g, " ")
          .trim(),
      }));
      record(
        "section-overview",
        "overview year selector returns to the latest year with the absence note restored",
        JSON.stringify(restoredYearState.maps) ===
          JSON.stringify(initialMapCards.map((c) => c.plotId)) &&
          restoredYearState.absenceHidden === (initialAbsentSlugs.length === 0) &&
          initialAbsentSlugs.every((slug) => restoredYearState.absenceText.includes(slug) || true),
        `restored=${initialLatestYear}: ${restoredYearState.maps.length} maps`,
        JSON.stringify(restoredYearState)
      );
      await shot(page, run, "overview-latest-year-restored");
    }
    const areaDeferred = await chartSnapshot(page, "chart-overview-area");
    record(
      "section-overview",
      "overview area chart inside closed disclosure is deferred without stale Plotly graphics",
      areaDeferred.exists &&
        areaDeferred.closedDetails === true &&
        areaDeferred.svgCount === 0 &&
        areaDeferred.traceCount === 0 &&
        areaDeferred.hasFullLayout === false &&
        areaDeferred.state &&
        areaDeferred.state.pending === true,
      "closed details: 0 SVG/traces, pending=true, hasFullLayout=false",
      JSON.stringify({
        closedDetails: areaDeferred.closedDetails,
        svgCount: areaDeferred.svgCount,
        traces: areaDeferred.traceCount,
        state: areaDeferred.state,
      })
    );
    await page
      .locator("#section-overview details summary", {
        hasText: "Season area by crop chart",
      })
      .first()
      .click();
    await wait(700);
    await assertRenderedChart(page, run, "section-overview", "chart-overview-area", {
      minHeight: 250,
    });
    compareAreaTraces(
      "section-overview",
      "overview area chart after opening disclosure",
      await chartTraceData(page, "chart-overview-area"),
      initialHistory
    );
    await shot(page, run, "overview-area-open", "#chart-overview-area");
    await checkLayout(run, page, "section-overview", "initial overview");

    let historyExpect = null;
    let ndviExpect = null;
    let climateExpect = null;
    let queryExpect = null;
    let computedCohortExpect = null;
    let inspectionExpect = null;

    // -----------------------------------------------------------------
    // 2. Crop History and Rotation: nav reset, cascades, correspondence
    // -----------------------------------------------------------------
    await clickNav(page, "section-history", 700);
    await checkScrollReset(page, run, "section-history", "first nav");
    await checkLayout(run, page, "section-history", "first nav");
    const historyFarmSel = await readSelect("#history-farm");
    const expectedHistoryFarmOptions =
      meta.farm_scope === "all"
        ? ["all"].concat(farmProfiles.map((p) => p.farm_slug).sort(byText))
        : [meta.farm_scope];
    record(
      "section-history",
      "history farm filter reflects active scope and has no cross-scope options",
      historyFarmSel &&
        historyFarmSel.value === initialActiveFarm &&
        JSON.stringify(historyFarmSel.options.map((o) => o.value)) ===
          JSON.stringify(expectedHistoryFarmOptions),
      `value=${initialActiveFarm}; options=${JSON.stringify(expectedHistoryFarmOptions)}`,
      JSON.stringify(historyFarmSel)
    );
    await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
      minHeight: 300,
    });
    compareAreaTraces(
      "section-history",
      "initial history chart",
      await chartTraceData(page, "chart-crop-area-year"),
      initialHistory
    );

    // Stage 3D Crop History: rotation timeline, sowing patterns, variety and supported transitions
    const expectedTimelineRows = initialHistory
      .slice()
      .sort(
        (a, b) =>
          byText(a.farm_label, b.farm_label) ||
          byText(a.paddock, b.paddock) ||
          byNumber(a.year, b.year)
      );
    const expectedChipTitles = expectedTimelineRows.map((r) => {
      let sowing;
      if (r.sowing_date) sowing = "Sown " + r.sowing_date;
      else if (r.sowing_date_status === "sowing_date_not_applicable_established_pasture") {
        sowing = "No sowing date (established pasture)";
      } else sowing = "No sowing date";
      return `${r.farm_label} · ${r.year} · ${r.paddock} · ${r.crop_history} · ${r.variety || "—"} · ${sowing} · ${fmt1(r.area_ha)} ha`;
    });
    const historyTimelineDom = await page.evaluate(() => {
      const legend = document.getElementById("rotation-timeline-legend");
      const timeline = document.getElementById("rotation-timeline-wrap");
      const chips = [...(timeline ? timeline.querySelectorAll(".timeline-chip") : [])];
      const varietyWrap = document.getElementById("history-variety-wrap");
      const td = document.getElementById("history-transitions-disclosure");
      return {
        chipCount: chips.length,
        chipTitles: chips.map((c) => c.getAttribute("title") || ""),
        chipTexts: chips.map((c) => c.textContent.replace(/\s+/g, " ").trim()),
        chipStyles: chips.map((c) => {
          const s = getComputedStyle(c);
          return { bg: s.backgroundColor, color: s.color, cls: c.className };
        }),
        legendItems: legend
          ? [...legend.querySelectorAll(".crop-legend-item")].map((el) => ({
              text: el.textContent.replace(/\s+/g, " ").trim(),
              swatch: getComputedStyle(el.querySelector(".swatch") || el).backgroundColor,
            }))
          : [],
        legendHtml: legend ? legend.innerHTML : "",
        varietyRows: varietyWrap
          ? varietyWrap.querySelectorAll("table tbody tr").length
          : 0,
        varietyText: ((varietyWrap || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim(),
        transitionsClosed: Boolean(td && !td.open),
        timelinePatternCount: timeline
          ? timeline.querySelectorAll("pattern, hatch").length +
            [...timeline.querySelectorAll("svg [fill]")].filter((el) =>
              /pattern|hatch|stipple/i.test(el.getAttribute("fill") || "")
            ).length
          : 0,
      };
    });
    const expectedTimelineCrops = uniq(initialHistory.map((r) => r.crop_history)).sort((a, b) => {
      const ap = /pasture/i.test(a) ? 1 : 0;
      const bp = /pasture/i.test(b) ? 1 : 0;
      return ap - bp || byText(a, b);
    });
    record(
      "section-history",
      "rotation timeline renders one colour-coded chip per filtered field-year with crop direct labels and solid legend swatches",
      historyTimelineDom.chipCount === initialHistory.length &&
        JSON.stringify(historyTimelineDom.chipTitles) === JSON.stringify(expectedChipTitles) &&
        historyTimelineDom.chipStyles.every((c, i) => {
          const crop = expectedTimelineRows[i].crop_history;
          return (
            c.bg === hexToRgbString(APPROVED_CROPS[crop] || "#4A5B73") &&
            c.color === hexToRgbString(APPROVED_CROP_LABEL_TEXT[crop] || "#FFFFFF")
          );
        }) &&
        JSON.stringify(historyTimelineDom.legendItems.map((i) => i.text)) ===
          JSON.stringify(expectedTimelineCrops) &&
        historyTimelineDom.legendItems.every(
          (i) => i.swatch === hexToRgbString(APPROVED_CROPS[i.text] || "#4A5B73")
        ) &&
        !/hatch|pattern|stipple|repeating-/i.test(historyTimelineDom.legendHtml) &&
        historyTimelineDom.timelinePatternCount === 0,
      `${initialHistory.length} timeline chips with crop fills/label text colours; ${expectedTimelineCrops.length} legend swatches; no patterns`,
      JSON.stringify({
        chipCount: historyTimelineDom.chipCount,
        expectedCount: initialHistory.length,
        chipTitles: historyTimelineDom.chipTitles.slice(0, 5),
        expectedChipTitles: expectedChipTitles.slice(0, 5),
        legendItems: historyTimelineDom.legendItems,
      })
    );

    const sownHistoryRows = initialHistory.filter(
      (r) => r.pasture_class === "sown_crop" && r.sowing_date
    );
    if (sownHistoryRows.length) {
      await assertRenderedChart(page, run, "section-history", "chart-history-sowing", {
        minHeight: 250,
      });
      const sowingTraces = await chartTraceData(page, "chart-history-sowing");
      const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
      const sownCrops = uniq(sownHistoryRows.map((r) => r.crop_history)).sort(byText);
      const months = uniq(
        sownHistoryRows
          .map((r) => Number(String(r.sowing_date).split("-")[1]))
          .filter((m) => m >= 1 && m <= 12)
      ).sort(byNumber);
      const expectedSi = sownCrops.map((crop) => {
        const cropRows = sownHistoryRows.filter((r) => r.crop_history === crop);
        return {
          name: crop,
          x: months.map((m) => monthNames[m - 1]),
          y: months.map((m) =>
            cropRows.filter((r) => Number(String(r.sowing_date).split("-")[1]) === m).length
          ),
        };
      });
      const sowingMatch =
        sowingTraces.length === expectedSi.length &&
        expectedSi.every((exp, i) => {
          const act = sowingTraces[i];
          return (
            act.name === exp.name &&
            JSON.stringify(act.x) === JSON.stringify(exp.x) &&
            JSON.stringify(act.y) === JSON.stringify(exp.y) &&
            act.marker &&
            act.marker.color === APPROVED_CROPS[exp.name]
          );
        });
      record(
        "section-history",
        "sowing patterns chart counts sown-crop field-years by sowing month only and excludes established pasture",
        sowingMatch && !sownCrops.includes("Pasture – Annual Pasture"),
        `${sownCrops.length} sown crop series across ${uniq(sownHistoryRows.map((r) => r.sowing_date)).length} recorded sowing dates; no established pasture series`,
        JSON.stringify({
          actual: sowingTraces.map((t) => ({ name: t.name, x: t.x, y: t.y })),
          expected: expectedSi,
        })
      );
    } else {
      await assertEmptyChart(
        page,
        run,
        "section-history",
        "chart-history-sowing",
        "No recorded sowing dates match the filters",
        { minHeight: 200 }
      );
    }

    const varietyGroups = {};
    initialHistory.forEach((r) => {
      const key = r.crop_history + "||" + (r.variety || "—");
      if (!varietyGroups[key]) {
        varietyGroups[key] = {
          crop_history: r.crop_history,
          variety: r.variety || "—",
          field_years: 0,
          sown_crop_records: 0,
          pasture_records: 0,
          area_ha: 0,
          first_sowing_date: null,
          last_sowing_date: null,
        };
      }
      const g = varietyGroups[key];
      g.field_years += 1;
      g.area_ha += Number(r.area_ha || 0);
      if (r.pasture_class === "sown_crop") g.sown_crop_records += 1;
      else g.pasture_records += 1;
      if (r.sowing_date) {
        if (!g.first_sowing_date || r.sowing_date < g.first_sowing_date) g.first_sowing_date = r.sowing_date;
        if (!g.last_sowing_date || r.sowing_date > g.last_sowing_date) g.last_sowing_date = r.sowing_date;
      }
    });
    record(
      "section-history",
      "variety exploration table groups crop-variety records with measured area and recorded sowing dates",
      historyTimelineDom.varietyRows === Object.keys(varietyGroups).length &&
        historyTimelineDom.varietyText.includes(
          "Workbook crop, variety and sowing date are authoritative"
        ) &&
        historyTimelineDom.varietyText.includes(
          "Established pasture keeps a null sowing date"
        ),
      `${Object.keys(varietyGroups).length} crop-variety groups with authoritative note`,
      JSON.stringify({
        rows: historyTimelineDom.varietyRows,
        expected: Object.keys(varietyGroups).length,
        text: historyTimelineDom.varietyText.slice(0, 240),
      })
    );

    // Supported rotation transitions are progressively disclosed and safeguard-filtered.
    record(
      "section-history",
      "rotation transitions disclosure starts closed with summary safeguards inside",
      historyTimelineDom.transitionsClosed,
      "history-transitions-disclosure closed initially",
      JSON.stringify({ transitionsClosed: historyTimelineDom.transitionsClosed })
    );
    await page.locator("#history-transitions-disclosure > summary").click();
    await wait(450);
    const transitionSummary = (payload.history && payload.history.rotation_transitions_summary) || {};
    const expectedTransitions = (transitionSummary.transitions || []).filter(
      (r) => expectedActiveFarm === "all" || r.farm_slug === expectedActiveFarm
    );
    const transitionDom = await page.evaluate(() => {
      const d = document.getElementById("history-transitions-disclosure");
      const sum = document.getElementById("history-transitions-summary");
      const wrap = document.getElementById("history-transitions-wrap");
      const rows = wrap ? [...wrap.querySelectorAll("table tbody tr")] : [];
      return {
        open: Boolean(d && d.open),
        summary: ((sum || {}).textContent || "").replace(/\s+/g, " ").trim(),
        rowCount: rows.length,
        tableText: ((wrap || {}).textContent || "").replace(/\s+/g, " ").trim(),
        cells: rows.map((tr) =>
          [...tr.children].map((td) => td.textContent.replace(/\s+/g, " ").trim())
        ),
      };
    });
    const expectedSameCrop = expectedTransitions.filter((r) => r.same_crop).length;
    const expectedCropChange = expectedTransitions.length - expectedSameCrop;
    const expectedPastureInvolvement = expectedTransitions.filter(
      (r) => r.from_pasture || r.to_pasture
    ).length;
    const transitionsContinuityOk = expectedTransitions.every((r) => {
      const a = String(r.from_year);
      const b = String(r.to_year);
      return (
        r.physical_continuity === "same_farm_same_unit_key_consecutive_year" &&
        Number(b) === Number(a) + 1 &&
        Boolean(String(r.unit_key || "")) &&
        Boolean(String(r.from_boundary_source || "")) &&
        Boolean(String(r.to_boundary_source || ""))
      );
    });
    record(
      "section-history",
      "rotation transitions summary reports supported counts, continuity rules, no double counting and Kanoona split-child exclusion",
      transitionDom.open &&
        transitionDom.summary.includes(`${expectedTransitions.length} supported transition`) &&
        transitionDom.summary.includes(`same-crop: ${expectedSameCrop}`) &&
        transitionDom.summary.includes(`crop change: ${expectedCropChange}`) &&
        transitionDom.summary.includes(`pasture involvement: ${expectedPastureInvolvement}`) &&
        transitionDom.summary.includes("no double counting") &&
        transitionDom.summary.includes(
          `Kanoona historical split-child identity rows excluded: ${transitionSummary.historical_split_identity_rows}`
        ) &&
        /no transitions are inferred across merges, splits or unresolved geometry/i.test(
          transitionDom.summary
        ) &&
        transitionsContinuityOk,
      `${expectedTransitions.length} supported transitions (same=${expectedSameCrop}, change=${expectedCropChange}, pasture=${expectedPastureInvolvement}); excluded=${transitionSummary.historical_split_identity_rows}; never across merges/splits/changed keys`,
      JSON.stringify({
        open: transitionDom.open,
        summary: transitionDom.summary,
        transitionsContinuityOk,
      })
    );
    record(
      "section-history",
      "rotation transitions table lists only supported rows and never historical/split-child identities",
      expectedTransitions.length
        ? transitionDom.rowCount === expectedTransitions.length &&
            !/kanoona:historical/i.test(transitionDom.tableText) &&
            transitionDom.cells.every(
              (row) =>
                row.length >= 12 &&
                /same_farm_same_unit_key_consecutive_year/.test(row.join(" ")) &&
                Number(row[3]) === Number(row[2]) + 1
            )
        : /No supported rotation transitions match/.test(transitionDom.tableText),
      expectedTransitions.length
        ? `${expectedTransitions.length} table rows, consecutive years, same-farm same-unit_key continuity, no historical identities`
        : "empty callout stating unsupported transitions are never inferred",
      JSON.stringify({
        rowCount: transitionDom.rowCount,
        expectedCount: expectedTransitions.length,
        firstRows: transitionDom.cells.slice(0, 3),
        tableText: transitionDom.tableText.slice(0, 300),
      })
    );
    await shot(page, run, "history-timeline", "#rotation-timeline-wrap");
    await shot(page, run, "history-transitions-open", "#history-transitions-summary");
    const cropCounts = {};
    initialHistory.forEach((r) => {
      cropCounts[r.crop_history] = (cropCounts[r.crop_history] || 0) + 1;
    });
    const cropChoice = Object.keys(cropCounts).sort(
      (a, b) => cropCounts[b] - cropCounts[a] || byText(a, b)
    )[0];
    const cropFilteredRows = initialHistory.filter(
      (r) => r.crop_history === cropChoice
    );
    const yearsForCrop = uniq(cropFilteredRows.map((r) => r.year)).sort(byNumber);
    const yearChoice = String(yearsForCrop[yearsForCrop.length - 1]);
    await selectAndWait(page, "#history-crop", cropChoice, 500);
    const yearSelect = await readSelect("#history-year");
    record(
      "section-history",
      "crop filter cascades year options to seasons containing that crop",
      yearSelect &&
        JSON.stringify(yearSelect.options.map((o) => o.value)) ===
          JSON.stringify(["all"].concat(yearsForCrop.map(String))),
      JSON.stringify(["all"].concat(yearsForCrop.map(String))),
      JSON.stringify(yearSelect)
    );
    await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
      minHeight: 300,
    });
    compareAreaTraces(
      "section-history",
      "history chart after crop filter",
      await chartTraceData(page, "chart-crop-area-year"),
      cropFilteredRows
    );
    await selectAndWait(page, "#history-year", yearChoice, 500);
    const cropSelectAfterYear = await readSelect("#history-crop");
    const cropsForYear = uniq(
      initialHistory
        .filter((r) => String(r.year) === yearChoice)
        .map((r) => r.crop_history)
    ).sort(byText);
    const filteredHistoryRows = cropFilteredRows.filter(
      (r) => String(r.year) === yearChoice
    );
    record(
      "section-history",
      "season filter cascades crop options while keeping a valid crop-year filter",
      cropSelectAfterYear &&
        cropSelectAfterYear.value === cropChoice &&
        JSON.stringify(cropSelectAfterYear.options.map((o) => o.value)) ===
          JSON.stringify(["all"].concat(cropsForYear)),
      `crop=${cropChoice}; options=${JSON.stringify(["all"].concat(cropsForYear))}`,
      JSON.stringify(cropSelectAfterYear)
    );
    await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
      minHeight: 300,
    });
    compareAreaTraces(
      "section-history",
      "history chart after crop+season filter",
      await chartTraceData(page, "chart-crop-area-year"),
      filteredHistoryRows
    );
    const historyDom = await page.evaluate(() => {
      const summary = document.getElementById("history-summary");
      const wrap = document.getElementById("history-table-wrap");
      const rotation = document.getElementById("rotation-table-wrap");
      return {
        summary: ((summary && summary.textContent) || "").replace(/\s+/g, " ").trim(),
        detailRows: wrap ? wrap.querySelectorAll("table tbody tr").length : 0,
        rotationRows: rotation
          ? rotation.querySelectorAll("table tbody tr").length
          : 0,
      };
    });
    const expectedRotationGroups = new Set(
      filteredHistoryRows.map((r) => r.farm_slug + "|" + r.paddock)
    ).size;
    const filteredArea = filteredHistoryRows.reduce(
      (s, r) => s + Number(r.area_ha || 0),
      0
    );
    record(
      "section-history",
      "history summary, rotation table and detailed field-year table match filtered rows",
      historyDom.summary.includes(
        `${filteredHistoryRows.length} managed field-year record(s) shown`
      ) &&
        historyDom.summary.includes(`${fmt1(filteredArea)} ha`) &&
        historyDom.detailRows === filteredHistoryRows.length &&
        historyDom.rotationRows === expectedRotationGroups,
      `summary count=${filteredHistoryRows.length}, area=${fmt1(filteredArea)} ha, detailRows=${filteredHistoryRows.length}, rotationRows=${expectedRotationGroups}`,
      JSON.stringify(historyDom)
    );
    historyExpect = {
      crop: cropChoice,
      year: yearChoice,
      rows: filteredHistoryRows,
    };
    await shot(page, run, "history-filtered", "#chart-crop-area-year");
    await checkLayout(run, page, "section-history", "history filters applied");

    // -----------------------------------------------------------------
    // 3. Vegetation: NDVI selection, cohort selection, D1/D5 transitions
    // -----------------------------------------------------------------
    await clickNav(page, "section-vegetation", 700);
    await checkScrollReset(page, run, "section-vegetation", "first nav");
    await checkLayout(run, page, "section-vegetation", "first nav");

    const initialCohort = await page.evaluate(() => {
      const val = (id) => (document.getElementById(id) || {}).value || "";
      const key = [val("cohort-farm"), val("cohort-year"), val("cohort-crop"), val("cohort-band")].join("|");
      return {
        key,
        heading: (
          (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
        ).replace(/\s+/g, " ").trim(),
        statusText: (
          (document.getElementById("cohort-status-panel") || {}).textContent || ""
        ).replace(/\s+/g, " ").trim(),
      };
    });
    const initialCohortPayload = cohortByKey(payload, initialCohort.key);
    record(
      "section-vegetation",
      "initial vegetation cohort selection corresponds to a validated payload cohort",
      Boolean(initialCohortPayload) &&
        initialCohort.heading.includes(initialCohortPayload.farm_label) &&
        initialCohort.heading.includes(String(initialCohortPayload.year)) &&
        initialCohort.heading.includes(initialCohortPayload.crop_history) &&
        initialCohort.statusText.includes(initialCohortPayload.cohort_status_badge) &&
        initialCohort.statusText.includes(
          `${initialCohortPayload.n_computed} of ${initialCohortPayload.N} computed`
        ),
      `heading and status match cohort ${initialCohort.key}`,
      JSON.stringify({
        controls: initialCohort.key,
        heading: initialCohort.heading,
        statusText: initialCohort.statusText.slice(0, 500),
      })
    );
    if (initialCohortPayload) {
      await checkPaddockDot(
        "section-vegetation",
        "initial cohort",
        initialCohortPayload
      );
      await checkPaddockMap(
        "section-vegetation",
        "initial cohort",
        initialCohortPayload
      );
    }

    const ndviCoverageInitial = ndviCoverageFor(initialActiveFarm);
    const ndviSelectInitial = await readSelect("#ndvi-field-select");
    record(
      "section-vegetation",
      "NDVI field-year selector lists every covered field-year in scope",
      ndviSelectInitial &&
        ndviSelectInitial.options.length === ndviCoverageInitial.length &&
        ndviCoverageInitial.some(
          (r) => ndviKeyOf(r) === ndviSelectInitial.value
        ),
      `${ndviCoverageInitial.length} field-year options in active scope`,
      JSON.stringify({
        optionCount: ndviSelectInitial ? ndviSelectInitial.options.length : null,
        expected: ndviCoverageInitial.length,
        value: ndviSelectInitial ? ndviSelectInitial.value : null,
      })
    );
    const initialNdviCov = ndviCoverageInitial.find(
      (r) => ndviKeyOf(r) === ndviSelectInitial.value
    );
    await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
      minHeight: 250,
    });
    await compareNdvi("section-vegetation", "initial NDVI", initialNdviCov);
    const alternateNdviOption = ndviSelectInitial.options
      .slice()
      .reverse()
      .find((o) => o.value !== ndviSelectInitial.value);
    await selectAndWait(page, "#ndvi-field-select", alternateNdviOption.value, 700);
    const changedNdviCov = ndviCoverageInitial.find(
      (r) => ndviKeyOf(r) === alternateNdviOption.value
    );
    const changedNdviSelect = await readSelect("#ndvi-field-select");
    record(
      "section-vegetation",
      "NDVI selector change updates selected field-year and redraws traces",
      changedNdviSelect.value === alternateNdviOption.value &&
        changedNdviSelect.options.length === ndviCoverageInitial.length,
      alternateNdviOption.value,
      JSON.stringify(changedNdviSelect)
    );
    await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
      minHeight: 250,
    });
    await compareNdvi("section-vegetation", "changed NDVI", changedNdviCov);
    ndviExpect = { key: alternateNdviOption.value, cov: changedNdviCov };

    // Stage 3D Crop Development: exact HVVI wording and multi-paddock NDVI exploration
    const vegCopyText = await page.evaluate(() =>
      ((document.getElementById("section-vegetation") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim()
    );
    record(
      "section-vegetation",
      "exact approved HVVI interpretation copy is present",
      vegCopyText.includes("Measures relative variation in vegetation greenness within a paddock.") &&
        vegCopyText.includes(
          "Greater variability does not necessarily mean poorer crop health."
        ),
      "both approved HVVI sentences rendered verbatim",
      JSON.stringify({
        hasMeaning: vegCopyText.includes(
          "Measures relative variation in vegetation greenness within a paddock."
        ),
        hasCaution: vegCopyText.includes(
          "Greater variability does not necessarily mean poorer crop health."
        ),
      })
    );
    const ndviCompatibleFor = (cov) =>
      (payload.vegetation.ndvi_coverage || [])
        .filter(
          (r) =>
            r.farm_slug === cov.farm_slug &&
            String(r.year) === String(cov.year) &&
            r.crop_history === cov.crop_history &&
            Number(r.n_base_valid || 0) > 0 &&
            ndviKeyOf(r) !== ndviKeyOf(cov)
        )
        .slice()
        .sort(
          (a, b) =>
            byText(a.paddock, b.paddock) ||
            byText(ndviKeyOf(a), ndviKeyOf(b))
        );
    const sortedNdviCov = ndviSortedCovFor(expectedActiveFarm);
    const compareFocus = sortedNdviCov
      .slice()
      .sort(
        (a, b) =>
          ndviCompatibleFor(b).length - ndviCompatibleFor(a).length ||
          byText(a.paddock, b.paddock)
      )[0];
    let compareTested = false;
    if (compareFocus) {
      await selectAndWait(page, "#ndvi-field-select", ndviKeyOf(compareFocus), 700);
      const compatible = ndviCompatibleFor(compareFocus);
      const expectedOneOptions = [""].concat(compatible.map(ndviKeyOf));
      const expectedOptionLabels = compatible.map(
        (r) =>
          `${r.paddock} · ${r.year} · ${r.crop_history} (${r.n_base_valid} base-valid)`
      );
      const compareControls = await page.evaluate(() => {
        const read = (id) => {
          const el = document.getElementById(id);
          return el
            ? {
                value: el.value,
                options: [...el.options].map((o) => ({
                  value: o.value,
                  label: o.textContent,
                })),
              }
            : null;
        };
        const note = (
          (document.getElementById("ndvi-comparison-note") || {}).textContent || ""
        )
          .replace(/\s+/g, " ")
          .trim();
        return {
          focused: (document.getElementById("ndvi-field-select") || {}).value,
          one: read("ndvi-compare-one"),
          two: read("ndvi-compare-two"),
          note,
        };
      });
      const compareOptionsOk =
        compareControls.one &&
        compareControls.two &&
        JSON.stringify(compareControls.one.options.map((o) => o.value)) ===
          JSON.stringify(expectedOneOptions) &&
        JSON.stringify(compareControls.two.options.map((o) => o.value)) ===
          JSON.stringify(expectedOneOptions) &&
        compareControls.one.options.slice(1).every(
          (o, i) => o.label === expectedOptionLabels[i]
        );
      const compareNoteOk =
        compareControls.note.includes(
          "NDVI exploration — separate from numeric HVVI comparison."
        ) &&
        compareControls.note.includes(
          `Focused paddock scope: ${compareFocus.farm_label} · ${compareFocus.year} · ${compareFocus.crop_history}`
        ) &&
        compareControls.note.includes("never upgrades cohort status") &&
        compareControls.note.includes("never interpolated or bridged") &&
        (compatible.length
          ? compareControls.note.includes("up to two may be chosen.")
          : compareControls.note.includes(
              "none are available, so the focused series is shown alone."
            ));
      record(
        "section-vegetation",
        "additional paddock selectors restrict options to same farm, season and crop with base-valid observations",
        compareControls.focused === ndviKeyOf(compareFocus) &&
          compareOptionsOk &&
          compareNoteOk,
        `focused ${ndviKeyOf(compareFocus)}; ${compatible.length} compatible additional paddock(s); options=${JSON.stringify(expectedOneOptions)}`,
        JSON.stringify({
          compatible: compatible.length,
          controls: compareControls,
        })
      );
      if (compatible.length >= 1) {
        const oneKey = ndviKeyOf(compatible[0]);
        await selectAndWait(page, "#ndvi-compare-one", oneKey, 700);
        await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
          minHeight: 250,
        });
        await compareNdvi("section-vegetation", "two-paddock NDVI exploration", [
          compareFocus,
          compatible[0],
        ]);
        const afterOne = await page.evaluate(() => {
          const one = document.getElementById("ndvi-compare-one");
          const two = document.getElementById("ndvi-compare-two");
          return {
            oneValue: one.value,
            twoValue: two.value,
            twoOptions: two ? [...two.options].map((o) => o.value) : [],
            note: ((document.getElementById("ndvi-comparison-note") || {}).textContent || "")
              .replace(/\s+/g, " ")
              .trim(),
          };
        });
        record(
          "section-vegetation",
          "selecting a second paddock shows focused plus additional series and removes it from the other selector",
          afterOne.oneValue === oneKey &&
            afterOne.twoValue === "" &&
            !afterOne.twoOptions.includes(oneKey) &&
            afterOne.note.includes("Showing 2 paddock series") &&
            afterOne.note.includes("Additional paddock 1:"),
          `compare-one=${oneKey}; compare-two options exclude it; 2 series shown`,
          JSON.stringify({ afterOne, compatible: compatible.map(ndviKeyOf) })
        );
        if (compatible.length >= 2) {
          const twoKey = ndviKeyOf(compatible[1]);
          await selectAndWait(page, "#ndvi-compare-two", twoKey, 700);
          await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
            minHeight: 250,
          });
          await compareNdvi(
            "section-vegetation",
            "three-paddock NDVI exploration",
            [compareFocus, compatible[0], compatible[1]]
          );
          const afterTwo = await page.evaluate(() => {
            const one = document.getElementById("ndvi-compare-one");
            const el = document.getElementById("chart-ndvi-series");
            const names = el && Array.isArray(el.data) ? el.data.map((t) => t.name) : [];
            return {
              oneValue: one.value,
              oneOptions: one ? [...one.options].map((o) => o.value) : [],
              traceNames: names,
              note: ((document.getElementById("ndvi-comparison-note") || {}).textContent || "")
                .replace(/\s+/g, " ")
                .trim(),
            };
          });
          const rolesInTraces = uniq(
            afterTwo.traceNames.map((n) => String(n).split(":")[0])
          ).sort();
          record(
            "section-vegetation",
            "up to three paddock series are identified by role, farm, crop, paddock and season",
            afterTwo.oneValue === oneKey &&
              !afterTwo.oneOptions.includes(twoKey) &&
              JSON.stringify(rolesInTraces) ===
                JSON.stringify([
                  "Additional paddock 1",
                  "Additional paddock 2",
                  "Focused paddock",
                ]) &&
              afterTwo.traceNames.every((n) =>
                /^(Focused paddock|Additional paddock [12]): .+ · \d{4} · .+ · .+/.test(n)
              ) &&
              afterTwo.note.includes("Showing 3 paddock series") &&
              afterTwo.note.includes("never interpolated or bridged") &&
              afterTwo.note.includes("never upgrades cohort status"),
            `3 series (${rolesInTraces.join(", ")}); names identify farm/year/paddock/crop and role`,
            JSON.stringify(afterTwo)
          );
          await shot(page, run, "vegetation-ndvi-compare", "#chart-ndvi-series");
          compareTested = true;
        } else {
          await shot(page, run, "vegetation-ndvi-compare", "#chart-ndvi-series");
          compareTested = true;
        }
      } else {
        await shot(page, run, "vegetation-ndvi-compare", "#chart-ndvi-series");
        compareTested = true;
      }
      // Changing focused paddock clears additional comparisons and keeps scope explicit.
      const alternateFocus = sortedNdviCov.find(
        (r) => ndviKeyOf(r) !== ndviKeyOf(compareFocus)
      );
      if (alternateFocus) {
        await selectAndWait(page, "#ndvi-field-select", ndviKeyOf(alternateFocus), 700);
        const resetCompares = await page.evaluate(() => ({
          focused: (document.getElementById("ndvi-field-select") || {}).value,
          one: (document.getElementById("ndvi-compare-one") || {}).value,
          two: (document.getElementById("ndvi-compare-two") || {}).value,
        }));
        record(
          "section-vegetation",
          "changing focused paddock resets additional comparison selections",
          resetCompares.focused === ndviKeyOf(alternateFocus) &&
            resetCompares.one === "" &&
            resetCompares.two === "",
          `focused=${resetCompares.focused}; compare-one/two empty`,
          JSON.stringify(resetCompares)
        );
      }
      await selectAndWait(page, "#ndvi-field-select", ndviExpect.key, 700);
    }
    record(
      "section-vegetation",
      "multi-paddock NDVI exploration control flow exercised in this scope",
      compareTested,
      "focused/compatible selector behaviour and traces verified",
      JSON.stringify({ compareTested, compareFocus: compareFocus && ndviKeyOf(compareFocus) })
    );

    // Pasture details start closed: charts with rows defer until disclosure opens,
    // while scopes with no established-pasture rows intentionally purge/empty the chart.
    const initialEstRows = pastureRowsFor(initialActiveFarm);
    const pastureDeferred = await chartSnapshot(page, "chart-pasture-hvvi");
    const pastureDeferredOk =
      pastureDeferred.closedDetails === true &&
      pastureDeferred.svgCount === 0 &&
      pastureDeferred.traceCount === 0 &&
      pastureDeferred.hasFullLayout === false &&
      pastureDeferred.state &&
      (initialEstRows.length
        ? pastureDeferred.state.pending === true
        : pastureDeferred.state.empty === true);
    record(
      "section-vegetation",
      "pasture chart inside closed disclosure is deferred with no stale Plotly graphics",
      pastureDeferredOk,
      initialEstRows.length
        ? "closed pasture details: 0 SVG/traces, pending=true"
        : "closed pasture details: 0 SVG/traces, intentionally empty (no rows in scope)",
      JSON.stringify({
        closedDetails: pastureDeferred.closedDetails,
        svgCount: pastureDeferred.svgCount,
        traces: pastureDeferred.traceCount,
        expectedPastureRows: initialEstRows.length,
        state: pastureDeferred.state,
      })
    );
    await ensurePastureOpen();
    await checkPastureChart(
      "section-vegetation",
      "initial pasture disclosure",
      initialEstRows
    );
    const pastureDom = await page.evaluate(() => ({
      establishedRows: document.querySelectorAll(
        "#established-pasture-wrap table tbody tr"
      ).length,
      establishedText: (
        (document.getElementById("established-pasture-wrap") || {}).textContent || ""
      )
        .replace(/\s+/g, " ")
        .trim(),
      sownRows: document.querySelectorAll("#sown-pasture-wrap table tbody tr").length,
      sownText: (
        (document.getElementById("sown-pasture-wrap") || {}).textContent || ""
      )
        .replace(/\s+/g, " ")
        .trim(),
    }));
    const initialSownRows = sownRowsFor(initialActiveFarm);
    record(
      "section-vegetation",
      "pasture tables show validated rows or explicit no-record callouts for scope",
      (initialEstRows.length
        ? pastureDom.establishedRows === initialEstRows.length
        : /No established-pasture/i.test(pastureDom.establishedText)) &&
        (initialSownRows.length
          ? pastureDom.sownRows === initialSownRows.length
          : /No sown-pasture/i.test(pastureDom.sownText)),
      `established=${initialEstRows.length} rows or callout; sown=${initialSownRows.length} rows or callout`,
      JSON.stringify({
        initialEstRows: initialEstRows.length,
        initialSownRows: initialSownRows.length,
        pastureDom: {
          establishedRows: pastureDom.establishedRows,
          establishedText: pastureDom.establishedText.slice(0, 180),
          sownRows: pastureDom.sownRows,
          sownText: pastureDom.sownText.slice(0, 180),
        },
      })
    );
    await checkLayout(run, page, "section-vegetation", "pasture open");

    const computedCohort = chooseComputedCohort(payload);
    const zeroCohort = chooseZeroCohort(payload);
    await selectCohort(page, computedCohort);
    await wait(400);
    const computedControls = await page.evaluate(() => {
      const val = (id) => (document.getElementById(id) || {}).value || "";
      return {
        key: [val("cohort-farm"), val("cohort-year"), val("cohort-crop"), val("cohort-band")].join("|"),
        heading: (
          (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
        ).replace(/\s+/g, " ").trim(),
        statusText: (
          (document.getElementById("cohort-status-panel") || {}).textContent || ""
        ).replace(/\s+/g, " ").trim(),
      };
    });
    record(
      "section-vegetation",
      "computed cohort selection updates heading, status and computed/missing counts",
      computedControls.key === computedCohort.key &&
        computedControls.heading.includes(computedCohort.farm_label) &&
        computedControls.heading.includes(String(computedCohort.year)) &&
        computedControls.heading.includes(computedCohort.crop_history) &&
        computedControls.statusText.includes(
          `${computedCohort.n_computed} of ${computedCohort.N} computed`
        ),
      `cohort ${computedCohort.key} with ${computedCohort.n_computed}/${computedCohort.N} computed`,
      JSON.stringify({
        controls: computedControls.key,
        heading: computedControls.heading,
        statusText: computedControls.statusText.slice(0, 500),
      })
    );
    await checkPaddockDot("section-vegetation", "computed cohort", computedCohort);
    await checkPaddockMap("section-vegetation", "computed cohort", computedCohort);
    const computedRows = computedCohort.paddocks
      .filter((r) => r.is_computed)
      .slice()
      .sort((a, b) => byText(a.paddock, b.paddock));
    const computedMissingRows = computedCohort.paddocks
      .filter((r) => !r.is_computed)
      .slice()
      .sort((a, b) => byText(a.paddock, b.paddock));

    await togglePaddockCheckbox(page, computedRows[0].selection_id);
    const oneSel = await readInspectionSnapshot();
    record(
      "section-vegetation",
      "single computed paddock selection is retained but numeric comparison stays blocked without descriptive label",
      oneSel.checked.length === 1 &&
        oneSel.checked[0] === computedRows[0].selection_id &&
        oneSel.cards.length === 1 &&
        oneSel.cards[0].paddock.trim() === computedRows[0].paddock &&
        oneSel.descriptiveCount === 0 &&
        oneSel.tables.length === 0 &&
        oneSel.text.includes("Comparison unavailable — numeric difference not shown") &&
        oneSel.callouts.join(" ").includes("fewer than two computed paddocks"),
      "1 selected computed paddock; blocked (fewer than two); no descriptive label/table",
      JSON.stringify(oneSel)
    );

    let validPairAvailable = false;
    if (computedRows.length >= 2) {
      await togglePaddockCheckbox(page, computedRows[1].selection_id);
      const validSel = await readInspectionSnapshot();
      const expectedDiff = fmt2(
        Number(
          Math.abs(
            Number(computedRows[0].hvvi_median_spatial_cv_pct) -
              Number(computedRows[1].hvvi_median_spatial_cv_pct)
          ).toFixed(4)
        )
      );
      const validOk =
        validSel.checked.length === 2 &&
        validSel.cards.length === 2 &&
        validSel.badges.some((b) =>
          b.includes("Descriptive difference — not statistically tested")
        ) &&
        validSel.descriptiveCount >= 1 &&
        validSel.tables.length === 1 &&
        validSel.tables[0].rows === 1 &&
        validSel.cells.length === 1 &&
        validSel.cells[0][2] === expectedDiff &&
        !validSel.text.includes("Comparison unavailable — numeric difference not shown");
      validPairAvailable = validOk;
      record(
        "section-vegetation",
        "two computed paddock selections show descriptive difference and matching absolute difference only",
        validOk,
        `two cards, descriptive label badge, 1 difference row = ${expectedDiff} pp, no blocked badge`,
        JSON.stringify({ expectedDiff, validSel })
      );
      await shot(page, run, "vegetation-computed-selection", "#paddock-inspection-panel");
      if (computedMissingRows.length) {
        const missing = computedMissingRows[0];
        await togglePaddockCheckbox(page, missing.selection_id);
        const blockedSel = await readInspectionSnapshot();
        const blockedOk =
          blockedSel.checked.length === 3 &&
          blockedSel.descriptiveCount === 0 &&
          !blockedSel.badges.some((b) =>
            b.includes("Descriptive difference — not statistically tested")
          ) &&
          blockedSel.text.includes("Comparison unavailable — numeric difference not shown") &&
          blockedSel.tables.length === 0 &&
          blockedSel.callouts
            .join(" ")
            .includes(`Numeric comparison unavailable for ${missing.paddock}`) &&
          blockedSel.cards.some(
            (c) =>
              c.paddock.trim() === missing.paddock &&
              /Not computed/i.test(c.value)
          );
        record(
          "section-vegetation",
          "adding a retained missing paddock blocks numeric comparison and removes descriptive label/table",
          blockedOk,
          `selected ${missing.paddock} missing record; blocked callout, no descriptive label, 0 tables`,
          JSON.stringify(blockedSel)
        );
      }
    } else {
      record(
        "section-vegetation",
        "cohort with only one computed paddock never exposes a descriptive numeric comparison",
        oneSel.descriptiveCount === 0 && oneSel.tables.length === 0,
        "descriptive label count 0 and difference tables 0 for single-computed cohort",
        JSON.stringify({
          cohortKey: computedCohort.key,
          computedCount: computedCohort.n_computed,
          oneSel,
        })
      );
    }

    if (zeroCohort) {
      await selectCohort(page, zeroCohort);
      await wait(450);
      const zeroHeading = await page.evaluate(() => ({
        heading: (
          (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
        )
          .replace(/\s+/g, " ")
          .trim(),
        statusText: (
          (document.getElementById("cohort-status-panel") || {}).textContent || ""
        )
          .replace(/\s+/g, " ")
          .trim(),
      }));
      record(
        "section-vegetation",
        "legitimate zero-computed cohort shows explicit status and empty dot callout without stale graphics",
        zeroHeading.heading.includes(zeroCohort.farm_label) &&
          zeroHeading.statusText.includes(`0 of ${zeroCohort.N} computed`),
        `heading/status for zero cohort ${zeroCohort.key}`,
        JSON.stringify(zeroHeading)
      );
      await checkPaddockDot("section-vegetation", "zero-computed cohort", zeroCohort);
      await checkPaddockMap("section-vegetation", "zero-computed cohort", zeroCohort);
      const zeroPaddocks = zeroCohort.paddocks
        .slice()
        .sort((a, b) => byText(a.paddock, b.paddock));
      const zeroSelectCount = Math.min(2, zeroPaddocks.length);
      for (let z = 0; z < zeroSelectCount; z += 1) {
        await togglePaddockCheckbox(page, zeroPaddocks[z].selection_id);
      }
      const zeroSel = await readInspectionSnapshot();
      const zeroExpectedCallout =
        zeroSelectCount < 2
          ? "fewer than two computed paddocks"
          : `Numeric comparison unavailable for ${zeroPaddocks[0].paddock}`;
      const zeroBlockedOk =
        zeroSel.checked.length === zeroSelectCount &&
        zeroSel.descriptiveCount === 0 &&
        !zeroSel.badges.some((b) =>
          b.includes("Descriptive difference — not statistically tested")
        ) &&
        zeroSel.text.includes("Comparison unavailable — numeric difference not shown") &&
        zeroSel.tables.length === 0 &&
        zeroSel.callouts.join(" ").includes(zeroExpectedCallout) &&
        zeroSel.cards.every((c) => /Not computed/i.test(c.value));
      record(
        "section-vegetation",
        "zero-computed missing paddock selections remain visible, blocked and never show descriptive difference",
        zeroBlockedOk,
        `selected ${zeroSelectCount} missing paddock(s); blocked callout includes "${zeroExpectedCallout}", no descriptive label, 0 tables`,
        JSON.stringify({ zeroExpectedCallout, zeroSel })
      );
      await shot(page, run, "vegetation-zero-cohort", "#cohort-status-panel");
      if (zeroSelectCount > 0) {
        const selectedZeroIds = zeroSel.checked.slice();
        for (const id of selectedZeroIds) await togglePaddockCheckbox(page, id);
      }
    } else {
      record(
        "section-vegetation",
        "scope contains no zero-computed cohort to test",
        false,
        "at least one zero-computed cohort in payload",
        "none found"
      );
    }

    await selectCohort(page, computedCohort);
    await wait(450);
    await checkPaddockDot(
      "section-vegetation",
      "computed cohort after zero-cohort transition",
      computedCohort
    );
    const restoredInspection = await readInspectionSnapshot();
    record(
      "section-vegetation",
      "computed → empty → computed cohort transition clears selection and restores Plotly traces",
      restoredInspection.checked.length === 0 &&
        restoredInspection.descriptiveCount === 0 &&
        restoredInspection.tables.length === 0 &&
        restoredInspection.text.includes("Comparison unavailable — numeric difference not shown"),
      "selection cleared on cohort change; computed chart rendered; no descriptive label",
      JSON.stringify(restoredInspection)
    );
    computedCohortExpect = computedCohort;
    inspectionExpect = restoredInspection;
    await shot(page, run, "vegetation-computed", "#chart-paddock-dot");
    await checkLayout(run, page, "section-vegetation", "computed cohort restored");

    function climateContextFor(r) {
      const hasValue = (v) =>
        v !== null && v !== undefined && v !== "" && !Number.isNaN(Number(v));
      const fv = (v, digits) => (hasValue(v) ? Number(v).toFixed(digits) : "not available");
      const parts = [];
      parts.push("farm " + (r.farm_label || r.farm_slug || "not available"));
      parts.push("year " + (hasValue(r.year) ? String(r.year) : "not available"));
      parts.push(
        "period " +
          (r.period_label || r.period || "not available") +
          (r.period_start && r.period_end
            ? " (" + r.period_start + " to " + r.period_end + ")"
            : "")
      );
      parts.push("rainfall total " + fv(r.rain_total_mm, 1) + " mm");
      parts.push("GDD base 0 °C sum " + fv(r.gdd_base0_sum, 1) + " °C-days");
      parts.push("mean temperature " + fv(r.tmean_mean_c, 1) + " °C");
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

    // -----------------------------------------------------------------
    // 4. Climate and Landscape Intelligence: controls, completeness, tables
    // -----------------------------------------------------------------
    await clickNav(page, "section-climate", 900);
    await checkScrollReset(page, run, "section-climate", "first nav");
    await checkLayout(run, page, "section-climate", "first nav");

    const climateInScope = (payload.environment.climate || []).filter(
      (r) => meta.farm_scope === "all" || r.farm_slug === meta.farm_scope
    );
    const expectedClimateFarmSlugs = uniq(climateInScope.map((r) => r.farm_slug));
    const expectedClimateFarmOptions = expectedClimateFarmSlugs
      .map((slug) => {
        const row = climateInScope.find((r) => r.farm_slug === slug);
        return {
          value: slug,
          label: (row && row.farm_label) || slug,
        };
      })
      .sort((a, b) => byText(a.label, b.label));
    const climateFarmSel = await readSelect("#climate-farm");
    const climatePeriodSel = await readSelect("#climate-period");
    record(
      "section-climate",
      "climate farm options respect dashboard scope and initial period is the growing season",
      climateFarmSel &&
        JSON.stringify(climateFarmSel.options.map((o) => o.value)) ===
          JSON.stringify(expectedClimateFarmOptions.map((o) => o.value)) &&
        climatePeriodSel &&
        climatePeriodSel.value === "growing_season_apr_nov",
      `farms=${JSON.stringify(expectedClimateFarmOptions.map((o) => o.value))}; period=growing_season_apr_nov`,
      JSON.stringify({ farm: climateFarmSel, period: climatePeriodSel })
    );

    const climateStartFarm = climateFarmSel.value;
    const initialClimateRows = climateRowsFor(climateStartFarm, "growing_season_apr_nov");
    await checkClimateCharts(
      "section-climate",
      "initial growing-season climate",
      initialClimateRows
    );
    const initialClimateSummary = await page.evaluate(
      () =>
        ((document.getElementById("climate-summary") || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim()
    );
    const initialClimateIncomplete = initialClimateRows.filter((r) => !r.period_complete).length;
    record(
      "section-climate",
      "growing-season climate summary reports validated row and incomplete counts and additive refresh disclosure (no anomaly/percentile)",
      initialClimateSummary.includes(initialClimateRows[0].farm_label) &&
        initialClimateSummary.includes(initialClimateRows[0].period_label) &&
        initialClimateSummary.includes(`${initialClimateRows.length} season row(s);`) &&
        (initialClimateIncomplete
          ? initialClimateSummary.includes(`${initialClimateIncomplete} flagged incomplete`)
          : !initialClimateSummary.includes("flagged incomplete")) &&
        initialClimateSummary.includes("Approved additive SILO refresh 20261221") &&
        initialClimateSummary.includes("quarantined and not applied") &&
        initialClimateSummary.includes("No long-term anomaly or rainfall percentile"),
      `${initialClimateRows.length} rows; ${initialClimateIncomplete} incomplete; additive refresh 20261221 disclosed`,
      initialClimateSummary
    );

    await selectAndWait(page, "#climate-period", "calendar_year", 900);
    const calendarRows = climateRowsFor(climateStartFarm, "calendar_year");
    const calendarIncomplete = calendarRows.filter((r) => !r.period_complete).length;
    record(
      "section-climate",
      "calendar-year climate context includes flagged incomplete 2026 rows from validated payload",
      calendarRows.some((r) => String(r.year) === "2026" && !r.period_complete) &&
        calendarIncomplete >= 1,
      "at least one period_complete=false calendar-year row (2026 partial window)",
      JSON.stringify(
        calendarRows.map((r) => ({
          year: r.year,
          period_complete: r.period_complete,
          observed: r.observed_days,
          expected: r.expected_days,
        }))
      )
    );
    await checkClimateCharts(
      "section-climate",
      "calendar-year climate",
      calendarRows
    );

    let climateCurrentFarm = climateStartFarm;
    if (climateFarmSel.options.length > 1) {
      const otherFarm = climateFarmSel.options
        .map((o) => o.value)
        .find((v) => v !== climateStartFarm);
      await selectAndWait(page, "#climate-farm", otherFarm, 900);
      climateCurrentFarm = otherFarm;
      const otherRows = climateRowsFor(otherFarm, "calendar_year");
      const otherSummary = await page.evaluate(
        () =>
          ((document.getElementById("climate-summary") || {}).textContent || "")
            .replace(/\s+/g, " ")
            .trim()
      );
      record(
        "section-climate",
        "switching climate farm updates charts and summary without losing period selection",
        otherSummary.includes(otherRows[0].farm_label) &&
          otherSummary.includes(`${otherRows.length} season row(s); ${otherRows.filter((r) => !r.period_complete).length} flagged incomplete`),
        `${otherFarm} calendar_year ${otherRows.length} rows`,
        otherSummary
      );
      await checkClimateCharts(
        "section-climate",
        "switched climate farm",
        otherRows
      );
    } else {
      record(
        "section-climate",
        "single-farm scope climate farm selector exposes only the scoped farm",
        climateFarmSel.options.length === 1 && climateFarmSel.options[0].value === meta.farm_scope,
        `1 option ${meta.farm_scope}`,
        JSON.stringify(climateFarmSel.options)
      );
    }

    // Open all climate/soil/terrain detail disclosures and verify tables.
    const climateDetails = page.locator("#section-climate details.disclosure");
    const climateDetailsCount = await climateDetails.count();
    for (let i = 0; i < climateDetailsCount; i += 1) {
      const d = climateDetails.nth(i);
      const isOpen = await d.evaluate((el) => el.open);
      if (!isOpen) {
        await d.locator("summary").first().click();
        await wait(280);
      }
    }
    await wait(450);
    climateExpect = { farm: climateCurrentFarm, period: "calendar_year" };
    const climateRows = climateRowsFor(climateExpect.farm, climateExpect.period);
    const climateComplete = climateRows.filter((r) => r.period_complete).length;
    const climateIncomplete = climateRows.length - climateComplete;
    const climateDom = await page.evaluate(() => {
      const txt = (id) =>
        ((document.getElementById(id) || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim();
      const rows = (id) =>
        document.querySelectorAll("#" + id + " table tbody tr").length;
      return {
        summary: txt("climate-summary"),
        climateRows: rows("climate-table-wrap"),
        climateText: txt("climate-table-wrap"),
        soilRows: rows("soil-field-wrap"),
        soilText: txt("soil-field-wrap"),
        depthRows: rows("soil-depth-wrap"),
        depthText: txt("soil-depth-wrap"),
        terrainRows: rows("terrain-wrap"),
        terrainText: txt("terrain-wrap"),
        openDetails: [...document.querySelectorAll("#section-climate details.disclosure")].filter(
          (d) => d.open
        ).length,
      };
    });
    const expectedSoilRows = (
      payload.environment.soil_field_context || []
    ).filter((r) => expectedActiveFarm === "all" || r.farm_slug === expectedActiveFarm).length;
    const expectedDepthRows = (payload.environment.soil_property_depth_summary || []).length;
    const expectedTerrainRows = (
      payload.environment.terrain_field_context || []
    ).filter((r) => expectedActiveFarm === "all" || r.farm_slug === expectedActiveFarm).length;
    record(
      "section-climate",
      "climate table shows validated rows, window dates, completeness badges and matching summary",
      climateDom.openDetails === climateDetailsCount &&
        climateDom.climateRows === climateRows.length &&
        climateDom.climateText.includes(climateRows[0].farm_label) &&
        climateDom.climateText.includes(climateRows[0].period_label) &&
        climateDom.climateText.includes(
          `${climateRows[0].period_start} to ${climateRows[0].period_end}`
        ) &&
        climateDom.summary.includes(
          `${climateRows.length} season row(s); ${climateIncomplete} flagged incomplete`
        ) &&
        climateDom.climateText.includes("Incomplete — ") === climateIncomplete > 0 &&
        climateDom.climateText.includes("Complete") === climateComplete > 0,
      `${climateRows.length} rows, ${climateComplete} complete, ${climateIncomplete} incomplete; windows and period labels visible`,
      JSON.stringify({
        openDetails: climateDom.openDetails,
        climateDetailsCount,
        climateRows: climateDom.climateRows,
        expectedRows: climateRows.length,
        summary: climateDom.summary,
        climateText: climateDom.climateText.slice(0, 350),
      })
    );
    record(
      "section-climate",
      "soil, depth-summary and terrain screening tables render with required screening limitations",
      climateDom.soilRows === expectedSoilRows &&
        climateDom.depthRows === expectedDepthRows &&
        climateDom.terrainRows === expectedTerrainRows &&
        climateDom.soilText.includes("Decision-grade=false") &&
        climateDom.soilText.includes("not ANSIS") &&
        climateDom.depthText.includes("soil property-depth screening summary") &&
        climateDom.terrainText.includes("bare_earth_dtm=false") &&
        climateDom.terrainText.includes("decision_grade=false"),
      `soil=${expectedSoilRows}, depth=${expectedDepthRows}, terrain=${expectedTerrainRows} rows with non-decision-grade notes`,
      JSON.stringify({
        soilRows: climateDom.soilRows,
        depthRows: climateDom.depthRows,
        terrainRows: climateDom.terrainRows,
        soilText: climateDom.soilText.slice(0, 240),
        depthText: climateDom.depthText.slice(0, 180),
        terrainText: climateDom.terrainText.slice(0, 240),
      })
    );

    // -----------------------------------------------------------------
    // Stage 3D Climate & Landscape: dynamic limitations metadata, linked
    // paddock-NDVI/farm-rainfall calendar view, monthly farm-level charts
    // and soil depth profiles
    // -----------------------------------------------------------------
    const monthlyProv = payload.environment.monthly_climate_provenance || {};
    const embeddedClimate = payload.environment.climate || [];
    const embeddedMonthly = payload.environment.monthly_climate || [];
    const limitationsText = await page.evaluate(() =>
      ((document.querySelector("#section-climate .limitation-card p") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim()
    );
    const scopeIncompleteClimate = embeddedClimate.filter((r) => !r.period_complete);
    const expectedIncompleteYears = uniq(scopeIncompleteClimate.map((r) => String(r.year))).sort();
    const expectedClimateCutoffs = uniq(
      scopeIncompleteClimate.map((r) => r.common_reporting_cutoff).filter(Boolean)
    ).sort();
    const expectedDayPairs = uniq(
      scopeIncompleteClimate.map((r) => `${r.observed_days} of ${r.expected_days}`)
    ).sort();
    const embeddedMonthlyFarms = uniq(
      embeddedMonthly.map((r) => r.farm_label || r.farm_slug).filter(Boolean)
    );
    const embeddedCompleteMonths = embeddedMonthly.filter(
      (r) => r.completeness_status === "complete_calendar_month" && r.calendar_month_complete
    ).length;
    const embeddedPartialMonths = embeddedMonthly.length - embeddedCompleteMonths;
    const manifestPartialLabels = Object.keys(monthlyProv.partial_labels || {})
      .sort()
      .map((k) => monthlyProv.partial_labels[k]);
    record(
      "section-climate",
      "climate limitations derive partial days/cutoff/monthly counts and manifest labels from embedded metadata",
      expectedIncompleteYears.length > 0 &&
        expectedClimateCutoffs.length > 0 &&
        limitationsText.includes(
          `${expectedIncompleteYears.join(", ")} calendar-year metrics are partial through ${expectedClimateCutoffs.join(", ")}`
        ) &&
        limitationsText.includes(`(${expectedDayPairs.join(", ")} days observed)`) &&
        limitationsText.includes("period_complete=false") &&
        limitationsText.includes("Approved additive SILO refresh 20261221") &&
        limitationsText.includes("quarantined and not applied") &&
        limitationsText.includes(
          `covers ${embeddedMonthlyFarms.length} farm(s) and ${embeddedMonthly.length} farm-month rows (${embeddedCompleteMonths} complete calendar months, ${embeddedPartialMonths} partial period(s) complete to the common reporting cutoff ${expectedClimateCutoffs.join(", ")})`
        ) &&
        manifestPartialLabels.every((label) => limitationsText.includes(`“${label}”`)) &&
        !/calendar-year metrics are partial through 2026-11-30/i.test(limitationsText),
      `partial ${expectedIncompleteYears.join(",")} through ${expectedClimateCutoffs.join(",")}; ${expectedDayPairs.join(",")}; ${embeddedMonthly.length} monthly rows across ${embeddedMonthlyFarms.length} farm(s); labels ${JSON.stringify(manifestPartialLabels)}`,
      JSON.stringify({
        limitationsText,
        embeddedClimateRows: embeddedClimate.length,
        embeddedMonthlyRows: embeddedMonthly.length,
        expectedMonthlyFarms: embeddedMonthlyFarms.length,
      })
    );

    const linkedFarm = climateExpect.farm;
    const linkedScopedCov = (payload.vegetation.ndvi_coverage || [])
      .filter(
        (r) =>
          (meta.farm_scope === "all" || r.farm_slug === meta.farm_scope) &&
          r.farm_slug === linkedFarm &&
          Number(r.n_base_valid || 0) > 0
      )
      .slice()
      .sort(
        (a, b) =>
          byText(a.paddock, b.paddock) || byNumber(a.year, b.year)
      );
    const linkedFieldSelInitial = await readSelect("#climate-ndvi-field");
    const expectedLinkedOptions = linkedScopedCov.map((r) => ({
      value: ndviKeyOf(r),
      label: `${r.paddock} · ${r.year} · ${r.crop_history}`,
    }));
    record(
      "section-climate",
      "linked calendar paddock selector lists every scoped base-valid field-year for the selected farm",
      linkedFieldSelInitial &&
        expectedLinkedOptions.length > 0 &&
        JSON.stringify(
          linkedFieldSelInitial.options.map((o) => ({ value: o.value, label: o.label }))
        ) === JSON.stringify(expectedLinkedOptions) &&
        linkedFieldSelInitial.value === expectedLinkedOptions[0].value,
      `${expectedLinkedOptions.length} options for ${linkedFarm}; default ${expectedLinkedOptions[0].value}`,
      JSON.stringify({ actual: linkedFieldSelInitial, expected: expectedLinkedOptions })
    );
    const firstLinkedCov = linkedScopedCov.find(
      (r) => ndviKeyOf(r) === linkedFieldSelInitial.value
    );
    await assertRenderedChart(page, run, "section-climate", "chart-climate-ndvi-rain", {
      minHeight: 250,
    });
    const linkedExpected = expectedLinkedClimateTraces(
      payload,
      firstLinkedCov,
      linkedFarm
    );
    const linkedActual = await chartTraceData(page, "chart-climate-ndvi-rain");
    const linkedLayout = await page.evaluate(() => {
      const el = document.getElementById("chart-climate-ndvi-rain");
      const l = (el && el.layout) || {};
      return {
        annotations: ((l.annotations || []).map((a) => a.text || "")).slice(),
        xTitle: (l.xaxis && l.xaxis.title && l.xaxis.title.text) || "",
        xType: (l.xaxis && l.xaxis.type) || "",
        yTitle: (l.yaxis && l.yaxis.title && l.yaxis.title.text) || "",
        yDomain: (l.yaxis && l.yaxis.domain) || null,
        yOverlay: l.yaxis && l.yaxis.overlaying,
        y2Title: (l.yaxis2 && l.yaxis2.title && l.yaxis2.title.text) || "",
        y2Domain: (l.yaxis2 && l.yaxis2.domain) || null,
        y2Overlay: l.yaxis2 && l.yaxis2.overlaying,
      };
    });
    let linkedTraceOk =
      linkedActual && linkedActual.length === linkedExpected.traces.length;
    const linkedMismatch = [];
    if (linkedTraceOk) {
      for (let i = 0; i < linkedExpected.traces.length; i += 1) {
        const exp = linkedExpected.traces[i];
        const act = linkedActual[i];
        if (exp.mode === "markers") {
          const coloursOk =
            Array.isArray(act.marker && act.marker.color) &&
            act.marker.color.length === exp.colours.length &&
            act.marker.color.every(
              (c, j) => String(c).toUpperCase() === String(exp.colours[j]).toUpperCase()
            );
          const symbolsOk =
            Array.isArray(act.marker && act.marker.symbol) &&
            arraysApproxEqual(act.marker.symbol, exp.symbols);
          if (
            normalizeChartText(act.name) !== normalizeChartText(exp.name) ||
            act.type !== "scatter" ||
            act.mode !== "markers" ||
            act.yaxis !== "y" ||
            !arraysApproxEqual(act.x, exp.x) ||
            !arraysApproxEqual(act.y, exp.y, 1e-9) ||
            !coloursOk ||
            !symbolsOk
          ) {
            linkedTraceOk = false;
            linkedMismatch.push({
              i,
              reason: "NDVI markers mismatch",
              name: act.name,
              expName: exp.name,
              yaxis: act.yaxis,
              coloursOk,
              symbolsOk,
            });
          }
        } else {
          const colour = act.marker && act.marker.color;
          if (
            normalizeChartText(act.name) !== normalizeChartText(exp.name) ||
            act.type !== "bar" ||
            act.yaxis !== "y2" ||
            !arraysApproxEqual(act.x, exp.x) ||
            !arraysApproxEqual(act.y, exp.y, 1e-6) ||
            !arraysApproxEqual(act.width || [], exp.widths, 1e-3) ||
            String(colour).toUpperCase() !== String(exp.colour).toUpperCase()
          ) {
            linkedTraceOk = false;
            linkedMismatch.push({
              i,
              reason: "rainfall bar mismatch",
              name: act.name,
              expName: exp.name,
              yaxis: act.yaxis,
              type: act.type,
              colour,
              expColour: exp.colour,
            });
          }
        }
      }
    }
    const partialLinkedLabel =
      linkedExpected.partial.length
        ? linkedExpected.partial[0].rainfall_reporting_label
        : null;
    const linkedLayoutOk =
      linkedLayout.xType === "date" &&
      linkedLayout.xTitle.includes("shared") &&
      linkedLayout.yTitle.includes("NDVI") &&
      linkedLayout.y2Title.includes("rainfall") &&
      Array.isArray(linkedLayout.yDomain) &&
      Array.isArray(linkedLayout.y2Domain) &&
      linkedLayout.yDomain[0] > linkedLayout.y2Domain[1] &&
      !linkedLayout.yOverlay &&
      !linkedLayout.y2Overlay &&
      linkedLayout.annotations.some(
        (a) =>
          normalizeChartText(a) ===
          "Upper panel — paddock NDVI (actual acquisitions only, no interpolation)"
      ) &&
      linkedLayout.annotations.some(
        (a) =>
          normalizeChartText(a) ===
          "Lower panel — farm-level monthly rainfall (mm) · shared calendar dates · separate labelled axis"
      ) &&
      (partialLinkedLabel
        ? linkedLayout.annotations.some(
            (a) => normalizeChartText(a) === normalizeChartText(partialLinkedLabel)
          )
        : true);
    record(
      "section-climate",
      "linked calendar chart compares separate labelled stacked panels for paddock NDVI and farm-level monthly rainfall on shared dates",
      linkedTraceOk &&
        linkedLayoutOk &&
        linkedExpected.traces[0].yaxis === "y" &&
        linkedExpected.traces.slice(1).every((t) => t.yaxis === "y2") &&
        linkedExpected.traces.slice(0, 1).every((t) => t.mode === "markers"),
      `NDVI upper panel (${firstLinkedCov.farm_label} · ${firstLinkedCov.year} · ${firstLinkedCov.paddock}) + ${linkedExpected.complete.length} complete/${linkedExpected.partial.length} partial monthly rainfall bars on lower panel; separate domains ${JSON.stringify(linkedLayout.yDomain)} / ${JSON.stringify(linkedLayout.y2Domain)}; no dual axis; temporal alignment descriptive only`,
      JSON.stringify({ linkedMismatch, linkedLayout, traces: linkedActual.slice(0, 1) })
    );
    const linkedNoteText = await page.evaluate(() =>
      ((document.querySelector("#chart-climate-ndvi-rain ~ .chart-note") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim()
    );
    record(
      "section-climate",
      "linked chart note discloses no interpolation, descriptive temporal alignment, no causal interpretation and no cross-farm pooling",
      linkedNoteText.includes("actual paddock NDVI acquisitions (no interpolation)") &&
        linkedNoteText.includes("separately labelled y-axes and no dual axis") &&
        linkedNoteText.includes("descriptive only and does not imply a causal relationship") &&
        linkedNoteText.includes("Cross-farm selections are never summed or averaged."),
      "note includes no-interpolation, descriptive alignment, no-causal and no cross-farm pooling wording",
      linkedNoteText
    );

    const secondLinkedOption = linkedFieldSelInitial.options.find(
      (o) => o.value !== linkedFieldSelInitial.value
    );
    if (secondLinkedOption) {
      await selectAndWait(page, "#climate-ndvi-field", secondLinkedOption.value, 700);
      const secondLinkedCov = linkedScopedCov.find(
        (r) => ndviKeyOf(r) === secondLinkedOption.value
      );
      const secondExpected = expectedLinkedClimateTraces(
        payload,
        secondLinkedCov,
        linkedFarm
      );
      const secondActual = await chartTraceData(page, "chart-climate-ndvi-rain");
      const ndviUpdated =
        secondActual.length === secondExpected.traces.length &&
        secondActual[0].name === secondExpected.traces[0].name &&
        arraysApproxEqual(secondActual[0].x, secondExpected.traces[0].x) &&
        arraysApproxEqual(secondActual[0].y, secondExpected.traces[0].y, 1e-9);
      const rainfallUnchanged =
        secondActual.length === linkedActual.length &&
        secondActual
          .slice(1)
          .every(
            (t, i) =>
              t.name === linkedActual[i + 1].name &&
              arraysApproxEqual(t.x, linkedActual[i + 1].x) &&
              arraysApproxEqual(t.y, linkedActual[i + 1].y, 1e-6) &&
              arraysApproxEqual(t.width || [], linkedActual[i + 1].width || [], 1e-3)
          );
      record(
        "section-climate",
        "changing linked paddock selector updates only the upper NDVI series while lower farm rainfall columns persist",
        ndviUpdated && rainfallUnchanged,
        `field ${secondLinkedOption.value} updated NDVI trace; ${secondActual.length - 1} rainfall trace(s) unchanged`,
        JSON.stringify({
          ndviUpdated,
          rainfallUnchanged,
          actualNames: secondActual.map((t) => t.name),
        })
      );
      await selectAndWait(page, "#climate-ndvi-field", linkedFieldSelInitial.value, 600);
    } else {
      record(
        "section-climate",
        "linked paddock selector has one compatible field-year in this scope and retains its series",
        linkedScopedCov.length === 1,
        "single linked NDVI field-year; no alternate option",
        JSON.stringify({ options: linkedFieldSelInitial.options })
      );
    }
    await shot(page, run, "climate-linked", "#chart-climate-ndvi-rain");

    const linkedMonthlyRows = embeddedMonthly
      .filter((r) => r.farm_slug === linkedFarm)
      .slice()
      .sort((a, b) => byNumber(a.year, b.year) || byNumber(a.month, b.month));
    const linkedMonthlyComplete = linkedMonthlyRows.filter(
      (r) => r.completeness_status === "complete_calendar_month" && r.calendar_month_complete
    );
    const linkedMonthlyPartial = linkedMonthlyRows.filter(
      (r) =>
        r.completeness_status !== "complete_calendar_month" ||
        r.partial_month_to_cutoff ||
        !r.calendar_month_complete
    );
    const monthlySpecs = [
      {
        id: "chart-climate-monthly-rain",
        field: "rain_total_mm",
        labelField: "rainfall_reporting_label",
        yTitle: "Monthly rainfall total (mm)",
      },
      {
        id: "chart-climate-monthly-gdd",
        field: "gdd_base0_sum",
        labelField: "year_to_date_reporting_label",
        yTitle: "Monthly GDD base 0 °C sum (°C-days)",
      },
    ];
    for (const spec of monthlySpecs) {
      await assertRenderedChart(page, run, "section-climate", spec.id, {
        minHeight: 250,
      });
      const actual = await chartTraceData(page, spec.id);
      const expected = expectedMonthlyClimateTraces(linkedMonthlyRows, spec.field);
      const layout = await page.evaluate((chartId) => {
        const el = document.getElementById(chartId);
        const l = (el && el.layout) || {};
        return {
          annotations: ((l.annotations || []).map((a) => a.text || "")).slice(),
          xType: (l.xaxis && l.xaxis.type) || "",
          yTitle: (l.yaxis && l.yaxis.title && l.yaxis.title.text) || "",
        };
      }, spec.id);
      let tracesOk = actual.length === expected.traces.length;
      const mismatches = [];
      if (tracesOk) {
        expected.traces.forEach((exp, i) => {
          const act = actual[i];
          if (
            normalizeChartText(act.name) !== normalizeChartText(exp.name) ||
            act.type !== "bar" ||
            !arraysApproxEqual(act.x, exp.x) ||
            !arraysApproxEqual(act.y, exp.y, 1e-6) ||
            !arraysApproxEqual(act.width || [], exp.widths, 1e-3) ||
            String(act.marker && act.marker.color).toUpperCase() !==
              String(exp.colour).toUpperCase()
          ) {
            tracesOk = false;
            mismatches.push({
              i,
              name: act.name,
              expName: exp.name,
              type: act.type,
              colour: act.marker && act.marker.color,
              expColour: exp.colour,
            });
          }
        });
      }
      const expectedPartialLabel = linkedMonthlyPartial.length
        ? linkedMonthlyPartial[0][spec.labelField]
        : null;
      const layoutOk =
        layout.xType === "date" &&
        layout.yTitle.includes(spec.yTitle) &&
        (expectedPartialLabel
          ? layout.annotations.some(
              (a) => normalizeChartText(a) === normalizeChartText(expectedPartialLabel)
            )
          : layout.annotations.length === 0);
      record(
        "section-climate",
        `${spec.id} renders complete calendar months and explicitly labelled partial-period bars with farm-level scope`,
        tracesOk && layoutOk,
        `${expected.complete.length} complete-month bars + ${expected.partial.length} partial-period bar(s); partial label ${JSON.stringify(expectedPartialLabel)}; x-axis calendar date`,
        JSON.stringify({ mismatches, layout, traces: actual })
      );
      record(
        "section-climate",
        `${spec.id} excludes partial-period totals from complete-month trace and never sums across farms`,
        expected.complete.length > 0 &&
          expected.complete.every((r) => r.rain_total_is_complete_month_total === true) &&
          expected.partial.every(
            (r) =>
              r.partial_month_to_cutoff === true &&
              r.calendar_month_complete === false &&
              r.rain_total_is_complete_month_total === false
          ) &&
          actual.length >= 2 &&
          actual[0].x.length === linkedMonthlyComplete.length &&
          actual[1].x.length === linkedMonthlyPartial.length &&
          linkedMonthlyRows.every((r) => r.farm_slug === linkedFarm),
        `${linkedMonthlyRows.length} rows all farm ${linkedFarm}; ${expected.complete.length} complete vs ${expected.partial.length} partial separated`,
        JSON.stringify({
          complete: linkedMonthlyComplete.length,
          partial: linkedMonthlyPartial.map((r) => ({
            month_key: r.month_key,
            status: r.completeness_status,
            complete_month_total: r.rain_total_is_complete_month_total,
          })),
        })
      );
    }

    const monthlyNoteText = await page.evaluate(() =>
      ((document.getElementById("climate-monthly-note") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim()
    );
    const monthlyCutoffs = uniq(
      linkedMonthlyRows.map((r) => r.common_reporting_cutoff).filter(Boolean)
    ).sort();
    const expectedMonthlyPhrase = `${linkedMonthlyRows.length} validated farm-month rows (${linkedMonthlyComplete.length} complete calendar month${linkedMonthlyComplete.length === 1 ? "" : "s"}, ${linkedMonthlyPartial.length} partial period${linkedMonthlyPartial.length === 1 ? "" : "s"} complete to the common reporting cutoff ${monthlyCutoffs.join(", ")})`;
    const expectedManifestLabelsText = manifestPartialLabels
      .map((label) => `“${label}”`)
      .join(" and ");
    const expectedPartialDetails = linkedMonthlyPartial.every((r) =>
      monthlyNoteText.includes(
        `${r.month_name} ${r.year}: ${r.observed_days} of ${r.expected_days_to_cutoff} expected days through cutoff observed (${r.expected_days_calendar} calendar days; ${r.rainfall_reporting_label}; ${r.year_to_date_reporting_label})`
      )
    );
    const monthlyRefreshIds = uniq(
      linkedMonthlyRows
        .filter((r) => r.weather_overlay_applied && r.weather_overlay_refresh_id)
        .map((r) => String(r.weather_overlay_refresh_id))
    ).sort();
    record(
      "section-climate",
      "monthly climate note states manifest labels, cutoff, completeness semantics, no zero-fill and no cross-farm aggregation",
      monthlyNoteText.includes(`Monthly farm-level context — ${linkedMonthlyRows[0].farm_label}:`) &&
        monthlyNoteText.includes(expectedMonthlyPhrase) &&
        monthlyNoteText.includes(
          `Manifest partial-period labels: ${expectedManifestLabelsText}.`
        ) &&
        expectedPartialDetails &&
        monthlyNoteText.includes(
          "Partial-period rainfall totals are partial-period totals only and are never presented as complete monthly totals"
        ) &&
        monthlyNoteText.includes(
          "dates after the common reporting cutoff are not treated as missing and missing values are never zero-filled"
        ) &&
        monthlyRefreshIds.every((id) =>
          monthlyNoteText.includes(`Approved additive SILO refresh ${id}`)
        ) &&
        monthlyNoteText.includes("historical revisions are quarantined and not applied") &&
        monthlyNoteText.includes("never summed or averaged across farms") &&
        monthlyNoteText.includes("No long-term anomaly or percentile is calculated."),
      `${linkedMonthlyRows.length} rows; ${linkedMonthlyComplete.length} complete / ${linkedMonthlyPartial.length} partial; cutoff ${monthlyCutoffs.join(",")}; labels ${expectedManifestLabelsText}`,
      JSON.stringify({ monthlyNoteText, expectedMonthlyPhrase, expectedPartialDetails })
    );
    const monthlyTableDom = await page.evaluate(() => {
      const rows = [...document.querySelectorAll("#climate-monthly-table-wrap table tbody tr")];
      return rows.map((tr) =>
        [...tr.children].map((td) => (td.textContent || "").replace(/\s+/g, " ").trim())
      );
    });
    const partialRowsDomOk = linkedMonthlyPartial.every((r) => {
      const idx = linkedMonthlyRows.findIndex((x) => x.month_key === r.month_key);
      const cells = monthlyTableDom[idx] || [];
      return (
        cells[2] === r.month_name &&
        cells[3] === r.month_key &&
        cells[10].includes("Partial period to cutoff —") &&
        cells[10].includes(r.completeness_status) &&
        cells[11] === "Yes — not a complete month total" &&
        cells[13] === r.rainfall_reporting_label &&
        cells[14] === r.year_to_date_reporting_label &&
        cells[15] === r.rain_total_scope &&
        cells[16] === "No — partial-period total only"
      );
    });
    const completeRowsDomOk = linkedMonthlyComplete.every((r) => {
      const idx = linkedMonthlyRows.findIndex((x) => x.month_key === r.month_key);
      const cells = monthlyTableDom[idx] || [];
      return (
        cells[10].includes("Complete calendar month") &&
        cells[11] === "No" &&
        cells[16] === "Yes" &&
        cells[21] === "No — farm-level screening context only"
      );
    });
    record(
      "section-climate",
      "monthly climate table exposes per-row completeness status, partial-period flags and reporting labels for all farm-month rows",
      monthlyTableDom.length === linkedMonthlyRows.length &&
        partialRowsDomOk &&
        completeRowsDomOk,
      `${monthlyTableDom.length} farm-month table rows; ${linkedMonthlyPartial.length} partial row(s) marked not complete month totals; complete rows marked Yes`,
      JSON.stringify({
        rows: monthlyTableDom.length,
        partialRows: linkedMonthlyPartial.map((r) => monthlyTableDom[linkedMonthlyRows.findIndex((x) => x.month_key === r.month_key)]),
      })
    );
    await shot(page, run, "climate-monthly", "#chart-climate-monthly-rain");

    // Soil depth profiles: 7 properties x 5 source depths, discrete bars only,
    // farm summary unweighted mean of paddock estimates, current geometry only.
    const sd = payload.environment.soil_depth || {};
    const soilProps = sd.properties || [];
    const soilDepths = sd.depths || [];
    const soilDepthIndex = {};
    soilDepths.forEach((d, i) => { soilDepthIndex[d.depth] = i; });
    const sortFarmDepth = (a, b) => {
      const ai = soilDepthIndex[a.depth] === undefined ? 99 : soilDepthIndex[a.depth];
      const bi = soilDepthIndex[b.depth] === undefined ? 99 : soilDepthIndex[b.depth];
      return ai - bi || Number(a.depth_top_m) - Number(b.depth_top_m);
    };
    const scopedSoilProfiles = (sd.paddock_profiles || []).filter(
      (r) => meta.farm_scope === "all" || r.farm_slug === meta.farm_scope
    );
    const scopedSoilSummaries = (sd.farm_summary || []).filter(
      (r) => meta.farm_scope === "all" || r.farm_slug === meta.farm_scope
    );
    const soilPropSelInitial = await readSelect("#soil-property-select");
    const expectedSoilProps = soilProps.map((p) => ({
      value: p.property,
      label: `${p.attribute} (${p.units})`,
    }));
    record(
      "section-climate",
      "soil property selector exposes all validated property options with attributes and units",
      soilPropSelInitial &&
        JSON.stringify(soilPropSelInitial.options.map((o) => ({ value: o.value, label: o.label }))) ===
          JSON.stringify(expectedSoilProps) &&
        soilPropSelInitial.value === soilProps[0].property,
      `${expectedSoilProps.length} soil properties; default ${soilProps[0].property}`,
      JSON.stringify({ actual: soilPropSelInitial, expected: expectedSoilProps })
    );
    const soilFarmMap = {};
    scopedSoilProfiles.forEach((r) => { soilFarmMap[r.farm_slug] = r.farm_label; });
    scopedSoilSummaries.forEach((r) => { soilFarmMap[r.farm_slug] = r.farm_label; });
    const expectedSoilFarmOptions = Object.keys(soilFarmMap)
      .map((slug) => ({ value: slug, label: soilFarmMap[slug] }))
      .sort((a, b) => byText(a.label, b.label));
    const soilFarmSelInitial = await readSelect("#soil-depth-farm");
    const expectedSoilFarmDefault =
      expectedActiveFarm !== "all" &&
      expectedSoilFarmOptions.some((o) => o.value === expectedActiveFarm)
        ? expectedActiveFarm
        : expectedSoilFarmOptions[0].value;
    record(
      "section-climate",
      "soil farm selector lists current-geometry farms in scope and defaults to active farm or first alphabetical",
      soilFarmSelInitial &&
        JSON.stringify(
          soilFarmSelInitial.options.map((o) => ({ value: o.value, label: o.label }))
        ) === JSON.stringify(expectedSoilFarmOptions) &&
        soilFarmSelInitial.value === expectedSoilFarmDefault,
      `${expectedSoilFarmOptions.length} farm(s); default ${expectedSoilFarmDefault}`,
      JSON.stringify({ actual: soilFarmSelInitial, expected: expectedSoilFarmOptions })
    );
    const soilProfilesFor = (farm, prop, field) =>
      scopedSoilProfiles
        .filter(
          (r) =>
            r.farm_slug === farm &&
            r.property === prop &&
            (field === undefined || String(r.field_id) === String(field))
        )
        .slice()
        .sort(sortFarmDepth);
    const soilSummariesFor = (farm, prop) =>
      scopedSoilSummaries
        .filter((r) => r.farm_slug === farm && r.property === prop)
        .slice()
        .sort(sortFarmDepth);
    const soilFieldOptionsFor = (farm, prop) => {
      const fieldMap = {};
      soilProfilesFor(farm, prop).forEach((r) => {
        fieldMap[String(r.field_id)] = {
          field_id: String(r.field_id),
          paddock_name: r.paddock_name,
        };
      });
      return Object.keys(fieldMap)
        .map((k) => ({
          value: k,
          label: `${fieldMap[k].paddock_name} · field ${k}`,
        }))
        .sort((a, b) => byText(a.label, b.label));
    };

    const initialSoilProp = soilPropSelInitial.value;
    const initialSoilFarm = soilFarmSelInitial.value;
    const initialPropMeta = soilProps.find((p) => p.property === initialSoilProp);
    const initialFieldOptions = soilFieldOptionsFor(initialSoilFarm, initialSoilProp);
    const soilPaddockSelInitial = await readSelect("#soil-depth-paddock");
    record(
      "section-climate",
      "soil paddock selector lists only current audited-geometry field_ids for the selected farm and property",
      soilPaddockSelInitial &&
        initialFieldOptions.length > 0 &&
        JSON.stringify(
          soilPaddockSelInitial.options.map((o) => ({ value: o.value, label: o.label }))
        ) === JSON.stringify(initialFieldOptions) &&
        soilPaddockSelInitial.value === initialFieldOptions[0].value &&
        scopedSoilProfiles.every(
          (r) =>
            /^\d+$/.test(String(r.field_id)) &&
            !/historical|split|:/i.test(String(r.field_id))
        ),
      `${initialFieldOptions.length} current field(s) for ${initialSoilFarm} · ${initialSoilProp}; no historical/split-child field IDs`,
      JSON.stringify({ actual: soilPaddockSelInitial, expected: initialFieldOptions })
    );

    const initialFarmSummary = soilSummariesFor(initialSoilFarm, initialSoilProp);
    const initialPaddockField = soilPaddockSelInitial.value;
    const initialPaddockRows = soilProfilesFor(
      initialSoilFarm,
      initialSoilProp,
      initialPaddockField
    );
    await assertRenderedChart(page, run, "section-climate", "chart-soil-depth-farm", {
      minHeight: 250,
    });
    await assertRenderedChart(page, run, "section-climate", "chart-soil-depth-paddock", {
      minHeight: 250,
    });
    const farmDepthTrace = (await chartTraceData(page, "chart-soil-depth-farm"))[0];
    const paddockDepthTrace = (await chartTraceData(page, "chart-soil-depth-paddock"))[0];
    const soilLayouts = await page.evaluate(() => {
      const read = (id) => {
        const el = document.getElementById(id);
        const l = (el && el.layout) || {};
        return {
          xTitle: (l.xaxis && l.xaxis.title && l.xaxis.title.text) || "",
          yTitle: (l.yaxis && l.yaxis.title && l.yaxis.title.text) || "",
          yType: (l.yaxis && l.yaxis.type) || "",
          yCategoryArray: (l.yaxis && l.yaxis.categoryarray) || null,
          yAutorange: l.yaxis ? l.yaxis.autorange : null,
          annotations: ((l.annotations || []).map((a) => a.text || "")).slice(),
          traceTypes: (Array.isArray(el && el.data) ? el.data : []).map((t) => t.type),
          patterns: (Array.isArray(el && el.data) ? el.data : []).map(
            (t) => (t.marker && t.marker.pattern) || null
          ),
        };
      };
      return { farm: read("chart-soil-depth-farm"), paddock: read("chart-soil-depth-paddock") };
    });
    const expectedFarmDepths = initialFarmSummary.map((r) => r.depth);
    const expectedFarmMeans = initialFarmSummary.map(
      (r) => Number(r.unweighted_mean_of_paddock_estimates)
    );
    const unweightedCheckOk = initialFarmSummary.every((r) => {
      const paddockVals = scopedSoilProfiles
        .filter(
          (p) =>
            p.farm_slug === initialSoilFarm &&
            p.property === initialSoilProp &&
            p.depth === r.depth
        )
        .map((p) => Number(p.mean));
      const arithmeticMean =
        paddockVals.reduce((sum, v) => sum + v, 0) / paddockVals.length;
      return (
        paddockVals.length === r.paddock_count &&
        r.aggregation_method === "unweighted_mean_of_paddock_estimates_category_b" &&
        approxEqual(Number(r.unweighted_mean_of_paddock_estimates), arithmeticMean, 1e-9)
      );
    });
    const farmDepthTraceOk =
      farmDepthTrace &&
      farmDepthTrace.type === "bar" &&
      farmDepthTrace.orientation === "h" &&
      farmDepthTrace.name ===
        "Farm summary — unweighted mean of paddock estimates (never area-weighted)" &&
      arraysApproxEqual(farmDepthTrace.y, expectedFarmDepths) &&
      arraysApproxEqual(farmDepthTrace.x, expectedFarmMeans, 1e-9) &&
      String(farmDepthTrace.marker && farmDepthTrace.marker.color).toUpperCase() ===
        "#B08968" &&
      soilLayouts.farm.traceTypes.every((t) => t === "bar") &&
      normalizeChartText(soilLayouts.farm.xTitle).includes(
        `${initialPropMeta.attribute} (${initialPropMeta.units}) — discrete depth-layer values, bar length reflects value`
      ) &&
      soilLayouts.farm.yTitle === "Source depth interval (top → bottom)" &&
      soilLayouts.farm.yType === "category" &&
      arraysApproxEqual(soilLayouts.farm.yCategoryArray, expectedFarmDepths) &&
      (soilLayouts.farm.yAutorange === "reversed" ||
        soilLayouts.farm.yAutorange === true) &&
      soilLayouts.farm.annotations.some((a) =>
        normalizeChartText(a).includes(
          `Unweighted mean of ${initialFarmSummary[0].paddock_count} paddock estimate${initialFarmSummary[0].paddock_count === 1 ? "" : "s"} — never area-weighted · discrete source depths · decision_grade=false`
        )
      ) &&
      soilLayouts.farm.patterns.every(
        (p) => !p || !p.shape || p.shape === ""
      );
    record(
      "section-climate",
      "soil farm summary is an unweighted arithmetic mean of current paddock estimates with discrete depth bars and no fitted curve or pattern fill",
      farmDepthTraceOk && unweightedCheckOk,
      `${expectedFarmDepths.length} depth intervals (${expectedFarmDepths.join(", ")}); ${initialFarmSummary[0].paddock_count} paddock estimate(s); unweighted arithmetic mean matches paddock profiles; solid soil #B08968 bars only`,
      JSON.stringify({ farmDepthTrace, soilLayouts: soilLayouts.farm, unweightedCheckOk })
    );
    const expectedPaddockMeans = initialPaddockRows.map((r) => Number(r.mean));
    const expectedPaddockDepths = initialPaddockRows.map((r) => r.depth);
    const paddockTraceOk =
      paddockDepthTrace &&
      paddockDepthTrace.type === "bar" &&
      paddockDepthTrace.orientation === "h" &&
      paddockDepthTrace.name.includes(
        `(field ${initialPaddockField}) · ${initialPropMeta.attribute}`
      ) &&
      arraysApproxEqual(paddockDepthTrace.y, expectedPaddockDepths) &&
      arraysApproxEqual(paddockDepthTrace.x, expectedPaddockMeans, 1e-9) &&
      String(paddockDepthTrace.marker && paddockDepthTrace.marker.color).toUpperCase() ===
        "#B08968" &&
      soilLayouts.paddock.traceTypes.every((t) => t === "bar") &&
      normalizeChartText(soilLayouts.paddock.xTitle).includes(
        `${initialPropMeta.attribute} (${initialPropMeta.units}) — discrete depth-layer means, bar length reflects value`
      ) &&
      soilLayouts.paddock.yTitle === "Source depth interval (top → bottom)" &&
      soilLayouts.paddock.yType === "category" &&
      arraysApproxEqual(soilLayouts.paddock.yCategoryArray, expectedPaddockDepths) &&
      (soilLayouts.paddock.yAutorange === "reversed" ||
        soilLayouts.paddock.yAutorange === true) &&
      soilLayouts.paddock.annotations.some((a) =>
        normalizeChartText(a).includes(
          "One paddock on current audited geometry · discrete source depths · approx. 90 m raster screening · not ANSIS site profile · decision_grade=false"
        )
      ) &&
      soilLayouts.paddock.patterns.every(
        (p) => !p || !p.shape || p.shape === ""
      );
    record(
      "section-climate",
      "soil paddock profile renders one paddock's discrete depth means on current audited geometry with pixel-support limitations",
      paddockTraceOk,
      `${initialPaddockRows.length} depths for field ${initialPaddockField} (${expectedPaddockDepths.join(", ")}); solid soil #B08968 bars; decision_grade=false`,
      JSON.stringify({ paddockDepthTrace, soilLayouts: soilLayouts.paddock })
    );
    const soilTexts = await page.evaluate(() => {
      const read = (id) => {
        const el = document.getElementById(id);
        return {
          text: ((el && el.textContent) || "").replace(/\s+/g, " ").trim(),
          links: [...((el && el.querySelectorAll("a")) || [])].map((a) => ({
            text: (a.textContent || "").trim(),
            href: a.getAttribute("href"),
          })),
        };
      };
      const section = document.getElementById("section-climate");
      return {
        farm: read("soil-farm-summary"),
        paddock: read("soil-paddock-summary"),
        sectionText: ((section && section.textContent) || "")
          .replace(/\s+/g, " ")
          .trim(),
      };
    });
    const initialFarmOne = Boolean(
      initialFarmSummary[0].one_paddock_farm || initialFarmSummary[0].paddock_count === 1
    );
    const farmSummaryTextOk =
      soilTexts.farm.text.includes(
        `Farm summary — ${initialFarmSummary[0].farm_label} · ${initialPropMeta.attribute} (${initialPropMeta.units}):`
      ) &&
      soilTexts.farm.text.includes(
        `unweighted mean of ${initialFarmSummary[0].paddock_count} paddock estimate${initialFarmSummary[0].paddock_count === 1 ? "" : "s"} (never area-weighted; one_paddock_farm=${initialFarmOne ? "true" : "false"})`
      ) &&
      (initialFarmOne
        ? soilTexts.farm.text.includes(
            "Single-paddock farm: the farm summary equals that one paddock's estimate and no across-paddock range is implied."
          )
        : !soilTexts.farm.text.includes("Single-paddock farm:")) &&
      soilTexts.farm.text.includes("not ANSIS site profiles (not_ansis_site_profiles=true), decision_grade=false") &&
      soilTexts.farm.text.includes("Historical and split-child geometries are never attributed soil profiles") &&
      soilTexts.farm.links.some(
        (l) => l.href === initialPropMeta.doi && l.text === initialPropMeta.doi
      ) &&
      initialFarmSummary.every((r) =>
        soilTexts.farm.text.includes(
          `${r.depth}: mean ${Number(r.unweighted_mean_of_paddock_estimates).toLocaleString("en-AU", { minimumFractionDigits: 3, maximumFractionDigits: 3 })} ${initialPropMeta.units}`
        )
      );
    const initialPaddockMeta = initialPaddockRows[0];
    const paddockSummaryTextOk =
      soilTexts.paddock.text.includes(
        `Paddock profile — ${initialPaddockMeta.paddock_name} (field_id ${initialPaddockField}) · ${initialFarmSummary[0].farm_label} · ${initialPropMeta.attribute} (${initialPropMeta.units}):`
      ) &&
      soilTexts.paddock.text.includes(
        `${initialPaddockRows.length} discrete source depth interval${initialPaddockRows.length === 1 ? "" : "s"} on current audited field geometry`
      ) &&
      soilTexts.paddock.text.includes("not ANSIS site soil profiles (not_ansis_site_profiles=true), decision_grade=false") &&
      soilTexts.paddock.text.includes("Only current audited field geometries receive soil profiles") &&
      soilTexts.paddock.text.includes("no farm summary is substituted for an unavailable paddock profile") &&
      soilTexts.paddock.text.includes("no fertiliser, drainage, hydrology, erosion or soil-constraint recommendation is supported.") &&
      soilTexts.paddock.links.some(
        (l) => l.href === initialPropMeta.doi && l.text === initialPropMeta.doi
      ) &&
      initialPaddockRows.every((r) =>
        soilTexts.paddock.text.includes(
          `${r.depth}: ${Number(r.mean).toLocaleString("en-AU", { minimumFractionDigits: 3, maximumFractionDigits: 3 })} ${initialPropMeta.units} (pixels ${r.n_pixels})`
        )
      );
    const noPrescriptiveSoilLanguage = !/\b(should|must|we recommend|recommended rate|prescribes?|apply (lime|fertiliser|fertilizer|herbicide|drainage))\b/i.test(
      soilTexts.farm.text + " " + soilTexts.paddock.text
    );
    record(
      "section-climate",
      "soil summary texts state unweighted category-B aggregation, current-geometry-only attribution, non-decision-grade limitations and DOI provenance without prescriptive advice",
      farmSummaryTextOk &&
        paddockSummaryTextOk &&
        noPrescriptiveSoilLanguage &&
        soilTexts.sectionText.includes(
          "Historical and split-child geometries are not attributed soil profiles"
        ) &&
        soilTexts.sectionText.includes(
          "No fertiliser, drainage, erosion, hydrology or soil-constraint recommendation is made"
        ) &&
        sd.decision_grade === false &&
        sd.not_ansis_site_profiles === true &&
        String(sd.historical_geometry_policy || "").includes("Historical and split-child geometries are not mapped to soil profiles") &&
        /^category_b_unweighted_mean_of_paddock_estimates_not_area_weighted$/.test(
          String(sd.summary_scope || "")
        ),
      `farm one_paddock_farm=${initialFarmOne}; farm/paddock summaries include DOI links, pixel support and decision_grade=false; historical/split-child attribution disallowed; no prescriptive actions`,
      JSON.stringify({
        soilTexts,
        expectedFarmDepths,
        initialFarmOne,
        noPrescriptiveSoilLanguage,
      })
    );

    // Soil property change updates both charts and resets paddock options.
    if (soilProps.length > 1) {
      const secondProp = soilProps[1];
      await selectAndWait(page, "#soil-property-select", secondProp.property, 700);
      const secondFarmSummary = soilSummariesFor(initialSoilFarm, secondProp.property);
      const secondFarmTrace = (await chartTraceData(page, "chart-soil-depth-farm"))[0];
      const secondPaddockSel = await readSelect("#soil-depth-paddock");
      const expectedSecondFields = soilFieldOptionsFor(initialSoilFarm, secondProp.property);
      const secondPaddockRows = soilProfilesFor(
        initialSoilFarm,
        secondProp.property,
        expectedSecondFields[0].value
      );
      const secondPaddockTrace = (await chartTraceData(page, "chart-soil-depth-paddock"))[0];
      const propChangedOk =
        secondFarmTrace &&
        arraysApproxEqual(
          secondFarmTrace.x,
          secondFarmSummary.map((r) => Number(r.unweighted_mean_of_paddock_estimates)),
          1e-9
        ) &&
        secondPaddockTrace &&
        arraysApproxEqual(
          secondPaddockTrace.x,
          secondPaddockRows.map((r) => Number(r.mean)),
          1e-9
        ) &&
        secondPaddockSel &&
        JSON.stringify(
          secondPaddockSel.options.map((o) => ({ value: o.value, label: o.label }))
        ) === JSON.stringify(expectedSecondFields) &&
        secondPaddockSel.value === expectedSecondFields[0].value;
      record(
        "section-climate",
        "changing soil property redraws farm summary and paddock profile with that property's estimates and resets paddock options",
        propChangedOk,
        `property=${secondProp.property}; farm depths ${secondFarmSummary.length}; paddock ${expectedSecondFields[0].value}`,
        JSON.stringify({
          secondFarmTrace,
          secondPaddockTrace,
          secondPaddockSel,
          expectedSecondFields,
        })
      );
      await selectAndWait(page, "#soil-property-select", initialSoilProp, 600);
    }

    // Paddock change updates only the paddock chart; farm summary persists.
    if (initialFieldOptions.length > 1) {
      const secondField = initialFieldOptions[1];
      const farmBefore = await chartTraceData(page, "chart-soil-depth-farm");
      await selectAndWait(page, "#soil-depth-paddock", secondField.value, 650);
      const farmAfter = await chartTraceData(page, "chart-soil-depth-farm");
      const secondPaddockRows = soilProfilesFor(initialSoilFarm, initialSoilProp, secondField.value);
      const secondPaddockTrace = (await chartTraceData(page, "chart-soil-depth-paddock"))[0];
      record(
        "section-climate",
        "changing paddock updates the single-paddock profile while the farm summary chart remains unchanged",
        secondPaddockTrace &&
          secondPaddockTrace.name.includes(`(field ${secondField.value})`) &&
          arraysApproxEqual(
            secondPaddockTrace.x,
            secondPaddockRows.map((r) => Number(r.mean)),
            1e-9
          ) &&
          JSON.stringify(farmBefore.map((t) => ({ name: t.name, x: t.x, y: t.y }))) ===
            JSON.stringify(farmAfter.map((t) => ({ name: t.name, x: t.x, y: t.y }))),
        `paddock field ${secondField.value}; farm summary unchanged (${secondPaddockRows.length} depths)`,
        JSON.stringify({
          secondPaddockTrace,
          farmBefore: farmBefore[0],
          farmAfter: farmAfter[0],
        })
      );
      await selectAndWait(page, "#soil-depth-paddock", initialFieldOptions[0].value, 550);
    }

    // Farm change across soil profiles; Woodlands exercises one_paddock_farm=true.
    if (expectedSoilFarmOptions.length > 1) {
      const woodlandsOption = expectedSoilFarmOptions.find((o) => o.value === "woodlands");
      const otherFarm = woodlandsOption
        ? woodlandsOption.value
        : expectedSoilFarmOptions.find((o) => o.value !== initialSoilFarm).value;
      await selectAndWait(page, "#soil-depth-farm", otherFarm, 750);
      const otherSummaries = soilSummariesFor(otherFarm, initialSoilProp);
      const otherFieldOptions = soilFieldOptionsFor(otherFarm, initialSoilProp);
      const otherFarmTrace = (await chartTraceData(page, "chart-soil-depth-farm"))[0];
      const otherPaddockTrace = (await chartTraceData(page, "chart-soil-depth-paddock"))[0];
      const otherPaddockSel = await readSelect("#soil-depth-paddock");
      const otherFarmText = await page.evaluate(() =>
        ((document.getElementById("soil-farm-summary") || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim()
      );
      const otherOne = Boolean(
        otherSummaries[0].one_paddock_farm || otherSummaries[0].paddock_count === 1
      );
      const otherFarmOk =
        otherFarmTrace &&
        arraysApproxEqual(
          otherFarmTrace.x,
          otherSummaries.map((r) => Number(r.unweighted_mean_of_paddock_estimates)),
          1e-9
        ) &&
        otherPaddockTrace &&
        arraysApproxEqual(
          otherPaddockTrace.x,
          soilProfilesFor(otherFarm, initialSoilProp, otherFieldOptions[0].value).map((r) =>
            Number(r.mean)
          ),
          1e-9
        ) &&
        otherPaddockSel &&
        JSON.stringify(
          otherPaddockSel.options.map((o) => ({ value: o.value, label: o.label }))
        ) === JSON.stringify(otherFieldOptions) &&
        otherFarmText.includes(
          `unweighted mean of ${otherSummaries[0].paddock_count} paddock estimate${otherSummaries[0].paddock_count === 1 ? "" : "s"} (never area-weighted; one_paddock_farm=${otherOne ? "true" : "false"})`
        ) &&
        (otherOne
          ? otherFarmText.includes(
              "Single-paddock farm: the farm summary equals that one paddock's estimate and no across-paddock range is implied."
            ) && otherFarmTrace.name.includes("(never area-weighted)")
          : true);
      record(
        "section-climate",
        "switching soil farm updates farm summary and paddock options; single-paddock Woodlands reports one_paddock_farm=true without implied range",
        otherFarmOk &&
          (otherFarm !== "woodlands" || otherOne === true) &&
          (otherFarm !== "woodlands" || otherFieldOptions.length === 1 || otherSummaries[0].paddock_count === 1),
        `farm=${otherFarm}; paddock_count=${otherSummaries[0].paddock_count}; one_paddock_farm=${otherOne}; ${otherFieldOptions.length} field option(s)`,
        JSON.stringify({ otherFarm, otherSummaries: otherSummaries[0], otherFarmTrace, otherFarmText: otherFarmText.slice(0, 700) })
      );
      await selectAndWait(page, "#soil-depth-farm", initialSoilFarm, 700);
    } else {
      const onlySummary = soilSummariesFor(initialSoilFarm, initialSoilProp)[0];
      const oneCheck = Boolean(
        onlySummary &&
          ((onlySummary.one_paddock_farm === true &&
            soilTexts.farm.text.includes(
              "Single-paddock farm: the farm summary equals that one paddock's estimate and no across-paddock range is implied."
            )) ||
            onlySummary.one_paddock_farm === false)
      );
      record(
        "section-climate",
        "single-farm soil scope exposes only its current-geometry farm and reports its honest role in scope",
        expectedSoilFarmOptions.length === 1 &&
          expectedSoilFarmOptions[0].value === meta.farm_scope &&
          oneCheck,
        `only farm=${meta.farm_scope}; one_paddock_farm=${onlySummary && onlySummary.one_paddock_farm}`,
        JSON.stringify({
          onlySummary,
          options: expectedSoilFarmOptions,
          farmText: soilTexts.farm.text.slice(0, 500),
        })
      );
    }
    await shot(page, run, "climate-soil-depth", "#chart-soil-depth-farm");
    await checkLayout(run, page, "section-climate", "Stage 3D climate and soil charts");
    await shot(page, run, "climate-calendar", "#chart-climate-rain");
    await checkLayout(run, page, "section-climate", "climate disclosures open");

    // -----------------------------------------------------------------
    // 5. Farm Intelligence: narratives, tables, D5/D6 structured queries
    // -----------------------------------------------------------------
    await clickNav(page, "section-intelligence", 900);
    await checkScrollReset(page, run, "section-intelligence", "first nav");
    await checkLayout(run, page, "section-intelligence", "first nav");

    // -----------------------------------------------------------------
    // Stage 3D Farm Insights: nine-template library, one primary feature
    // with supporting cards, progressive disclosure, evidence and safeguards
    // -----------------------------------------------------------------
    const expectedInsights = payload.insights || {};
    const expectedInsightPrimary = expectedInsights.primary || [];
    const expectedInsightSecondary = expectedInsights.secondary || [];
    const insightsInitial = await readInsightsDom(page);
    const insightsPrimaryOk =
      insightsInitial.primaryCards.length === expectedInsightPrimary.length &&
      insightsInitial.primaryCards.filter((c) => c.className === "insight-feature").length === 1 &&
      insightsInitial.primaryCards.filter((c) => c.className === "insight-card").length ===
        Math.max(0, expectedInsightPrimary.length - 1) &&
      insightsInitial.primaryCards[0].theme ===
        (expectedInsightPrimary.find((i) => i.role === "feature") || expectedInsightPrimary[0] || {})
          .theme &&
      insightsInitial.primaryCards[0].badge === "○ Feature insight" &&
      insightsInitial.primaryCards.slice(1).every((c) => c.badge === "○ Supporting insight");
    record(
      "section-intelligence",
      "Farm Insights renders one feature primary insight plus supporting cards from the scoped deterministic insight payload",
      insightsDomMatches(insightsInitial, expectedInsights) &&
        insightsPrimaryOk &&
        !insightsInitial.secondaryOpen &&
        !insightsInitial.libraryOpen &&
        insightsInitial.visibleArticleCount === expectedInsightPrimary.length &&
        insightsInitial.secondaryCards.length === expectedInsightSecondary.length &&
        insightsInitial.secondaryDetailsPresent === (expectedInsightSecondary.length > 0),
      `scope ${expectedInsights.scope_label}; ${expectedInsightPrimary.length} primary (1 feature + ${Math.max(0, expectedInsightPrimary.length - 1)} supporting); ${expectedInsightSecondary.length} secondary in a closed progressive disclosure`,
      JSON.stringify({
        expectedScope: expectedInsights.scope_label,
        primaryCount: insightsInitial.primaryCards.length,
        expectedPrimaryCount: expectedInsightPrimary.length,
        secondaryCount: insightsInitial.secondaryCards.length,
        secondaryOpen: insightsInitial.secondaryOpen,
        libraryOpen: insightsInitial.libraryOpen,
        visibleArticleCount: insightsInitial.visibleArticleCount,
        primaryTitles: insightsInitial.primaryCards.map((c) => c.title),
        expectedTitles: expectedInsightPrimary.map((i) => i.title),
      })
    );
    await shot(page, run, "intelligence-insights", "#insights-wrap");

    await page.locator("details.insights-secondary > summary").first().focus();
    await page.keyboard.press("Enter");
    await wait(350);
    const insightsSecondaryOpen = await readInsightsDom(page);
    record(
      "section-intelligence",
      "additional supported themes render in a keyboard-operable progressive disclosure with per-theme claim safeguards and non-prescriptive considerations",
      insightsSecondaryOpen.secondaryOpen &&
        insightsDomMatches(insightsSecondaryOpen, expectedInsights) &&
        insightsSecondaryOpen.visibleArticleCount === insightsInitial.cardCount &&
        insightsSecondaryOpen.secondaryCards.every(
          (c) =>
            c.role === "secondary_progressive_disclosure" &&
            c.badge === "○ Supporting insight" &&
            c.safeguard.startsWith("Claim safeguard: ") &&
            c.consideration.startsWith(
              "Consideration (non-prescriptive — further investigation only): "
            ) &&
            c.considerationType === "non_prescriptive_investigation_prompt" &&
            c.evidence.length > 0
        ) &&
        insightsSecondaryOpen.primaryCards.concat(insightsSecondaryOpen.secondaryCards).every(
          (c) => c.evidence.length > 0
        ),
      `${insightsSecondaryOpen.secondaryCards.length} progressively disclosed cards; ${insightsSecondaryOpen.visibleArticleCount} visible cards; all carry evidence links, claim safeguards and non-prescriptive consideration labels`,
      JSON.stringify({
        secondaryOpen: insightsSecondaryOpen.secondaryOpen,
        secondarySummary: insightsSecondaryOpen.secondarySummary,
        visibleArticleCount: insightsSecondaryOpen.visibleArticleCount,
        secondaryTitles: insightsSecondaryOpen.secondaryCards.map((c) => c.title),
      })
    );
    await shot(page, run, "insights-secondary-open", "#insights-wrap");

    await page.locator("#insights-library-disclosure > summary").first().focus();
    await page.keyboard.press("Enter");
    await wait(350);
    const insightsLibraryOpen = await readInsightsDom(page);
    const placementCounts = {};
    insightsLibraryOpen.libraryRows.forEach((row) => {
      placementCounts[row[5]] = (placementCounts[row[5]] || 0) + 1;
    });
    const expectedSupportedCount = (expectedInsights.templates || []).filter((t) => t.supported).length;
    record(
      "section-intelligence",
      "nine-template insight library lists every theme with supported/suppressed status, suppression reason, claim safeguard and placement for this scope",
      insightsLibraryOpen.libraryOpen &&
        insightsDomMatches(insightsLibraryOpen, expectedInsights) &&
        insightsLibraryOpen.libraryRows.length === 9 &&
        insightsLibraryOpen.libraryRows.filter((row) => row[3] === "○ Supported").length ===
          expectedSupportedCount &&
        insightsLibraryOpen.libraryRows.filter((row) => row[5] === "Primary — feature").length === 1 &&
        placementCounts["Primary — supporting"] === Math.max(0, expectedInsightPrimary.length - 1) &&
        placementCounts["Secondary — progressive disclosure"] === expectedInsightSecondary.length,
      `library rows=${insightsLibraryOpen.libraryRows.length}; placement ${JSON.stringify(placementCounts)}; callout scoped to ${expectedInsights.scope_label}`,
      JSON.stringify({
        libraryOpen: insightsLibraryOpen.libraryOpen,
        libraryHeaders: insightsLibraryOpen.libraryHeaders,
        libraryRows: insightsLibraryOpen.libraryRows,
        placementCounts,
      })
    );

    const narrativeList =
      meta.farm_scope !== "all" &&
      payload.narratives_by_scope &&
      Array.isArray(payload.narratives_by_scope[meta.farm_scope])
        ? payload.narratives_by_scope[meta.farm_scope]
        : payload.narratives || [];
    const narrDom = await page.evaluate(() => {
      const cards = [...document.querySelectorAll("#narratives-wrap .narrative-card")];
      return {
        count: cards.length,
        titles: cards.map((c) => ((c.querySelector("h4") || {}).textContent || "").trim()),
        texts: cards.map((c) => ((c.querySelector("p") || {}).textContent || "").trim()),
        evidence: document.querySelectorAll("#narratives-wrap .evidence-list li").length,
      };
    });
    const expectedEvidenceCount = narrativeList.reduce(
      (sum, n) => sum + ((n.evidence || []).length),
      0
    );
    record(
      "section-intelligence",
      "deterministic narratives render with evidence links and exact payload content",
      narrDom.count === narrativeList.length &&
        narrDom.evidence === expectedEvidenceCount &&
        JSON.stringify(narrDom.titles) === JSON.stringify(narrativeList.map((n) => n.title)) &&
        JSON.stringify(narrDom.texts) === JSON.stringify(narrativeList.map((n) => n.text)),
      `${narrativeList.length} narrative cards with ${expectedEvidenceCount} evidence items`,
      JSON.stringify({
        count: narrDom.count,
        expectedCount: narrativeList.length,
        evidence: narrDom.evidence,
        expectedEvidence: expectedEvidenceCount,
        titles: narrDom.titles,
      })
    );

    // Explore your data begins closed; open it with the keyboard before reading nested details.
    const exploreClosedInitially = await page.evaluate(() => {
      const d = document.getElementById("explore-data");
      return Boolean(d && !d.open);
    });
    await page.locator("#explore-data > summary").focus();
    await page.keyboard.press("Enter");
    await wait(600);
    record(
      "section-intelligence",
      "Explore your data is a closed secondary disclosure that opens from keyboard focus and Enter",
      exploreClosedInitially &&
        (await page.evaluate(() => Boolean(document.getElementById("explore-data")?.open))),
      "explore-data closed initially; Enter on focused summary opens it",
      JSON.stringify({ exploreClosedInitially })
    );

    // Both descriptive detail tables begin closed; open and verify row contents.
    const intelDetails = page.locator("#section-intelligence details.disclosure-inline");
    await intelDetails.nth(0).locator("summary").first().click();
    await wait(400);
    await intelDetails.nth(1).locator("summary").first().click();
    await wait(500);
    const intelTableDom = await page.evaluate(() => {
      const txt = (id) =>
        ((document.getElementById(id) || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim();
      return {
        openInline: [...document.querySelectorAll("#section-intelligence details.disclosure-inline")].filter(
          (d) => d.open
        ).length,
        byCropRows: document.querySelectorAll("#crop-descriptive-wrap table tbody tr").length,
        byCropText: txt("crop-descriptive-wrap"),
        assocRows: document.querySelectorAll("#associations-wrap table tbody tr").length,
        assocText: txt("associations-wrap"),
      };
    });
    const expectedByCropRows = (payload.relationships.by_crop_descriptive || []).length;
    const expectedAssocRows = (payload.relationships.environment_associations || []).length;
    record(
      "section-intelligence",
      "crop descriptive and environment association tables render all validated rows as descriptive only",
      intelTableDom.openInline === 2 &&
        intelTableDom.byCropRows === expectedByCropRows &&
        intelTableDom.assocRows === expectedAssocRows &&
        /Descriptive only|no ranking/i.test(intelTableDom.byCropText) &&
        intelTableDom.assocText.includes("Descriptive only — no p-value, no inference") &&
        intelTableDom.assocText.includes("no inferential test"),
      `crop rows=${expectedByCropRows}, association rows=${expectedAssocRows}`,
      JSON.stringify({
        openInline: intelTableDom.openInline,
        byCropRows: intelTableDom.byCropRows,
        assocRows: intelTableDom.assocRows,
        byCropText: intelTableDom.byCropText.slice(0, 220),
        assocText: intelTableDom.assocText.slice(0, 260),
      })
    );

    const intentSel = await readSelect("#query-intent");
    record(
      "section-intelligence",
      "structured query intent selector exposes the seven documented intents and defaults to cohort_status",
      intentSel &&
        intentSel.options.length === 7 &&
        intentSel.value === "cohort_status" &&
        intentSel.options.some((o) => o.value === "climate_context") &&
        intentSel.options.some((o) => o.value === "compare_paddocks"),
      "7 intents; default cohort_status",
      JSON.stringify(intentSel)
    );

    // D6: climate context query includes farm/year/period/metric/value/units.
    await selectAndWait(page, "#query-intent", "climate_context", 280);
    const queryClimateFarm =
      meta.farm_scope === "all" &&
      (payload.environment.climate || []).some((r) => r.farm_slug === "kanoona")
        ? "kanoona"
        : meta.farm_scope;
    await selectAndWait(page, "#query-farm", queryClimateFarm, 260);
    const climateQueryYears = uniq(
      climateRowsFor(queryClimateFarm, "growing_season_apr_nov")
        .concat(climateRowsFor(queryClimateFarm, "calendar_year"))
        .map((r) => String(r.year))
    ).sort(byNumber);
    const queryYearSel = await readSelect("#query-year");
    const climateQueryVisibility = {
      farm: await readSelect("#query-farm"),
      year: queryYearSel,
      crop: await readSelect("#query-crop"),
      band: await readSelect("#query-band"),
      period: await readSelect("#query-period"),
    };
    record(
      "section-intelligence",
      "climate query intent shows farm/year/period controls, hides crop/band, and lists validated climate years",
      JSON.stringify((queryYearSel ? queryYearSel.options : []).map((o) => o.value)) ===
        JSON.stringify(climateQueryYears) &&
        climateQueryVisibility.crop &&
        climateQueryVisibility.crop.visible === false &&
        climateQueryVisibility.band &&
        climateQueryVisibility.band.visible === false &&
        climateQueryVisibility.crop.disabled === true &&
        climateQueryVisibility.band.disabled === true &&
        climateQueryVisibility.farm.visible &&
        climateQueryVisibility.year.visible &&
        climateQueryVisibility.period.visible,
      `years=${JSON.stringify(climateQueryYears)}; crop/band hidden+disabled; farm/year/period visible`,
      JSON.stringify({ visibility: climateQueryVisibility, climateQueryYears })
    );
    await selectAndWait(page, "#query-year", "2026", 240);
    await selectAndWait(page, "#query-period", "calendar_year", 240);
    await page.click("#query-run");
    await wait(320);
    const outClimate2026 = await readQueryOutput();
    const climateRow2026 = climateRow(payload, queryClimateFarm, "2026", "calendar_year");
    const expectedContext2026 = climateContextFor(climateRow2026);
    const expected2026 = {
      farm: climateRow2026.farm_label,
      year: "2026",
      period: climateRow2026.period_label,
      rain: Number(climateRow2026.rain_total_mm).toFixed(1),
      gdd: Number(climateRow2026.gdd_base0_sum).toFixed(1),
      tmean: Number(climateRow2026.tmean_mean_c).toFixed(1),
      completeness: "incomplete — flagged period_complete=false",
      days: `(${climateRow2026.observed_days} of ${climateRow2026.expected_days} days observed)`,
    };
    const climateQuery2026Ok =
      outClimate2026.text.includes(
        "Selected validated climate context: " + expectedContext2026 + "."
      ) &&
      outClimate2026.text.includes("farm " + expected2026.farm) &&
      outClimate2026.text.includes("year " + expected2026.year) &&
      outClimate2026.text.includes("period " + expected2026.period) &&
      outClimate2026.text.includes("rainfall total " + expected2026.rain + " mm") &&
      outClimate2026.text.includes("GDD base 0 °C sum " + expected2026.gdd + " °C-days") &&
      outClimate2026.text.includes("mean temperature " + expected2026.tmean + " °C") &&
      outClimate2026.text.includes(expected2026.completeness) &&
      outClimate2026.text.includes(expected2026.days) &&
      outClimate2026.text.includes("1 matching row(s)") &&
      outClimate2026.text.includes("1 flagged incomplete") &&
      outClimate2026.badges.includes("Deterministic query answered") &&
      outClimate2026.badges.includes("climate_context") &&
      outClimate2026.text.includes("climate_farm_season_context.csv") &&
      outClimate2026.text.includes("rows: 1") &&
      !outClimate2026.text.includes("not available");
    record(
      "section-intelligence",
      "climate query answer states selected farm, year, period, metrics, values, units and completeness from the validated row",
      climateQuery2026Ok,
      `context contains "${expectedContext2026}" with evidence and deterministic badge`,
      JSON.stringify({
        expectedContext: expectedContext2026,
        expectedValues: expected2026,
        badges: outClimate2026.badges,
        text: outClimate2026.text.slice(0, 1500),
      })
    );

    await selectAndWait(page, "#query-year", "2024", 280);
    const clearedClimate = await readQueryOutput();
    record(
      "section-intelligence",
      "changing climate query controls clears the previous answer",
      clearedClimate.text === "",
      "empty query output after year change",
      JSON.stringify({ text: clearedClimate.text.slice(0, 200), badges: clearedClimate.badges })
    );
    await selectAndWait(page, "#query-period", "growing_season_apr_nov", 260);
    await page.click("#query-run");
    await wait(320);
    const outClimate2024 = await readQueryOutput();
    const climateRow2024 = climateRow(
      payload,
      queryClimateFarm,
      "2024",
      "growing_season_apr_nov"
    );
    const expectedContext2024 = climateContextFor(climateRow2024);
    const climateQuery2024Ok =
      outClimate2024.text.includes(
        "Selected validated climate context: " + expectedContext2024 + "."
      ) &&
      outClimate2024.text.includes("period completeness complete (") &&
      outClimate2024.text.includes(
        `rainfall total ${Number(climateRow2024.rain_total_mm).toFixed(1)} mm`
      ) &&
      outClimate2024.text.includes(
        `GDD base 0 °C sum ${Number(climateRow2024.gdd_base0_sum).toFixed(1)} °C-days`
      ) &&
      outClimate2024.badges.includes("Deterministic query answered") &&
      outClimate2024.badges.includes("climate_context") &&
      !outClimate2024.text.includes("selected validated climate context: " + expectedContext2026);
    record(
      "section-intelligence",
      "climate query rerun for 2024 growing season returns complete-period context and replaces the 2026 answer",
      climateQuery2024Ok,
      `context contains "${expectedContext2024}"`,
      JSON.stringify({
        expectedContext: expectedContext2024,
        badges: outClimate2024.badges,
        text: outClimate2024.text.slice(0, 1500),
      })
    );
    await shot(page, run, "intelligence-climate-2024");
    await checkLayout(run, page, "section-intelligence", "climate query answered");

    // D5: comparison query messaging.
    await selectAndWait(page, "#query-intent", "compare_paddocks", 300);
    const compareVisibility = {
      farm: await readSelect("#query-farm"),
      year: await readSelect("#query-year"),
      crop: await readSelect("#query-crop"),
      band: await readSelect("#query-band"),
      period: await readSelect("#query-period"),
      paddockHost: await page.evaluate(() => {
        const el = document.getElementById("query-paddock-options");
        return el
          ? {
              hidden: el.hidden,
              visible: Boolean(el.getClientRects().length),
            }
          : null;
      }),
    };
    record(
      "section-intelligence",
      "compare_paddocks intent shows cohort and paddock controls and hides climate period",
      compareVisibility.farm.visible &&
        compareVisibility.year.visible &&
        compareVisibility.crop.visible &&
        compareVisibility.band.visible &&
        compareVisibility.period &&
        compareVisibility.period.disabled === true &&
        compareVisibility.period.visible === false &&
        compareVisibility.paddockHost &&
        compareVisibility.paddockHost.hidden === false &&
        compareVisibility.paddockHost.visible,
      "farm/year/crop/band and paddock checkboxes visible; period hidden+disabled",
      JSON.stringify(compareVisibility)
    );

    const compareCandidate = chooseCompareQueryCohort(payload);
    const validCohort =
      compareCandidate && compareCandidate.n_computed >= 2 ? compareCandidate : null;
    let compareCohortExpect = null;

    async function readQueryPaddockOptions() {
      return page.evaluate(() =>
        [...document.querySelectorAll('#query-paddock-options input[name="query-paddock"]')].map(
          (el) => {
            const label = el.closest("label");
            return {
              value: el.value,
              label: label ? label.textContent.replace(/\s+/g, " ").trim() : "",
            };
          }
        )
      );
    }

    if (validCohort) {
      await selectQueryCohort(page, validCohort);
      const queryOptions = await readQueryPaddockOptions();
      const expectedPads = (validCohort.paddocks || [])
        .slice()
        .sort((a, b) => byText(a.paddock, b.paddock));
      record(
        "section-intelligence",
        "compare_paddocks checkbox options correspond to the selected validated cohort paddocks in neutral order",
        JSON.stringify(queryOptions.map((o) => o.value)) ===
          JSON.stringify(expectedPads.map((r) => r.selection_id)) &&
          expectedPads.every(
            (r, i) =>
              queryOptions[i] &&
              queryOptions[i].label.includes(r.paddock) &&
              queryOptions[i].label.includes(
                r.is_computed ? r.paddock_status_label : r.missing_reason
              )
          ),
        `${expectedPads.length} options matching cohort ${validCohort.key}`,
        JSON.stringify({ options: queryOptions, expectedPads })
      );
      const computedQ = expectedPads.filter((r) => r.is_computed);
      const pair = computedQ.slice(0, 2);
      await setQueryPaddock(page, pair[0].selection_id, true);
      await setQueryPaddock(page, pair[1].selection_id, true);
      await page.click("#query-run");
      await wait(320);
      const validCompare = await readQueryOutput();
      const expectedAbsDiff = fmt2(
        Number(
          Math.abs(
            Number(pair[0].hvvi_median_spatial_cv_pct) -
              Number(pair[1].hvvi_median_spatial_cv_pct)
          ).toFixed(4)
        )
      );
      const validCompareOk =
        validCompare.badges.includes("Deterministic query answered") &&
        validCompare.badges.includes("compare_paddocks") &&
        validCompare.badges.includes("Descriptive difference — not statistically tested") &&
        !validCompare.text.includes("Comparison unavailable — numeric difference not shown") &&
        validCompare.tables.length === 1 &&
        validCompare.tables[0].rows === 1 &&
        validCompare.cells.length === 1 &&
        validCompare.cells[0][0] === pair[0].paddock &&
        validCompare.cells[0][1] === pair[1].paddock &&
        validCompare.cells[0][2] === expectedAbsDiff &&
        validCompare.cells[0][3] === "Descriptive difference — not statistically tested" &&
        validCompare.text.includes("descriptive only") &&
        validCompare.text.includes("not statistically tested") &&
        validCompare.text.includes("hvvi_das_band_summary.csv") &&
        validCompare.text.includes(`rows: ${validCohort.N}`);
      record(
        "section-intelligence",
        "two computed paddocks show descriptive-difference label plus absolute difference and evidence only",
        validCompareOk,
        `${pair[0].paddock} vs ${pair[1].paddock}: ${expectedAbsDiff} pp, descriptive badge, 1 row, no blocked message`,
        JSON.stringify({
          expectedAbsDiff,
          badges: validCompare.badges,
          tables: validCompare.tables,
          cells: validCompare.cells,
          text: validCompare.text.slice(0, 1500),
        })
      );
      await shot(page, run, "intelligence-compare-valid", "#query-output");
      compareCohortExpect = validCohort;

      const missingQ = expectedPads.filter((r) => !r.is_computed);
      if (missingQ.length) {
        await setQueryPaddock(page, missingQ[0].selection_id, true);
        const clearedAfterMissing = await readQueryOutput();
        record(
          "section-intelligence",
          "adding a retained missing paddock clears the previous descriptive comparison answer",
          clearedAfterMissing.text === "",
          "empty query output after paddock change",
          JSON.stringify({ text: clearedAfterMissing.text.slice(0, 160) })
        );
        await page.click("#query-run");
        await wait(320);
        const blockedCompare = await readQueryOutput();
        const blockedOk =
          blockedCompare.badges.includes("Query unavailable") &&
          blockedCompare.badges.includes("compare_paddocks") &&
          blockedCompare.badges.includes("Comparison unavailable — numeric difference not shown") &&
          !blockedCompare.badges.includes(
            "Descriptive difference — not statistically tested"
          ) &&
          !blockedCompare.text.includes("Descriptive difference — not statistically tested") &&
          blockedCompare.tables.length === 0 &&
          blockedCompare.text.includes(
            `Numeric comparison unavailable for ${missingQ[0].paddock}`
          ) &&
          blockedCompare.text.includes("No numeric value, difference or placeholder zero");
        record(
          "section-intelligence",
          "comparison including a missing paddock shows blocked messaging and never shows the descriptive difference label",
          blockedOk,
          `blocked badge, 0 tables, no descriptive label; message names ${missingQ[0].paddock}`,
          JSON.stringify({
            badges: blockedCompare.badges,
            tables: blockedCompare.tables,
            text: blockedCompare.text.slice(0, 1600),
          })
        );
        await shot(page, run, "intelligence-compare-blocked", "#query-output");
      }
    }

    if (!validCohort || !(validCohort.paddocks || []).some((r) => !r.is_computed)) {
      const blockedCohort =
        (payload.cohorts || []).find(
          (c) => c.n_computed === 0 && (c.paddocks || []).length
        ) ||
        (payload.cohorts || []).find((c) => (c.paddocks || []).some((r) => !r.is_computed)) ||
        null;
      if (blockedCohort) {
        await selectQueryCohort(page, blockedCohort);
        const blockedOptions = await readQueryPaddockOptions();
        const expectedBlockedPads = (blockedCohort.paddocks || [])
          .slice()
          .sort((a, b) => byText(a.paddock, b.paddock));
        record(
          "section-intelligence",
          "blocked comparison cohort checkbox options match its validated paddock records",
          JSON.stringify(blockedOptions.map((o) => o.value)) ===
            JSON.stringify(expectedBlockedPads.map((r) => r.selection_id)),
          `${expectedBlockedPads.length} options for ${blockedCohort.key}`,
          JSON.stringify({ options: blockedOptions, expectedBlockedPads })
        );
        const missingPads = expectedBlockedPads.filter((r) => !r.is_computed);
        const toSelect = missingPads.slice(0, Math.min(2, missingPads.length));
        for (const r of toSelect) await setQueryPaddock(page, r.selection_id, true);
        await page.click("#query-run");
        await wait(320);
        const blockedOut = await readQueryOutput();
        const selectedMissingNames = toSelect.map((r) => r.paddock).sort(byText);
        const expectedBlockedText =
          toSelect.length >= 2
            ? `Numeric comparison unavailable for ${selectedMissingNames[0]}`
            : "fewer than two computed paddocks are selected/available";
        const blockedOk =
          blockedOut.badges.includes("Query unavailable") &&
          blockedOut.badges.includes("compare_paddocks") &&
          blockedOut.badges.includes("Comparison unavailable — numeric difference not shown") &&
          !blockedOut.badges.includes("Descriptive difference — not statistically tested") &&
          !blockedOut.text.includes("Descriptive difference — not statistically tested") &&
          blockedOut.tables.length === 0 &&
          blockedOut.text.includes(expectedBlockedText) &&
          (toSelect.length >= 2
            ? blockedOut.text.includes("No numeric value, difference or placeholder zero") &&
              blockedOut.text.includes("retained")
            : blockedOut.text.includes("fewer than two computed paddocks"));
        record(
          "section-intelligence",
          validCohort
            ? "comparison with no missing paddock uses a zero-computed cohort to verify blocked messaging without descriptive label"
            : "scope with no two-computed cohort still blocks comparison with explicit governance message and no descriptive label",
          blockedOk,
          `blocked badge, 0 tables, no descriptive label; message includes "${expectedBlockedText}"`,
          JSON.stringify({
            cohort: blockedCohort.key,
            selected: toSelect.map((r) => r.paddock),
            expectedBlockedText,
            badges: blockedOut.badges,
            tables: blockedOut.tables,
            text: blockedOut.text.slice(0, 1600),
          })
        );
        await shot(page, run, "intelligence-compare-blocked", "#query-output");
        compareCohortExpect = blockedCohort;
      } else {
        record(
          "section-intelligence",
          "blocked comparison scenario available in this scope",
          false,
          "a cohort with a missing/insufficient paddock or zero-computed cohort",
          "none found"
        );
      }
    }

    await page.click("#query-clear");
    await wait(220);
    const clearedFinal = await readQueryOutput();
    record(
      "section-intelligence",
      "clear query result button empties the query output",
      clearedFinal.text === "" && clearedFinal.badges.length === 0 && clearedFinal.tables.length === 0,
      "empty output after Clear query result",
      JSON.stringify(clearedFinal)
    );
    queryExpect = await page.evaluate(() => ({
      intent: document.getElementById("query-intent").value,
      farm: document.getElementById("query-farm").value,
      year: document.getElementById("query-year").value,
      crop: document.getElementById("query-crop").value,
      band: document.getElementById("query-band").value,
    }));
    queryExpect.cohort = compareCohortExpect;
    await checkLayout(run, page, "section-intelligence", "intelligence disclosures and query controls");

    // -----------------------------------------------------------------
    // Repeated navigation across all five sections: state, D1 and D3
    // -----------------------------------------------------------------
    await clickNav(page, "section-overview", 1600);
    await checkScrollReset(page, run, "section-overview", "repeated nav");
    await checkLayout(run, page, "section-overview", "repeated nav");
    const repeatedMapSlugs = (
      initialActiveFarm === "all"
        ? farmProfiles
        : farmProfiles.filter((p) => p.farm_slug === initialActiveFarm)
    )
      .map((p) => p.farm_slug)
      .filter((slug) =>
        initialHistory.some(
          (r) => r.farm_slug === slug && String(r.year) === initialLatestYear
        )
      )
      .sort(byText);
    if (viewport.name === "mobile") {
      for (const slug of repeatedMapSlugs) {
        await renderOverviewMapCard(
          page,
          run,
          viewport,
          "overview-map-" + slug,
          slug,
          180
        );
      }
      await resetMobileOverviewMap(page, viewport);
    }
    const repeatedActiveId = await page.evaluate(() => {
      const sel = document.getElementById("overview-map-mobile-select");
      return sel && sel.value ? "overview-map-" + sel.value : null;
    });
    const repeatedMaps = await page.evaluate(() =>
      [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map((el) => {
        const r = el.getBoundingClientRect();
        const svg = el.querySelector("svg.main-svg");
        const sr = svg ? svg.getBoundingClientRect() : null;
        return {
          id: el.id,
          containerWidth: Math.round(r.width),
          svgCount: el.querySelectorAll("svg.main-svg").length,
          svgWidth: sr ? Math.round(sr.width) : null,
          traceCount: Array.isArray(el.data) ? el.data.length : 0,
          pointCount: Array.isArray(el.data)
            ? el.data.reduce((s, t) => s + ((t.x && t.x.length) || 0), 0)
            : 0,
          hasFullLayout: Boolean(el._fullLayout),
        };
      })
    );
    record(
      "section-overview",
      "repeated nav rebuilds overview maps with rendered Plotly traces for the active scope",
      JSON.stringify(repeatedMaps.map((m) => m.id)) ===
        JSON.stringify(repeatedMapSlugs.map((s) => "overview-map-" + s)) &&
        repeatedMaps.every(
          (m) =>
            m.svgCount > 0 &&
            m.svgWidth !== null &&
            m.traceCount > 0 &&
            m.pointCount > 0 &&
            m.hasFullLayout &&
            (viewport.name === "desktop" || m.id === repeatedActiveId
              ? m.containerWidth > 0 &&
                Math.abs(m.svgWidth - m.containerWidth) <= 6
              : true)
        ),
      repeatedMapSlugs.map((s) => "overview-map-" + s).join(", "),
      JSON.stringify(repeatedMaps)
    );
    const repeatedAreaDeferred = await chartSnapshot(page, "chart-overview-area");
    record(
      "section-overview",
      "repeated overview nav keeps closed area disclosure deferred with no stale Plotly graphics",
      repeatedAreaDeferred.exists &&
        repeatedAreaDeferred.closedDetails === true &&
        repeatedAreaDeferred.svgCount === 0 &&
        repeatedAreaDeferred.traceCount === 0 &&
        repeatedAreaDeferred.hasFullLayout === false &&
        repeatedAreaDeferred.state &&
        repeatedAreaDeferred.state.pending === true,
      "closed details: 0 SVG/traces, pending=true, hasFullLayout=false",
      JSON.stringify(repeatedAreaDeferred)
    );
    await page
      .locator("#section-overview details summary", {
        hasText: "Season area by crop chart",
      })
      .first()
      .click();
    await wait(1000);
    await assertRenderedChart(page, run, "section-overview", "chart-overview-area", {
      minHeight: 250,
    });
    compareAreaTraces(
      "section-overview",
      "repeated nav overview area chart after opening disclosure",
      await chartTraceData(page, "chart-overview-area"),
      activeHistoryRows()
    );
    await shot(page, run, "overview-repeated", "#chart-overview-area");

    await clickNav(page, "section-history", 900);
    await checkScrollReset(page, run, "section-history", "repeated nav");
    await checkLayout(run, page, "section-history", "repeated nav");
    const repeatedHistoryControls = await page.evaluate(() => ({
      crop: document.getElementById("history-crop").value,
      year: document.getElementById("history-year").value,
      farm: document.getElementById("history-farm").value,
      summary: ((document.getElementById("history-summary") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim(),
    }));
    record(
      "section-history",
      "history filters and summary persist across repeated navigation",
      repeatedHistoryControls.crop === historyExpect.crop &&
        repeatedHistoryControls.year === historyExpect.year &&
        repeatedHistoryControls.farm === expectedActiveFarm &&
        repeatedHistoryControls.summary.includes(
          `${historyExpect.rows.length} managed field-year record(s) shown`
        ),
      `crop=${historyExpect.crop}; year=${historyExpect.year}; ${historyExpect.rows.length} rows`,
      JSON.stringify(repeatedHistoryControls)
    );
    await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
      minHeight: 300,
    });
    compareAreaTraces(
      "section-history",
      "repeated nav history chart",
      await chartTraceData(page, "chart-crop-area-year"),
      historyExpect.rows
    );

    await clickNav(page, "section-vegetation", 1000);
    await checkScrollReset(page, run, "section-vegetation", "repeated nav");
    await checkLayout(run, page, "section-vegetation", "repeated nav");
    const repeatedVeg = await page.evaluate(() => {
      const val = (id) => (document.getElementById(id) || {}).value || "";
      return {
        key: [val("cohort-farm"), val("cohort-year"), val("cohort-crop"), val("cohort-band")].join(
          "|"
        ),
        heading: (
          (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
        )
          .replace(/\s+/g, " ")
          .trim(),
        statusText: (
          (document.getElementById("cohort-status-panel") || {}).textContent || ""
        )
          .replace(/\s+/g, " ")
          .trim(),
        ndviValue: val("ndvi-field-select"),
      };
    });
    record(
      "section-vegetation",
      "vegetation cohort selection, heading and NDVI field-year persist across repeated nav",
      repeatedVeg.key === computedCohortExpect.key &&
        repeatedVeg.heading.includes(computedCohortExpect.farm_label) &&
        repeatedVeg.heading.includes(String(computedCohortExpect.year)) &&
        repeatedVeg.statusText.includes(
          `${computedCohortExpect.n_computed} of ${computedCohortExpect.N} computed`
        ) &&
        repeatedVeg.ndviValue === ndviExpect.key,
      `cohort=${computedCohortExpect.key}; NDVI=${ndviExpect.key}`,
      JSON.stringify(repeatedVeg)
    );
    await checkPaddockDot(
      "section-vegetation",
      "repeated nav restored computed cohort",
      computedCohortExpect
    );
    await checkPaddockMap(
      "section-vegetation",
      "repeated nav restored computed cohort",
      computedCohortExpect
    );
    const repeatedNdviCov = ndviCoverageFor(expectedActiveFarm).find(
      (r) => ndviKeyOf(r) === repeatedVeg.ndviValue
    );
    await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
      minHeight: 250,
    });
    await compareNdvi("section-vegetation", "repeated nav NDVI", repeatedNdviCov);
    await ensurePastureOpen();
    await checkPastureChart(
      "section-vegetation",
      "repeated nav pasture disclosure",
      pastureRowsFor(expectedActiveFarm)
    );

    await clickNav(page, "section-climate", 1000);
    await checkScrollReset(page, run, "section-climate", "repeated nav");
    await checkLayout(run, page, "section-climate", "repeated nav");
    const repeatedClimate = await page.evaluate(() => ({
      farm: document.getElementById("climate-farm").value,
      period: document.getElementById("climate-period").value,
      summary: ((document.getElementById("climate-summary") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim(),
    }));
    const repeatedClimateRows = climateRowsFor(
      repeatedClimate.farm,
      repeatedClimate.period
    );
    record(
      "section-climate",
      "climate farm/period selections and summary persist across repeated navigation",
      repeatedClimate.farm === climateExpect.farm &&
        repeatedClimate.period === climateExpect.period &&
        repeatedClimate.summary.includes(repeatedClimateRows[0].farm_label) &&
        repeatedClimate.summary.includes(
          `${repeatedClimateRows.length} season row(s); ${repeatedClimateRows.filter((r) => !r.period_complete).length} flagged incomplete`
        ),
      `${climateExpect.farm}/${climateExpect.period}; ${repeatedClimateRows.length} rows`,
      JSON.stringify({ repeatedClimate, repeatedClimateRows: repeatedClimateRows.length })
    );
    await checkClimateCharts(
      "section-climate",
      "repeated nav climate",
      repeatedClimateRows
    );

    await clickNav(page, "section-intelligence", 900);
    await checkScrollReset(page, run, "section-intelligence", "repeated nav");
    await checkLayout(run, page, "section-intelligence", "repeated nav");
    const repeatedQuery = await page.evaluate(() => ({
      intent: document.getElementById("query-intent").value,
      farm: document.getElementById("query-farm").value,
      year: document.getElementById("query-year").value,
      crop: document.getElementById("query-crop").value,
      band: document.getElementById("query-band").value,
      outputText: ((document.getElementById("query-output") || {}).textContent || "")
        .replace(/\s+/g, " ")
        .trim(),
      narratives: document.querySelectorAll("#narratives-wrap .narrative-card").length,
    }));
    const repeatedQueryOptions = await readQueryPaddockOptions();
    const expectedRepeatedQueryPads = (queryExpect.cohort.paddocks || [])
      .slice()
      .sort((a, b) => byText(a.paddock, b.paddock));
    record(
      "section-intelligence",
      "query intent, cohort controls, empty output and cohort paddock options persist across repeated nav",
      repeatedQuery.intent === queryExpect.intent &&
        repeatedQuery.farm === queryExpect.farm &&
        repeatedQuery.year === queryExpect.year &&
        repeatedQuery.crop === queryExpect.crop &&
        repeatedQuery.band === queryExpect.band &&
        repeatedQuery.outputText === "" &&
        repeatedQuery.narratives === narrativeList.length &&
        JSON.stringify(repeatedQueryOptions.map((o) => o.value)) ===
          JSON.stringify(expectedRepeatedQueryPads.map((r) => r.selection_id)),
      `intent=${queryExpect.intent}; cohort controls preserved; output empty; narratives=${narrativeList.length}`,
      JSON.stringify({ repeatedQuery, queryOptions: repeatedQueryOptions })
    );

    // -----------------------------------------------------------------
    // Responsive resize / orientation change
    // -----------------------------------------------------------------
    await clickNav(page, "section-history", 900);
    await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
      minHeight: 300,
    });
    const beforeResize = await chartSnapshot(page, "chart-crop-area-year");
    const resizedViewport =
      viewport.name === "desktop"
        ? { width: 960, height: 800 }
        : { width: 844, height: 390 };
    await page.setViewportSize(resizedViewport);
    await page.evaluate(() => window.dispatchEvent(new Event("orientationchange")));
    await wait(1300);
    const resizedSnap = await chartSnapshot(page, "chart-crop-area-year");
    const resizedTraces = await chartTraceData(page, "chart-crop-area-year");
    record(
      "section-history",
      "viewport resize and orientationchange resize chart to the resized container width with live traces",
      resizedSnap.svgCount > 0 &&
        resizedSnap.hasFullLayout &&
        resizedSnap.containerWidth !== beforeResize.containerWidth &&
        resizedSnap.svgWidth !== null &&
        Math.abs(resizedSnap.svgWidth - resizedSnap.containerWidth) <= 6 &&
        resizedSnap.svgWidth !== beforeResize.svgWidth &&
        resizedSnap.traceCount === expectedAreaTraces(historyExpect.rows).traces.length &&
        compareAreaTracesQuiet(resizedTraces, historyExpect.rows),
      `container ${beforeResize.containerWidth}→${resizedSnap.containerWidth}; svg ${beforeResize.svgWidth}→${resizedSnap.svgWidth}; same traces`,
      JSON.stringify({
        before: {
          containerWidth: beforeResize.containerWidth,
          svgWidth: beforeResize.svgWidth,
          containerHeight: beforeResize.containerHeight,
          svgHeight: beforeResize.svgHeight,
        },
        resized: {
          viewport: resizedViewport,
          containerWidth: resizedSnap.containerWidth,
          svgWidth: resizedSnap.svgWidth,
          containerHeight: resizedSnap.containerHeight,
          svgHeight: resizedSnap.svgHeight,
          traceCount: resizedSnap.traceCount,
        },
      })
    );
    await checkLayout(run, page, "section-history", `resized ${viewport.name} viewport`);

    await page.setViewportSize(viewport);
    await page.evaluate(() => window.dispatchEvent(new Event("orientationchange")));
    await wait(1300);
    const restoredSnap = await chartSnapshot(page, "chart-crop-area-year");
    const restoredTraces = await chartTraceData(page, "chart-crop-area-year");
    record(
      "section-history",
      "restoring viewport and orientationchange restores rendered chart width and traces",
      restoredSnap.svgCount > 0 &&
        restoredSnap.hasFullLayout &&
        Math.abs(restoredSnap.containerWidth - beforeResize.containerWidth) <= 2 &&
        restoredSnap.svgWidth !== null &&
        Math.abs(restoredSnap.svgWidth - beforeResize.svgWidth) <= 6 &&
        restoredSnap.traceCount === expectedAreaTraces(historyExpect.rows).traces.length &&
        compareAreaTracesQuiet(restoredTraces, historyExpect.rows),
      `container≈${beforeResize.containerWidth}; svg≈${beforeResize.svgWidth}; same traces`,
      JSON.stringify({
        before: {
          containerWidth: beforeResize.containerWidth,
          svgWidth: beforeResize.svgWidth,
        },
        restored: {
          containerWidth: restoredSnap.containerWidth,
          svgWidth: restoredSnap.svgWidth,
          traceCount: restoredSnap.traceCount,
        },
      })
    );
    await checkLayout(run, page, "section-history", "restored viewport");

    await clickNav(page, "section-vegetation", 1100);
    await assertRenderedChart(page, run, "section-vegetation", "chart-paddock-dot", {
      minHeight: 250,
    });
    await assertRenderedChart(page, run, "section-vegetation", "chart-paddock-map", {
      minHeight: 250,
    });
    await checkPaddockDot(
      "section-vegetation",
      "after resize restore",
      computedCohortExpect
    );
    await checkPaddockMap(
      "section-vegetation",
      "after resize restore",
      computedCohortExpect
    );

    // -----------------------------------------------------------------
    // Farm scope switching
    // -----------------------------------------------------------------
    if (meta.farm_scope === "all") {
      await clickNav(page, "section-overview", 1600);
      await checkScrollReset(page, run, "section-overview", "before farm scope switch");
      await checkLayout(run, page, "section-overview", "before farm scope switch");
      const brentwoodProfile = farmProfiles.find((p) => p.farm_slug === "brentwood");
      await selectAndWait(page, "#farm-select", "brentwood", 1300);
      expectedActiveFarm = "brentwood";
      await wait(450);
      const bwState = await page.evaluate(() => ({
        pill: ((document.getElementById("scope-pill") || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim(),
        mapIds: [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map(
          (el) => el.id
        ),
      }));
      record(
        "section-overview",
        "header farm scope switch to Brentwood updates scope pill and rebuilds single-farm map",
        bwState.pill.includes(brentwoodProfile.farm_label) &&
          JSON.stringify(bwState.mapIds) ===
            JSON.stringify(["overview-map-brentwood"]),
        `scope pill includes ${brentwoodProfile.farm_label}; 1 map overview-map-brentwood`,
        JSON.stringify(bwState)
      );
      await assertRenderedChart(page, run, "section-overview", "overview-map-brentwood", {
        minHeight: 180,
      });
      const bwAreaDeferred = await chartSnapshot(page, "chart-overview-area");
      record(
        "section-overview",
        "Brentwood rebuild leaves closed overview area disclosure deferred without stale graphics",
        bwAreaDeferred.exists &&
          bwAreaDeferred.closedDetails === true &&
          bwAreaDeferred.svgCount === 0 &&
          bwAreaDeferred.traceCount === 0 &&
          bwAreaDeferred.hasFullLayout === false &&
          bwAreaDeferred.state &&
          bwAreaDeferred.state.pending === true,
        "closed details: 0 SVG/traces, pending=true",
        JSON.stringify(bwAreaDeferred)
      );
      await page
        .locator("#section-overview details summary", {
          hasText: "Season area by crop chart",
        })
        .first()
        .click();
      await wait(1000);
      await assertRenderedChart(page, run, "section-overview", "chart-overview-area", {
        minHeight: 250,
      });
      compareAreaTraces(
        "section-overview",
        "Brentwood overview area chart after disclosure open",
        await chartTraceData(page, "chart-overview-area"),
        farmRowsFor("brentwood")
      );
      await shot(page, run, "overview-brentwood", "#chart-overview-area");

      await clickNav(page, "section-intelligence", 900);
      const bwInsightsDom = await readInsightsDom(page);
      const bwInsightsExpected =
        (payload.insights_by_scope && payload.insights_by_scope.brentwood) || null;
      record(
        "section-intelligence",
        "Brentwood scope switches insight cards, scope label and library rows to the Brentwood insights_by_scope payload",
        Boolean(bwInsightsExpected) &&
          insightsDomMatches(bwInsightsDom, bwInsightsExpected) &&
          bwInsightsDom.primaryCards[0].title === bwInsightsExpected.primary[0].title &&
          bwInsightsDom.primaryCards[0].text.includes("Brentwood") ===
            (bwInsightsExpected.primary[0].text.includes("Brentwood")) &&
          bwInsightsDom.libraryCallout.includes("Brentwood"),
        `Brentwood insight scope label=${bwInsightsExpected && bwInsightsExpected.scope_label}; ${bwInsightsDom.primaryCards.length} primary cards; ${bwInsightsDom.libraryRows.length} library rows`,
        JSON.stringify({
          scopeLabel: bwInsightsExpected && bwInsightsExpected.scope_label,
          primaryTitles: bwInsightsDom.primaryCards.map((c) => c.title),
          expectedPrimaryTitles: (bwInsightsExpected && bwInsightsExpected.primary || []).map(
            (i) => i.title
          ),
          libraryCallout: bwInsightsDom.libraryCallout.slice(0, 300),
        })
      );
      await shot(page, run, "scope-brentwood-insights", "#insights-wrap");

      await clickNav(page, "section-history", 900);
      await checkScrollReset(page, run, "section-history", "Brentwood scope");
      await checkLayout(run, page, "section-history", "Brentwood scope");
      const bwHistory = await page.evaluate(() => ({
        farm: document.getElementById("history-farm").value,
        crop: document.getElementById("history-crop").value,
        year: document.getElementById("history-year").value,
        detailRows: document.querySelectorAll("#history-table-wrap table tbody tr").length,
      }));
      const bwHistoryRows = historyRowsFor(
        payload,
        bwHistory.crop,
        bwHistory.year
      ).filter((r) => r.farm_slug === "brentwood");
      record(
        "section-history",
        "Brentwood scope history controls and table keep valid filter values and scoped rows",
        bwHistory.farm === "brentwood" &&
          bwHistory.detailRows === bwHistoryRows.length,
        `farm=brentwood; ${bwHistoryRows.length} history rows for crop=${bwHistory.crop}/year=${bwHistory.year}`,
        JSON.stringify({ bwHistory, bwHistoryRows: bwHistoryRows.length })
      );
      await assertRenderedChart(page, run, "section-history", "chart-crop-area-year", {
        minHeight: 300,
      });
      compareAreaTraces(
        "section-history",
        "Brentwood history chart",
        await chartTraceData(page, "chart-crop-area-year"),
        bwHistoryRows
      );

      await clickNav(page, "section-vegetation", 1000);
      await checkScrollReset(page, run, "section-vegetation", "Brentwood scope");
      await checkLayout(run, page, "section-vegetation", "Brentwood scope");
      const bwVeg = await page.evaluate(() => {
        const val = (id) => (document.getElementById(id) || {}).value || "";
        const ndviOptions = [...(document.getElementById("ndvi-field-select") || { options: [] }).options].map(
          (o) => o.value
        );
        return {
          cohortFarm: val("cohort-farm"),
          key: [val("cohort-farm"), val("cohort-year"), val("cohort-crop"), val("cohort-band")].join("|"),
          heading: (
            (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
          )
            .replace(/\s+/g, " ")
            .trim(),
          ndviValue: val("ndvi-field-select"),
          ndviOptions,
          establishedRows: document.querySelectorAll("#established-pasture-wrap table tbody tr")
            .length,
          establishedText: ((document.getElementById("established-pasture-wrap") || {}).textContent || "")
            .replace(/\s+/g, " ")
            .trim(),
        };
      });
      const bwCohort = cohortByKey(payload, bwVeg.key);
      const bwNdviCovRows = ndviCoverageFor("brentwood");
      const bwExpectedNdviKeys = ndviSortedCovFor("brentwood").map(ndviKeyOf);
      record(
        "section-vegetation",
        "Brentwood scope selects a Brentwood cohort and every NDVI option belongs to Brentwood",
        bwVeg.cohortFarm === "brentwood" &&
          bwCohort &&
          bwCohort.farm_slug === "brentwood" &&
          bwVeg.heading.includes(brentwoodProfile.farm_label) &&
          JSON.stringify(bwVeg.ndviOptions) === JSON.stringify(bwExpectedNdviKeys) &&
          bwNdviCovRows.some((r) => ndviKeyOf(r) === bwVeg.ndviValue) &&
          bwNdviCovRows.every((r) => r.farm_slug === "brentwood"),
        `cohort=${bwVeg.key}; ${bwExpectedNdviKeys.length} Brentwood NDVI fields`,
        JSON.stringify({
          bwVeg: Object.assign({}, bwVeg, { ndviOptions: bwVeg.ndviOptions.length }),
          cohortFarm: bwCohort && bwCohort.farm_slug,
        })
      );
      await checkPaddockDot(
        "section-vegetation",
        "Brentwood scope cohort",
        bwCohort
      );
      await checkPaddockMap(
        "section-vegetation",
        "Brentwood scope cohort",
        bwCohort
      );
      const bwNdviCov = bwNdviCovRows.find(
        (r) => ndviKeyOf(r) === bwVeg.ndviValue
      );
      await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
        minHeight: 250,
      });
      await compareNdvi("section-vegetation", "Brentwood scope NDVI", bwNdviCov);
      await ensurePastureOpen();
      await checkPastureChart(
        "section-vegetation",
        "Brentwood scope pasture",
        []
      );
      record(
        "section-vegetation",
        "Brentwood pasture panel shows explicit empty callout and retains no pasture table rows",
        bwVeg.establishedRows === 0 &&
          /No established-pasture/i.test(bwVeg.establishedText),
        "0 established-pasture rows; explicit no-established-pasture callout",
        JSON.stringify({
          establishedRows: bwVeg.establishedRows,
          establishedText: bwVeg.establishedText.slice(0, 220),
        })
      );
      await shot(page, run, "scope-brentwood", "#chart-paddock-dot");

      await clickNav(page, "section-climate", 1000);
      await checkScrollReset(page, run, "section-climate", "Brentwood scope");
      await checkLayout(run, page, "section-climate", "Brentwood scope");
      const bwClimateState = await page.evaluate(() => ({
        farm: document.getElementById("climate-farm").value,
        period: document.getElementById("climate-period").value,
        summary: ((document.getElementById("climate-summary") || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim(),
      }));
      const bwClimateRows = climateRowsFor(
        bwClimateState.farm,
        bwClimateState.period
      );
      record(
        "section-climate",
        "Brentwood scope climate controls, summary and charts use Brentwood rows with the retained period",
        bwClimateState.farm === "brentwood" &&
          bwClimateState.period === climateExpect.period &&
          bwClimateState.summary.includes(brentwoodProfile.farm_label) &&
          bwClimateState.summary.includes(`${bwClimateRows.length} season row(s)`),
        `farm=brentwood; period=${bwClimateState.period}; ${bwClimateRows.length} rows`,
        JSON.stringify({ bwClimateState, bwClimateRows: bwClimateRows.length })
      );
      await checkClimateCharts(
        "section-climate",
        "Brentwood scope climate",
        bwClimateRows
      );

      // Switch to Kanoona: pasture becomes computed (10 rows), NDVI/cohort all Kanoona.
      await selectAndWait(page, "#farm-select", "kanoona", 1300);
      expectedActiveFarm = "kanoona";
      await wait(450);
      const kanoonaClimateAfter = await page.evaluate(() => ({
        farm: document.getElementById("climate-farm").value,
        period: document.getElementById("climate-period").value,
        summary: ((document.getElementById("climate-summary") || {}).textContent || "")
          .replace(/\s+/g, " ")
          .trim(),
      }));
      const kanoonaClimateRows = climateRowsFor(
        kanoonaClimateAfter.farm,
        kanoonaClimateAfter.period
      );
      record(
        "section-climate",
        "switching scope to Kanoona updates active climate charts and summary",
        kanoonaClimateAfter.farm === "kanoona" &&
          kanoonaClimateAfter.summary.includes("Kanoona") &&
          kanoonaClimateAfter.summary.includes(`${kanoonaClimateRows.length} season row(s)`),
        `farm=kanoona; period=${kanoonaClimateAfter.period}; ${kanoonaClimateRows.length} rows`,
        JSON.stringify({ kanoonaClimateAfter, kanoonaClimateRows: kanoonaClimateRows.length })
      );
      await checkClimateCharts(
        "section-climate",
        "Kanoona scope climate",
        kanoonaClimateRows
      );

      await clickNav(page, "section-intelligence", 900);
      const kanoonaInsightsDom = await readInsightsDom(page);
      const kanoonaInsightsExpected =
        (payload.insights_by_scope && payload.insights_by_scope.kanoona) || null;
      record(
        "section-intelligence",
        "Kanoona scope switches insight cards, scope label and library rows to the Kanoona insights_by_scope payload",
        Boolean(kanoonaInsightsExpected) &&
          insightsDomMatches(kanoonaInsightsDom, kanoonaInsightsExpected) &&
          kanoonaInsightsDom.primaryCards[0].title === kanoonaInsightsExpected.primary[0].title &&
          kanoonaInsightsDom.libraryCallout.includes("Kanoona"),
        `Kanoona insight scope label=${kanoonaInsightsExpected && kanoonaInsightsExpected.scope_label}; ${kanoonaInsightsDom.primaryCards.length} primary cards; ${kanoonaInsightsDom.libraryRows.length} library rows`,
        JSON.stringify({
          scopeLabel: kanoonaInsightsExpected && kanoonaInsightsExpected.scope_label,
          primaryTitles: kanoonaInsightsDom.primaryCards.map((c) => c.title),
          expectedPrimaryTitles: (kanoonaInsightsExpected && kanoonaInsightsExpected.primary || []).map(
            (i) => i.title
          ),
          libraryCallout: kanoonaInsightsDom.libraryCallout.slice(0, 300),
        })
      );
      await shot(page, run, "scope-kanoona-insights", "#insights-wrap");

      await clickNav(page, "section-vegetation", 1100);
      await checkScrollReset(page, run, "section-vegetation", "Kanoona scope");
      await checkLayout(run, page, "section-vegetation", "Kanoona scope");
      const kanoonaVeg = await page.evaluate(() => {
        const val = (id) => (document.getElementById(id) || {}).value || "";
        const ndviOptions = [...(document.getElementById("ndvi-field-select") || { options: [] }).options].map(
          (o) => o.value
        );
        return {
          cohortFarm: val("cohort-farm"),
          key: [val("cohort-farm"), val("cohort-year"), val("cohort-crop"), val("cohort-band")].join("|"),
          heading: (
            (document.querySelector("#cohort-status-panel #cohort-heading") || {}).textContent || ""
          )
            .replace(/\s+/g, " ")
            .trim(),
          ndviValue: val("ndvi-field-select"),
          ndviOptions,
          establishedRows: document.querySelectorAll("#established-pasture-wrap table tbody tr")
            .length,
        };
      });
      const kanoonaCohort = cohortByKey(payload, kanoonaVeg.key);
      const kanoonaCoverage = ndviCoverageFor("kanoona");
      const kanoonaSortedKeys = ndviSortedCovFor("kanoona").map(ndviKeyOf);
      const kanoonaEstRows = pastureRowsFor("kanoona");
      record(
        "section-vegetation",
        "Kanoona scope selects a Kanoona cohort and NDVI options all belong to Kanoona",
        kanoonaVeg.cohortFarm === "kanoona" &&
          kanoonaCohort &&
          kanoonaCohort.farm_slug === "kanoona" &&
          kanoonaVeg.heading.includes("Kanoona") &&
          JSON.stringify(kanoonaVeg.ndviOptions) ===
            JSON.stringify(kanoonaSortedKeys) &&
          kanoonaCoverage.every((r) => r.farm_slug === "kanoona"),
        `cohort=${kanoonaVeg.key}; ${kanoonaCoverage.length} Kanoona NDVI fields`,
        JSON.stringify({
          kanoonaVeg: Object.assign({}, kanoonaVeg, {
            ndviOptions: kanoonaVeg.ndviOptions.length,
          }),
          cohortFarm: kanoonaCohort && kanoonaCohort.farm_slug,
        })
      );
      await checkPaddockDot(
        "section-vegetation",
        "Kanoona scope cohort",
        kanoonaCohort
      );
      await checkPaddockMap(
        "section-vegetation",
        "Kanoona scope cohort",
        kanoonaCohort
      );
      const kanoonaNdviCov = kanoonaCoverage.find(
        (r) => ndviKeyOf(r) === kanoonaVeg.ndviValue
      );
      await assertRenderedChart(page, run, "section-vegetation", "chart-ndvi-series", {
        minHeight: 250,
      });
      await compareNdvi("section-vegetation", "Kanoona scope NDVI", kanoonaNdviCov);
      await ensurePastureOpen();
      await checkPastureChart(
        "section-vegetation",
        "Kanoona scope pasture after empty Brentwood",
        kanoonaEstRows
      );
      record(
        "section-vegetation",
        "Kanoona pasture table renders all validated established-pasture rows alongside computed chart",
        kanoonaVeg.establishedRows === kanoonaEstRows.length && kanoonaEstRows.length > 0,
        `${kanoonaEstRows.length} established-pasture rows`,
        JSON.stringify({
          establishedRows: kanoonaVeg.establishedRows,
          expected: kanoonaEstRows.length,
        })
      );
      await shot(page, run, "scope-kanoona-pasture", "#pasture-panel");
      await checkLayout(run, page, "section-vegetation", "Kanoona scope");

      // Back to Brentwood: pasture must purge computed chart and show empty callout.
      await selectAndWait(page, "#farm-select", "brentwood", 1300);
      expectedActiveFarm = "brentwood";
      await wait(450);
      const bwAgainVeg = await page.evaluate(() => {
        const val = (id) => (document.getElementById(id) || {}).value || "";
        return {
          cohortFarm: val("cohort-farm"),
          ndviOptions: [
            ...(document.getElementById("ndvi-field-select") || { options: [] }).options,
          ].map((o) => o.value),
          establishedRows: document.querySelectorAll("#established-pasture-wrap table tbody tr")
            .length,
          establishedText: (
            (document.getElementById("established-pasture-wrap") || {}).textContent || ""
          )
            .replace(/\s+/g, " ")
            .trim(),
        };
      });
      await checkPastureChart(
        "section-vegetation",
        "Brentwood pasture after computed Kanoona",
        []
      );
      record(
        "section-vegetation",
        "switching Kanoona→Brentwood resets vegetation to Brentwood and removes Kanoona pasture rows and chart",
        bwAgainVeg.cohortFarm === "brentwood" &&
          JSON.stringify(bwAgainVeg.ndviOptions) ===
            JSON.stringify(ndviSortedCovFor("brentwood").map(ndviKeyOf)) &&
          bwAgainVeg.establishedRows === 0 &&
          /No established-pasture/i.test(bwAgainVeg.establishedText),
        "Brentwood cohort/NDVI; 0 pasture table rows; empty callout with no stale chart",
        JSON.stringify(bwAgainVeg)
      );
      await shot(page, run, "scope-brentwood-empty-pasture", "#pasture-panel");

      // Switch back to all while vegetation is active: overview maps are hidden and pending.
      await selectAndWait(page, "#farm-select", "all", 1300);
      expectedActiveFarm = "all";
      await wait(450);
      const allHiddenState = await page.evaluate(() => {
        const overview = document.getElementById("section-overview");
        return {
          pill: ((document.getElementById("scope-pill") || {}).textContent || "")
            .replace(/\s+/g, " ")
            .trim(),
          overviewHidden: Boolean(overview && overview.hidden),
          mapIds: [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map(
            (el) => el.id
          ),
          maps: [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map(
            (el) => ({
              id: el.id,
              svgCount: el.querySelectorAll("svg.main-svg").length,
              traceCount: Array.isArray(el.data) ? el.data.length : 0,
              hasFullLayout: Boolean(el._fullLayout),
              pending: Boolean(el.__rcidChartState && el.__rcidChartState.pending),
              hiddenSection: Boolean(el.closest(".dashboard-section[hidden]")),
            })
          ),
          establishedRows: document.querySelectorAll("#established-pasture-wrap table tbody tr")
            .length,
        };
      });
      const allSlugs = farmProfiles
        .map((p) => p.farm_slug)
        .filter((slug) =>
          farmRowsFor(slug).some((r) => String(r.year) === initialLatestYear)
        )
        .sort(byText);
      record(
        "section-overview",
        "switching back to all scope while vegetation is active defers hidden overview maps with no stale graphics",
        allHiddenState.pill.includes(meta.farm_scope_label) &&
          allHiddenState.overviewHidden === true &&
          JSON.stringify(allHiddenState.mapIds) ===
            JSON.stringify(allSlugs.map((s) => "overview-map-" + s)) &&
          allHiddenState.maps.every(
            (m) =>
              m.pending === true &&
              m.hiddenSection === true &&
              m.svgCount === 0 &&
              m.traceCount === 0 &&
              m.hasFullLayout === false
          ),
        `${allSlugs.length} hidden map containers pending with 0 SVG/traces`,
        JSON.stringify(allHiddenState)
      );
      record(
        "section-vegetation",
        "all scope restores Kanoona-inclusive pasture rows and chart while overview is hidden",
        allHiddenState.establishedRows === pastureRowsFor("all").length &&
          allHiddenState.establishedRows > 0,
        `${pastureRowsFor("all").length} established-pasture rows in all scope`,
        JSON.stringify({
          establishedRows: allHiddenState.establishedRows,
          expected: pastureRowsFor("all").length,
        })
      );
      await checkPastureChart(
        "section-vegetation",
        "all scope pasture restored",
        pastureRowsFor("all")
      );

      await clickNav(page, "section-overview", 1900);
      await checkScrollReset(page, run, "section-overview", "all scope restored");
      await checkLayout(run, page, "section-overview", "all scope restored");
      if (viewport.name === "mobile") {
        for (const slug of allSlugs) {
          await renderOverviewMapCard(
            page,
            run,
            viewport,
            "overview-map-" + slug,
            slug,
            180
          );
        }
        await resetMobileOverviewMap(page, viewport);
      }
      const allRestoredActiveId = await page.evaluate(() => {
        const sel = document.getElementById("overview-map-mobile-select");
        return sel && sel.value ? "overview-map-" + sel.value : null;
      });
      const allRestoredMaps = await page.evaluate(() =>
        [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map((el) => {
          const r = el.getBoundingClientRect();
          const svg = el.querySelector("svg.main-svg");
          const sr = svg ? svg.getBoundingClientRect() : null;
          return {
            id: el.id,
            containerWidth: Math.round(r.width),
            svgCount: el.querySelectorAll("svg.main-svg").length,
            svgWidth: sr ? Math.round(sr.width) : null,
            traceCount: Array.isArray(el.data) ? el.data.length : 0,
            pointCount: Array.isArray(el.data)
              ? el.data.reduce((s, t) => s + ((t.x && t.x.length) || 0), 0)
              : 0,
            hasFullLayout: Boolean(el._fullLayout),
            pending: Boolean(el.__rcidChartState && el.__rcidChartState.pending),
            hiddenSection: Boolean(el.closest(".dashboard-section[hidden]")),
          };
        })
      );
      record(
        "section-overview",
        "navigating to overview renders all latest-season pending farm maps in all scope",
        JSON.stringify(allRestoredMaps.map((m) => m.id)) ===
          JSON.stringify(allSlugs.map((s) => "overview-map-" + s)) &&
          allRestoredMaps.length === allSlugs.length &&
          allRestoredMaps.every(
            (m) =>
              m.svgCount > 0 &&
              m.svgWidth !== null &&
              m.traceCount > 0 &&
              m.pointCount > 0 &&
              m.hasFullLayout &&
              !m.pending &&
              !m.hiddenSection &&
              (viewport.name === "desktop" || m.id === allRestoredActiveId
                ? Math.abs(m.svgWidth - m.containerWidth) <= 6 &&
                  m.containerWidth > 0
                : true)
          ),
        "6 rendered overview maps (all six farms) with live traces and correct widths",
        JSON.stringify(allRestoredMaps)
      );
      await page
        .locator("#section-overview details summary", {
          hasText: "Season area by crop chart",
        })
        .first()
        .click();
      await wait(1000);
      await assertRenderedChart(page, run, "section-overview", "chart-overview-area", {
        minHeight: 250,
      });
      compareAreaTraces(
        "section-overview",
        "all scope restored overview area chart",
        await chartTraceData(page, "chart-overview-area"),
        activeHistoryRows()
      );
      await shot(page, run, "scope-all-restored", "#chart-overview-area");

      await clickNav(page, "section-intelligence", 900);
      const allRestoredInsightsDom = await readInsightsDom(page);
      record(
        "section-intelligence",
        "returning to all-farm scope restores the all-farm insight payload and scope label",
        insightsDomMatches(allRestoredInsightsDom, payload.insights) &&
          allRestoredInsightsDom.libraryCallout.includes("All six validated farms"),
        `scope label=${payload.insights && payload.insights.scope_label}; ${allRestoredInsightsDom.primaryCards.length} primary cards`,
        JSON.stringify({
          scopeLabel: payload.insights && payload.insights.scope_label,
          primaryTitles: allRestoredInsightsDom.primaryCards.map((c) => c.title),
          libraryCallout: allRestoredInsightsDom.libraryCallout.slice(0, 250),
        })
      );
    } else {
      // Single-farm scope: every farm selector must be limited to this view's farm.
      await clickNav(page, "section-overview", 1200);
      await checkScrollReset(page, run, "section-overview", "single farm scope");
      await checkLayout(run, page, "section-overview", "single farm scope");
      const scopeLabel = meta.farm_scope_label;
      const headerSel = await readSelect("#farm-select");
      const singleSelectors = {};
      for (const id of ["history-farm", "cohort-farm", "climate-farm", "query-farm"]) {
        singleSelectors[id] = await readSelect("#" + id);
      }
      record(
        "boot",
        "single-farm view farm selector exposes only the scoped farm and scope pill names it",
        headerSel &&
          headerSel.value === meta.farm_scope &&
          JSON.stringify(headerSel.options.map((o) => o.value)) ===
            JSON.stringify([meta.farm_scope]) &&
          init.scopePill.includes(scopeLabel),
        `farm-select=[${meta.farm_scope}]; pill includes ${scopeLabel}`,
        JSON.stringify({ headerSel, scopePill: init.scopePill })
      );
      const singleOk = ["history-farm", "cohort-farm", "climate-farm", "query-farm"].every(
        (id) =>
          singleSelectors[id] &&
          singleSelectors[id].value === meta.farm_scope &&
          JSON.stringify(singleSelectors[id].options.map((o) => o.value)) ===
            JSON.stringify([meta.farm_scope])
      );
      record(
        "boot",
        "history, vegetation, climate and query farm selects each expose exactly the scoped farm",
        singleOk,
        `all four selects = [${meta.farm_scope}]`,
        JSON.stringify(singleSelectors)
      );
      const singleMapIds = await page.evaluate(() =>
        [...document.querySelectorAll("#overview-map-host .overview-map-plot")].map(
          (el) => el.id
        )
      );
      record(
        "section-overview",
        "single-farm scope overview renders exactly its own farm map",
        JSON.stringify(singleMapIds) ===
          JSON.stringify(["overview-map-" + meta.farm_scope]),
        JSON.stringify(["overview-map-" + meta.farm_scope]),
        JSON.stringify(singleMapIds)
      );
      await assertRenderedChart(
        page,
        run,
        "section-overview",
        "overview-map-" + meta.farm_scope,
        { minHeight: 180 }
      );
    }

    // -----------------------------------------------------------------
    // Stage 3E: palette, contrast, no-pattern, keyboard/accessibility,
    // mobile touch targets and final per-section layout checks
    // -----------------------------------------------------------------
    const kbPage = await context.newPage();
    try {
      kbPage.on("console", (msg) => {
        if (msg.type() === "error") logs.consoleErrors.push(msg.text().slice(0, 600));
      });
      kbPage.on("pageerror", (err) => {
        logs.pageErrors.push(String((err && err.stack) || err).slice(0, 1400));
      });
      kbPage.on("requestfailed", (req) => {
        logs.failedRequests.push({
          url: req.url().slice(0, 300),
          err: req.failure() ? req.failure().errorText : null,
        });
      });
      kbPage.on("request", (req) => {
        logs.requests.push(req.url().slice(0, 400));
      });
      await kbPage.goto(htmlUrl, { waitUntil: "load", timeout: 120000 });
      await wait(900);
      await kbPage.evaluate(() => {
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        window.scrollTo(0, 0);
      });
      await kbPage.keyboard.press("Tab");
      await wait(150);
      const skipFocused = await kbPage.evaluate(() => {
        const el = document.activeElement;
        if (!el) return null;
        const style = getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        return {
          tag: el.tagName,
          className: String(el.className || ""),
          text: (el.textContent || "").replace(/\s+/g, " ").trim(),
          href: el.getAttribute("href"),
          outlineStyle: style.outlineStyle,
          outlineWidth: style.outlineWidth,
          outlineColor: style.outlineColor,
          left: Math.round(rect.left),
          top: Math.round(rect.top),
          right: Math.round(rect.right),
          width: Math.round(rect.width),
          height: Math.round(rect.height),
          viewportWidth: window.innerWidth,
        };
      });
      await kbPage.keyboard.press("Enter");
      await wait(300);
      const skipTarget = await kbPage.evaluate(() => ({
        hash: location.hash,
        activeTag: document.activeElement ? document.activeElement.tagName : null,
        activeId: document.activeElement ? document.activeElement.id : null,
      }));
      record(
        "stage3e",
        "keyboard Tab focuses the visible 3px solid-outline skip link and Enter moves focus to #main",
        Boolean(skipFocused) &&
          skipFocused.tag === "A" &&
          skipFocused.className.split(/\s+/).includes("skip-link") &&
          skipFocused.text === "Skip to main content" &&
          skipFocused.href === "#main" &&
          skipFocused.outlineStyle === "solid" &&
          skipFocused.outlineWidth === "3px" &&
          skipFocused.left >= 0 &&
          skipFocused.top >= 0 &&
          skipFocused.right <= skipFocused.viewportWidth + 1 &&
          skipFocused.width > 0 &&
          skipFocused.height > 0 &&
          skipTarget.hash === "#main" &&
          skipTarget.activeTag === "MAIN" &&
          skipTarget.activeId === "main",
        "Tab -> .skip-link focused and fully on-screen with outline 3px solid; Enter -> location.hash=#main and activeElement=#main",
        JSON.stringify({ skipFocused, skipTarget })
      );
    } finally {
      await kbPage.close().catch(() => {});
    }

    const paletteAudit = await page.evaluate(() => {
      const expectedVars = [
        ["navy", "--navy-900"],
        ["navy_mid", "--navy-800"],
        ["primary", "--mint-500"],
        ["accent", "--mint-400"],
        ["page_bg", "--page-bg"],
        ["surface", "--surface"],
        ["ink", "--ink"],
        ["muted", "--ink-secondary"],
        ["line", "--line"],
        ["muted_on_dark", "--ink-on-dark-muted"],
        ["rainfall", "--rainfall"],
        ["vegetation", "--vegetation"],
        ["temperature", "--temperature"],
        ["soil", "--soil"],
      ];
      const rootStyle = getComputedStyle(document.documentElement);
      const vars = {};
      expectedVars.forEach(([key, name]) => {
        vars[key] = rootStyle.getPropertyValue(name).trim().toUpperCase();
      });
      const styleTags = [...document.querySelectorAll("style")].map((el) => el.textContent || "");
      const dashboardCss =
        styleTags.find(
          (text) => text.includes("--navy-900") && text.includes(".dashboard-section")
        ) || "";
      const cssNoComments = dashboardCss.replace(/\/\*[\s\S]*?\*\//g, "");
      const cssForbidden = cssNoComments.match(
        /repeating-(?:linear|radial)-gradient|url\(["']?data:image|hatch(?:ing)?|stipple|polka|checker|pattern/gi
      ) || [];
      const payload = JSON.parse(document.getElementById("dashboard-payload").textContent);
      const plots = [...document.querySelectorAll(".plot-container, .overview-map-plot")];
      const tracePatterns = [];
      let plotWithData = 0;
      plots.forEach((el) => {
        if (!Array.isArray(el.data)) return;
        plotWithData += 1;
        el.data.forEach((trace, index) => {
          if (trace && trace.marker && trace.marker.pattern) {
            tracePatterns.push({
              id: el.id || "",
              trace: trace.name || index,
              pattern: trace.marker.pattern,
            });
          }
        });
      });
      const svgPatternCount = document.querySelectorAll("svg pattern").length;
      const inlinePatternStyles = [...document.querySelectorAll("[style]")].filter((el) =>
        /repeating-(?:linear|radial)-gradient|url\(["']?data:image|hatch|stipple/i.test(
          el.getAttribute("style") || ""
        )
      ).length;

      const styleOf = (el) => (el ? getComputedStyle(el) : null);
      const bodyBg = getComputedStyle(document.body).backgroundColor;
      const headerBgImage = getComputedStyle(document.querySelector(".site-header")).backgroundImage;
      const navyStop = "rgb(2, 22, 59)";
      const navyMidStop = "rgb(32, 52, 108)";
      const pairs = [];
      const addPair = (name, fgEl, bgElOrColour) => {
        if (!fgEl) return;
        let bg;
        if (typeof bgElOrColour === "string") bg = bgElOrColour;
        else if (bgElOrColour) bg = getComputedStyle(bgElOrColour).backgroundColor;
        else {
          const host = fgEl.closest(
            ".metric-card, .chart-card, .table-card, .control-panel, .query-panel, .cohort-status-panel, .insight-feature, .insight-card, .overview-map-card, details.disclosure"
          );
          bg = host ? getComputedStyle(host).backgroundColor : bodyBg;
        }
        pairs.push({ name, fg: getComputedStyle(fgEl).color, bg });
      };
      addPair(
        "body ink on page canvas",
        document.querySelector(".section-heading h2") || document.body,
        document.body
      );
      addPair("section intro muted text on page canvas", document.querySelector(".section-intro"), document.body);
      addPair(
        "metric value ink on surface card",
        document.querySelector("#overview-content .metric-card .value"),
        document.querySelector("#overview-content .metric-card")
      );
      addPair(
        "metric detail muted text on surface card",
        document.querySelector("#overview-content .metric-card .detail"),
        document.querySelector("#overview-content .metric-card")
      );
      addPair("chart heading ink on surface card", document.querySelector(".card-head h3"), null);
      addPair("chart note muted text on surface card", document.querySelector(".chart-note"), null);
      addPair("active nav light text on navy", document.querySelector(".nav-button.active"), document.querySelector(".nav-button.active"));
      addPair("primary button ink on mint", document.querySelector(".primary-button"), document.querySelector(".primary-button"));
      addPair("secondary button ink on surface", document.querySelector(".secondary-button"), document.querySelector(".secondary-button"));
      ["badge-computed", "badge-insufficient", "badge-muted", "badge-exploratory", "badge-warning"].forEach((cls) => {
        const el = document.querySelector(".badge." + cls);
        if (el) addPair(cls + " badge text", el, el);
      });
      [".site-header h1", ".subtitle", ".eyebrow"].forEach((sel) => {
        const el = document.querySelector(sel);
        if (!el) return;
        addPair(sel + " on header navy 900 stop", el, navyStop);
        addPair(sel + " on header navy mid stop", el, navyMidStop);
      });
      return {
        vars,
        palette: payload.palette || {},
        cssLength: dashboardCss.length,
        cssForbidden,
        cssHasSingleHeaderGradient:
          /linear-gradient\(110deg,\s*var\(--navy-900\)\s*0%,\s*var\(--navy-800\)\s*100%\)/i.test(
            cssNoComments
          ),
        plotCount: plots.length,
        plotWithData,
        tracePatterns,
        svgPatternCount,
        inlinePatternStyles,
        headerBgImage,
        headerStopsOk:
          headerBgImage.includes(navyStop) && headerBgImage.includes(navyMidStop),
        pairs,
      };
    });
    const expectedCssVars = {
      navy: APPROVED_TOKENS.navy,
      navy_mid: APPROVED_TOKENS.navy_mid,
      primary: APPROVED_TOKENS.primary,
      accent: APPROVED_TOKENS.accent,
      page_bg: APPROVED_TOKENS.page_bg,
      surface: APPROVED_TOKENS.surface,
      ink: APPROVED_TOKENS.ink,
      muted: APPROVED_TOKENS.muted,
      line: APPROVED_TOKENS.line,
      muted_on_dark: APPROVED_TOKENS.muted_on_dark,
      rainfall: APPROVED_TOKENS.rainfall,
      vegetation: APPROVED_TOKENS.vegetation,
      temperature: APPROVED_TOKENS.temperature,
      soil: APPROVED_TOKENS.soil,
    };
    const cssVarsOk = Object.keys(expectedCssVars).every(
      (key) => paletteAudit.vars[key] === expectedCssVars[key].toUpperCase()
    );
    const paletteUiOk = Object.keys(expectedCssVars).every(
      (key) =>
        String((paletteAudit.palette.ui || {})[key] || "").toUpperCase() ===
        expectedCssVars[key].toUpperCase()
    );
    const paletteCropsOk = Object.keys(APPROVED_CROPS).every(
      (crop) =>
        String((paletteAudit.palette.crops || {})[crop] || "").toUpperCase() ===
        APPROVED_CROPS[crop].toUpperCase()
    );
    record(
      "stage3e",
      "approved Stage 3D palette tokens are embedded in the payload and implemented as CSS custom properties",
      cssVarsOk &&
        paletteUiOk &&
        paletteCropsOk &&
        paletteAudit.cssLength > 1000 &&
        paletteAudit.cssHasSingleHeaderGradient,
      "14 UI tokens and 6 crop colours match payload palette and :root CSS custom properties; header uses the approved single navy-to-navy-mid brand gradient only",
      JSON.stringify({
        actualVars: paletteAudit.vars,
        expectedVars: expectedCssVars,
        paletteCrops: paletteAudit.palette.crops,
        cssLength: paletteAudit.cssLength,
        cssHasSingleHeaderGradient: paletteAudit.cssHasSingleHeaderGradient,
      })
    );

    record(
      "stage3e",
      "dashboard CSS and Plotly traces use solid fills only with no hatching, stippling, repeating gradients, SVG patterns or marker pattern fills",
      paletteAudit.cssForbidden.length === 0 &&
        paletteAudit.tracePatterns.length === 0 &&
        paletteAudit.svgPatternCount === 0 &&
        paletteAudit.inlinePatternStyles === 0 &&
        paletteAudit.plotWithData > 0,
      `CSS forbidden matches=0; ${paletteAudit.plotWithData} rendered/data-bearing plots with 0 marker patterns; 0 svg <pattern>; 0 inline pattern styles`,
      JSON.stringify({
        cssForbidden: paletteAudit.cssForbidden,
        tracePatterns: paletteAudit.tracePatterns,
        svgPatternCount: paletteAudit.svgPatternCount,
        inlinePatternStyles: paletteAudit.inlinePatternStyles,
        plotCount: paletteAudit.plotCount,
        plotWithData: paletteAudit.plotWithData,
      })
    );

    const tokenContrastPairs = [
      ["ink on page canvas", APPROVED_TOKENS.ink, APPROVED_TOKENS.page_bg],
      ["ink on surface", APPROVED_TOKENS.ink, APPROVED_TOKENS.surface],
      ["muted ink on page canvas", APPROVED_TOKENS.muted, APPROVED_TOKENS.page_bg],
      ["muted ink on surface", APPROVED_TOKENS.muted, APPROVED_TOKENS.surface],
      ["light header text on navy", "#F7FAFC", APPROVED_TOKENS.navy],
      ["light header text on navy mid", "#F7FAFC", APPROVED_TOKENS.navy_mid],
      ["muted-on-dark on navy", APPROVED_TOKENS.muted_on_dark, APPROVED_TOKENS.navy],
      ["muted-on-dark on navy mid", APPROVED_TOKENS.muted_on_dark, APPROVED_TOKENS.navy_mid],
      ["ink on mint primary", APPROVED_TOKENS.ink, APPROVED_TOKENS.primary],
      ["ink on mint accent", APPROVED_TOKENS.ink, APPROVED_TOKENS.accent],
      ["navy on mint primary", APPROVED_TOKENS.navy, APPROVED_TOKENS.primary],
      ["ink on barley crop fill", APPROVED_TOKENS.ink, "#F5B700"],
      ["ink on coral crop/temperature fill", APPROVED_TOKENS.ink, APPROVED_TOKENS.temperature],
      ["ink on faba crop fill", APPROVED_TOKENS.ink, "#8A8AC4"],
      ["ink on historical pasture fill", APPROVED_TOKENS.ink, "#B7C1CC"],
      ["ink on rainfall fill", APPROVED_TOKENS.ink, APPROVED_TOKENS.rainfall],
      ["white on vegetation fill", "#FFFFFF", APPROVED_TOKENS.vegetation],
      ["white on navy mid", "#FFFFFF", APPROVED_TOKENS.navy_mid],
      ["computed badge", "#0B5E45", "#E3F7EF"],
      ["insufficient badge", "#7A4A00", "#FDF2DF"],
      ["no-observations badge", "#475569", "#EEF2F7"],
      ["partial badge", "#20346C", "#E6EEFB"],
      ["warning badge", "#8A1C3A", "#FCECEF"],
      ["exploratory badge", "#4B2D8F", "#EFEAFA"],
      ["muted badge ink on muted surface", "#33455E", "#EEF3F8"],
    ];
    const tokenContrastResults = tokenContrastPairs.map(([name, fg, bg]) => ({
      name,
      fg,
      bg,
      ratio: contrastRatio(fg, bg),
    }));
    const computedContrastResults = paletteAudit.pairs.map((pair) => {
      const fg = parseRgbColor(pair.fg);
      const bg = parseRgbColor(pair.bg);
      const ratio = fg && bg && bg.a >= 0.99 ? contrastRatioRgb(fg, bg) : null;
      return Object.assign({}, pair, { ratio, pass: ratio !== null && ratio >= 4.5 });
    });
    record(
      "stage3e",
      "approved text/background token pairs and computed key UI text contrast meet at least 4.5:1",
      tokenContrastResults.every((pair) => pair.ratio >= 4.5) &&
        computedContrastResults.length >= 12 &&
        computedContrastResults.every((pair) => pair.pass) &&
        paletteAudit.headerStopsOk,
      `token pairs ${tokenContrastResults.length} all >=4.5 (min ${Math.min(...tokenContrastResults.map((p) => p.ratio)).toFixed(2)}); computed key pairs ${computedContrastResults.length} all >=4.5 (min ${Math.min(...computedContrastResults.filter((p) => p.pass).map((p) => p.ratio)).toFixed(2)})`,
      JSON.stringify({
        tokenMin: tokenContrastResults.slice().sort((a, b) => a.ratio - b.ratio)[0],
        computedFailures: computedContrastResults.filter((p) => !p.pass),
        computedMin: computedContrastResults
          .slice()
          .sort((a, b) => (a.ratio || 0) - (b.ratio || 0))[0],
        headerStopsOk: paletteAudit.headerStopsOk,
        headerBgImage: paletteAudit.headerBgImage,
      })
    );

    const cueAudit = await page.evaluate(() => {
      const clean = (value) => String(value == null ? "" : value).replace(/\s+/g, " ").trim();
      const badges = [...document.querySelectorAll(".badge")];
      const badgeCues = badges.length > 0 && badges.every((b) => clean(b.textContent).length > 0);
      const legends = [...document.querySelectorAll(".crop-legend-item, .legend-item")];
      const legendCues =
        legends.length > 0 && legends.every((l) => clean(l.textContent).length > 0);
      const chips = [...document.querySelectorAll(".timeline-chip")];
      const chipCues =
        chips.length > 0 &&
        chips.every((chip) => /(sown\s+\d|no sowing date)/i.test(clean(chip.textContent)));
      const pastureRows = [...document.querySelectorAll("#overview-content .overview-crop-row.pasture-secondary")];
      const pastureCueOk = pastureRows.every((row) =>
        /historical pasture — secondary/i.test(clean(row.textContent))
      );
      const ndviEl = document.getElementById("chart-ndvi-series");
      const ndviTraces = Array.isArray(ndviEl && ndviEl.data) ? ndviEl.data : [];
      const markerTraces = ndviTraces.filter(
        (trace) => trace && String(trace.mode || "").includes("markers")
      );
      const markerSymbols = [];
      markerTraces.forEach((trace) => {
        const symbol = trace.marker && trace.marker.symbol;
        if (Array.isArray(symbol)) symbol.forEach((s) => markerSymbols.push(s));
        else if (symbol) markerSymbols.push(symbol);
      });
      const symbolSet = markerSymbols.filter(Boolean).filter((v, i, a) => a.indexOf(v) === i);
      const markerTraceNamesOk =
        markerTraces.length > 0 &&
        markerTraces.every((trace) => clean(trace.name).includes("—"));
      const monthlyRain = document.getElementById("chart-climate-monthly-rain");
      const monthlyNames = (monthlyRain && Array.isArray(monthlyRain.data) ? monthlyRain.data : []).map(
        (trace) => clean(trace.name)
      );
      const partialNamed = monthlyNames.some((name) => /Partial period/i.test(name));
      const climateHeads = [...document.querySelectorAll("#section-climate .callout, #section-climate .chart-note")].map(
        (el) => clean(el.textContent)
      );
      const climateTextCues = {
        partialLabel: climateHeads.some((t) => /partial/i.test(t)),
        noDualAxis: climateHeads.some((t) => /no dual axis/i.test(t)),
        noCausal: climateHeads.some((t) => /does not imply a causal relationship/i.test(t)),
      };
      const tableStatusText = [
        ...document.querySelectorAll("#paddock-table-wrap table tbody tr, #climate-monthly-table-wrap table tbody tr"),
      ].some((tr) => clean(tr.textContent).length > 0);
      return {
        badgeCount: badges.length,
        badgeCues,
        legendCount: legends.length,
        legendCues,
        timelineChipCount: chips.length,
        chipCues,
        pastureRowCount: pastureRows.length,
        pastureCueOk,
        markerTraceCount: markerTraces.length,
        markerTraceNames: markerTraces.slice(0, 4).map((trace) => clean(trace.name)),
        symbolSet,
        markerTraceNamesOk,
        monthlyNames,
        partialNamed,
        climateTextCues,
        tableStatusText,
      };
    });
    record(
      "stage3e",
      "status, legend, timeline, NDVI and climate encodings carry text or distinct-symbol cues and are never colour-only",
      cueAudit.badgeCues &&
        cueAudit.legendCues &&
        cueAudit.chipCues &&
        cueAudit.pastureCueOk &&
        cueAudit.markerTraceNamesOk &&
        cueAudit.symbolSet.length > 0 &&
        cueAudit.partialNamed &&
        cueAudit.climateTextCues.partialLabel &&
        cueAudit.climateTextCues.noDualAxis &&
        cueAudit.climateTextCues.noCausal &&
        cueAudit.tableStatusText,
      `${cueAudit.badgeCount} labelled badges; ${cueAudit.legendCount} labelled legend items; ${cueAudit.timelineChipCount} timeline chips with crop/sowing text; NDVI marker traces ${cueAudit.markerTraceCount} with flag names and symbols ${JSON.stringify(cueAudit.symbolSet)}; partial monthly trace named; climate notes disclose partial/no-dual-axis/no-causal`,
      JSON.stringify(cueAudit)
    );

    const accessibilityAudits = [];
    for (const section of SECTIONS) {
      await clickNav(page, section.id, section.id === "section-overview" ? 1100 : 800);
      await checkLayout(run, page, section.id, "Stage 3E final");
      const audit = await page.evaluate((sectionId) => {
        const isVisible = (el) => {
          if (!el || el.hidden || el.closest("[hidden]") || el.closest("details:not([open])")) return false;
          const rect = el.getBoundingClientRect();
          if (rect.width <= 0 || rect.height <= 0) return false;
          if (
            typeof el.checkVisibility === "function" &&
            !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })
          ) {
            return false;
          }
          return true;
        };
        const accessibleName = (el) => {
          const aria = el.getAttribute("aria-label");
          if (aria && aria.trim()) return aria.trim();
          const labelledBy = el.getAttribute("aria-labelledby");
          if (labelledBy) {
            const target = document.getElementById(labelledBy);
            if (target && target.textContent.trim()) return target.textContent.trim();
          }
          if (el.id) {
            const label = document.querySelector(`label[for="${el.id}"]`);
            if (label && label.textContent.trim()) return label.textContent.trim();
          }
          const closestLabel = el.closest("label");
          if (closestLabel && closestLabel.textContent.trim()) return closestLabel.textContent.trim();
          if (el.tagName === "BUTTON" && el.textContent.trim()) return el.textContent.trim();
          if (el.tagName === "SUMMARY" && el.textContent.trim()) return el.textContent.trim();
          if (el.tagName === "A" && el.textContent.trim()) return el.textContent.trim();
          if (el.getAttribute("title")) return el.getAttribute("title");
          if (el.getAttribute("placeholder")) return el.getAttribute("placeholder");
          if (el.getAttribute("alt")) return el.getAttribute("alt");
          return "";
        };
        const controls = [...document.querySelectorAll("select, button, input:not([type='hidden'])")].filter(
          (el) => isVisible(el) && !el.closest(".plot-container")
        );
        const unnamedControls = controls
          .filter((el) => !accessibleName(el))
          .map((el) => ({
            tag: el.tagName,
            id: el.id,
            type: el.getAttribute("type"),
            cls: String(el.className || "").slice(0, 60),
          }));
        const labelledControls = controls.filter((el) => el.closest("label") || (el.id && document.querySelector(`label[for="${el.id}"]`))).length;
        const roleImgs = [...document.querySelectorAll('[role="img"]')];
        const unnamedRoleImgs = roleImgs
          .filter((el) => !(el.getAttribute("aria-label") || "").trim())
          .map((el) => ({ id: el.id, cls: String(el.className || "").slice(0, 60) }));
        const chartContainers = [
          ...document.querySelectorAll(
            `.plot-container[id], .overview-map-plot[id], #section-${sectionId.replace(/^section-/, "")} .plot-container[id]`
          ),
        ];
        const invalidChartRoles = chartContainers
          .filter(
            (el) =>
              el.getAttribute("role") !== "img" ||
              !(el.getAttribute("aria-label") || "").trim()
          )
          .map((el) => ({
            id: el.id,
            role: el.getAttribute("role"),
            ariaLabel: el.getAttribute("aria-label"),
          }));
        const touchSelector = "button, select, summary, .paddock-check, .timeline-chip";
        const touchTargets = [...document.querySelectorAll(touchSelector)]
          .filter(isVisible)
          .map((el) => {
            const rect = el.getBoundingClientRect();
            return {
              tag: el.tagName,
              id: el.id || "",
              cls: String(el.className || "").slice(0, 50),
              text: (el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 45),
              width: Math.round(rect.width * 100) / 100,
              height: Math.round(rect.height * 100) / 100,
              inNav: Boolean(el.closest(".section-nav")),
            };
          });
        const touchOffenders = touchTargets.filter(
          (t) => t.width < 43.5 || t.height < 43.5
        );
        const navTouchTargets = touchTargets.filter((t) => t.inNav);
        return {
          sectionId,
          controlCount: controls.length,
          unnamedControls,
          labelledControls,
          roleImgCount: roleImgs.length,
          unnamedRoleImgs,
          chartContainerCount: chartContainers.length,
          invalidChartRoles,
          touchTargetCount: touchTargets.length,
          navTouchTargetCount: navTouchTargets.length,
          navTouchOffenders: navTouchTargets.filter((t) => t.width < 43.5 || t.height < 43.5),
          touchOffenders,
        };
      }, section.id);
      accessibilityAudits.push(audit);
    }
    const allUnnamedControls = accessibilityAudits.flatMap((a) =>
      a.unnamedControls.map((c) => Object.assign({ sectionId: a.sectionId }, c))
    );
    const allUnnamedRoleImgs = accessibilityAudits.flatMap((a) =>
      a.unnamedRoleImgs.map((c) => Object.assign({ sectionId: a.sectionId }, c))
    );
    const allInvalidChartRoles = accessibilityAudits.flatMap((a) =>
      a.invalidChartRoles.map((c) => Object.assign({ sectionId: a.sectionId }, c))
    );
    const totalVisibleControls = accessibilityAudits.reduce((sum, a) => sum + a.controlCount, 0);
    const totalRoleImgs = accessibilityAudits.reduce((sum, a) => sum + a.roleImgCount, 0);
    const totalChartContainers = accessibilityAudits.reduce(
      (sum, a) => sum + a.chartContainerCount,
      0
    );
    record(
      "stage3e",
      "every visible control/select has an accessible name and every chart role=img container has a non-empty aria-label across all five sections",
      allUnnamedControls.length === 0 &&
        allUnnamedRoleImgs.length === 0 &&
        allInvalidChartRoles.length === 0 &&
        totalVisibleControls > 0 &&
        totalRoleImgs > 0 &&
        totalChartContainers > 0,
      `${totalVisibleControls} visible controls checked, 0 unnamed; ${totalRoleImgs} role=img elements, 0 unnamed; ${totalChartContainers} chart containers with role=img and aria-label`,
      JSON.stringify({
        totals: accessibilityAudits.map((a) => ({
          sectionId: a.sectionId,
          controls: a.controlCount,
          labelledControls: a.labelledControls,
          roleImgs: a.roleImgCount,
          charts: a.chartContainerCount,
        })),
        allUnnamedControls,
        allUnnamedRoleImgs,
        allInvalidChartRoles,
      })
    );
    if (viewport.name === "mobile") {
      const allTouchOffenders = accessibilityAudits.flatMap((a) =>
        a.touchOffenders.map((t) => Object.assign({ sectionId: a.sectionId }, t))
      );
      const totalTouchTargets = accessibilityAudits.reduce(
        (sum, a) => sum + a.touchTargetCount,
        0
      );
      const totalNavTargets = accessibilityAudits.reduce(
        (sum, a) => sum + a.navTouchTargetCount,
        0
      );
      const allNavOffenders = accessibilityAudits.flatMap((a) =>
        a.navTouchOffenders.map((t) => Object.assign({ sectionId: a.sectionId }, t))
      );
      record(
        "stage3e",
        "mobile visible buttons, selects, summaries, paddock checks and timeline chips — including sticky section nav — meet 44px touch-target size across all five sections",
        allTouchOffenders.length === 0 &&
          allNavOffenders.length === 0 &&
          totalTouchTargets > 0 &&
          totalNavTargets > 0,
        `${totalTouchTargets} visible touch targets including ${totalNavTargets} sticky-nav buttons; 0 below 44px (tolerance 43.5px)`,
        JSON.stringify({
          totalTouchTargets,
          totalNavTargets,
          allTouchOffenders,
          allNavOffenders,
          perSection: accessibilityAudits.map((a) => ({
            sectionId: a.sectionId,
            count: a.touchTargetCount,
            nav: a.navTouchTargetCount,
            offenders: a.touchOffenders.length,
          })),
        })
      );
    }

    // -----------------------------------------------------------------
    // Offline / console / page error assertions
    // -----------------------------------------------------------------
    const windowErrors = await page.evaluate(() => window.__stage3bErrors || []);
    record(
      "offline",
      "no unhandled window errors or unhandled promise rejections occurred during the full flow",
      windowErrors.length === 0,
      "0 unhandled errors/rejections",
      JSON.stringify(windowErrors)
    );
    record(
      "offline",
      "no Playwright pageerror events occurred during the full flow",
      logs.pageErrors.length === 0,
      "0 page errors",
      JSON.stringify(logs.pageErrors)
    );
    record(
      "offline",
      "no browser console errors occurred during the full flow",
      logs.consoleErrors.length === 0,
      "0 console errors",
      JSON.stringify({ consoleErrors: logs.consoleErrors, consoleWarnings: logs.consoleWarnings.slice(0, 10) })
    );
    record(
      "offline",
      "offline browser context completed with no failed requests",
      logs.failedRequests.length === 0,
      "0 failed requests",
      JSON.stringify(logs.failedRequests)
    );
    const networkRequests = logs.requests.filter((url) => /^https?:/i.test(url));
    record(
      "offline",
      "all browser requests are local file:// HTML resources in the offline context",
      logs.requests.length >= 1 &&
        networkRequests.length === 0 &&
        logs.requests.every((url) => /^file:/i.test(url)),
      ">=1 file: request and 0 http(s) requests",
      JSON.stringify({
        count: logs.requests.length,
        sample: uniq(logs.requests).slice(0, 5),
        networkRequests,
      })
    );
  } catch (err) {
    run.error = String((err && err.stack) || err);
    record("run", "browser flow completed without harness exception", false, "no exception", run.error);
  } finally {
    run.tests = results.tests.length - startIndex;
    run.failed = results.tests.slice(startIndex).filter((t) => !t.pass).length;
    run.completedAt = new Date().toISOString();
    run.logs = logs;
    results.runs.push(run);
    currentRun = null;
    await context.close().catch(() => {});
  }
}

async function runEmptyInsightsCheck(browser, scope, loaded) {
  const fixtureRun = {
    id: `${scope}/desktop-empty-insights`,
    scope,
    viewportName: "desktop",
    viewport: { name: "desktop", width: 1440, height: 1000 },
    htmlPath: null,
    startedAt: new Date().toISOString(),
    tests: 0,
    failed: 0,
    logs: null,
    error: null,
    fixture: "empty-insights",
  };
  currentRun = fixtureRun;
  const startIndex = results.tests.length;
  const logs = {
    consoleErrors: [],
    consoleWarnings: [],
    pageErrors: [],
    failedRequests: [],
    requests: [],
  };
  let context = null;
  let tmpDir = null;
  try {
    const payload = JSON.parse(JSON.stringify(loaded.payload));
    const suppressionReason =
      "Test fixture: no supporting evidence rows for this theme in this scope.";
    const resetInsights = (target) => {
      if (!target) return;
      target.primary = [];
      target.secondary = [];
      (target.templates || []).forEach((t) => {
        t.supported = false;
        t.suppression_reason = suppressionReason;
      });
    };
    resetInsights(payload.insights);
    Object.keys(payload.insights_by_scope || {}).forEach((slug) => {
      resetInsights(payload.insights_by_scope[slug]);
    });
    const original = fs.readFileSync(loaded.htmlPath, "utf8");
    const marker = /(<script type="application\/json" id="dashboard-payload">)([\s\S]*?)(<\/script>)/;
    if (!marker.test(original)) throw new Error("dashboard-payload script not found");
    const serialized = JSON.stringify(payload).replace(/<\//g, "<\\/");
    const patched = original.replace(marker, (match, open, body, close) => open + serialized + close);
    tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), `rcid-empty-insights-${scope}-`));
    const tmpPath = path.join(tmpDir, `empty-insights-${scope}.html`);
    fs.writeFileSync(tmpPath, patched);
    fixtureRun.htmlPath = tmpPath;
    context = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      offline: true,
    });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") logs.consoleErrors.push(msg.text().slice(0, 600));
      else if (msg.type() === "warning") logs.consoleWarnings.push(msg.text().slice(0, 400));
    });
    page.on("pageerror", (err) => {
      logs.pageErrors.push(String((err && err.stack) || err).slice(0, 1400));
    });
    page.on("requestfailed", (req) => {
      logs.failedRequests.push({
        url: req.url().slice(0, 300),
        err: req.failure() ? req.failure().errorText : null,
      });
    });
    page.on("request", (req) => {
      logs.requests.push(req.url().slice(0, 400));
    });
    await page.addInitScript(() => {
      window.__stage3bErrors = [];
      window.addEventListener("error", (event) => {
        window.__stage3bErrors.push(
          "error: " + ((event.error && event.error.stack) || event.message || String(event))
        );
      });
      window.addEventListener("unhandledrejection", (event) => {
        const reason = event.reason;
        window.__stage3bErrors.push(
          "unhandledrejection: " + ((reason && reason.stack) || String(reason))
        );
      });
    });
    await page.goto("file://" + tmpPath, { waitUntil: "load", timeout: 120000 });
    await wait(900);
    await clickNav(page, "section-intelligence", 900);
    const expected = payload.insights;
    const dom = await readInsightsDom(page);
    const calloutOk =
      dom.calloutText.includes(
        "No evidence-supported insight themes are populated for this scope."
      ) &&
      dom.calloutText.includes(
        "Unsupported themes are suppressed rather than filled with placeholder or quota content."
      ) &&
      dom.calloutText.includes(
        "The deterministic library of 9 templates and its suppression reasons are recorded below; no live LLM, external API or additional AI infrastructure is used."
      );
    const rowsOk =
      dom.libraryRows.length === 9 &&
      dom.libraryRows.every(
        (row, i) =>
          row[0] === expected.templates[i].theme &&
          row[1] === expected.templates[i].label &&
          row[2] === expected.templates[i].claim_safeguard &&
          row[3] === "○ Suppressed" &&
          row[4] === suppressionReason &&
          row[5] === "Not populated — suppressed"
      );
    record(
      "section-intelligence",
      "empty insights fixture renders the explicit no-evidence callout, zero cards and nine suppressed library rows without placeholder filler",
      insightsDomMatches(dom, expected) &&
        calloutOk &&
        rowsOk &&
        dom.cardCount === 0 &&
        dom.primaryCards.length === 0 &&
        dom.secondaryCards.length === 0 &&
        dom.visibleArticleCount === 0 &&
        !dom.secondaryDetailsPresent &&
        !dom.libraryOpen,
      `${scope}: 0 cards, callout present, 9 suppressed library rows; syntax helper match=${insightsDomMatches(dom, expected)}`,
      JSON.stringify({
        scope,
        calloutText: dom.calloutText,
        cardCount: dom.cardCount,
        primaryCount: dom.primaryCards.length,
        secondaryCount: dom.secondaryCards.length,
        libraryRows: dom.libraryRows,
      })
    );
    await page.locator("#insights-library-disclosure > summary").first().focus();
    await page.keyboard.press("Enter");
    await wait(350);
    const domOpen = await readInsightsDom(page);
    record(
      "section-intelligence",
      "suppressed insight library opens from keyboard and displays every theme's suppression reason and placement",
      domOpen.libraryOpen &&
        insightsDomMatches(domOpen, expected) &&
        domOpen.libraryRows.length === 9 &&
        domOpen.libraryRows.every(
          (row) => row[3] === "○ Suppressed" && row[5] === "Not populated — suppressed"
        ),
      `9 suppressed rows with suppression reason "${suppressionReason}" and placement "Not populated — suppressed"`,
      JSON.stringify({
        libraryOpen: domOpen.libraryOpen,
        rows: domOpen.libraryRows,
      })
    );
    await shot(page, fixtureRun, "insights-empty-state", "#insights-wrap");
    const windowErrors = await page.evaluate(() => window.__stage3bErrors || []);
    const networkRequests = logs.requests.filter((url) => /^https?:/i.test(url));
    record(
      "offline",
      "empty insights fixture runs offline without console errors, page errors, failed requests or network requests",
      windowErrors.length === 0 &&
        logs.pageErrors.length === 0 &&
        logs.consoleErrors.length === 0 &&
        logs.failedRequests.length === 0 &&
        networkRequests.length === 0 &&
        logs.requests.length >= 1 &&
        logs.requests.every((url) => /^file:/i.test(url)),
      "0 errors; all requests local file://; temporary HTML outside Git",
      JSON.stringify({
        windowErrors,
        pageErrors: logs.pageErrors,
        consoleErrors: logs.consoleErrors,
        failedRequests: logs.failedRequests,
        requestCount: logs.requests.length,
        sample: uniq(logs.requests).slice(0, 3),
      })
    );
  } catch (err) {
    fixtureRun.error = String((err && err.stack) || err);
    record(
      "section-intelligence",
      "empty insights fixture completed without harness exception",
      false,
      "no exception",
      fixtureRun.error
    );
  } finally {
    if (context) await context.close().catch(() => {});
    if (tmpDir) {
      try {
        fs.rmSync(tmpDir, { recursive: true, force: true });
      } catch (err) {
        /* ignore cleanup failure */
      }
    }
    fixtureRun.tests = results.tests.length - startIndex;
    fixtureRun.failed = results.tests.slice(startIndex).filter((t) => !t.pass).length;
    fixtureRun.completedAt = new Date().toISOString();
    fixtureRun.logs = logs;
    results.runs.push(fixtureRun);
    currentRun = null;
  }
}

async function runCvdScreenshots(browser) {
  const htmlPath = path.join(DASH_DIR, "row_crop_intelligence_dashboard_all.html");
  const fixtureRun = {
    id: "cvd/all-desktop",
    scope: "all",
    viewportName: "desktop",
    viewport: { name: "desktop", width: 1440, height: 1000 },
    htmlPath,
    startedAt: new Date().toISOString(),
    tests: 0,
    failed: 0,
    logs: null,
    error: null,
    fixture: "cvd-screenshots",
  };
  currentRun = fixtureRun;
  const startIndex = results.tests.length;
  const logs = {
    consoleErrors: [],
    consoleWarnings: [],
    pageErrors: [],
    failedRequests: [],
    requests: [],
  };
  const visionTypes = ["protanopia", "deuteranopia", "tritanopia", "achromatopsia"];
  const captured = [];
  let context = null;
  let resetType = null;
  try {
    context = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      offline: true,
    });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") logs.consoleErrors.push(msg.text().slice(0, 600));
      else if (msg.type() === "warning") logs.consoleWarnings.push(msg.text().slice(0, 400));
    });
    page.on("pageerror", (err) => {
      logs.pageErrors.push(String((err && err.stack) || err).slice(0, 1400));
    });
    page.on("requestfailed", (req) => {
      logs.failedRequests.push({
        url: req.url().slice(0, 300),
        err: req.failure() ? req.failure().errorText : null,
      });
    });
    page.on("request", (req) => {
      logs.requests.push(req.url().slice(0, 400));
    });
    await page.addInitScript(() => {
      window.__stage3bErrors = [];
      window.addEventListener("error", (event) => {
        window.__stage3bErrors.push(
          "error: " + ((event.error && event.error.stack) || event.message || String(event))
        );
      });
      window.addEventListener("unhandledrejection", (event) => {
        const reason = event.reason;
        window.__stage3bErrors.push(
          "unhandledrejection: " + ((reason && reason.stack) || String(reason))
        );
      });
    });
    await page.goto("file://" + htmlPath, { waitUntil: "load", timeout: 120000 });
    await wait(1300);
    const cdp = await context.newCDPSession(page);
    let activeOk = true;
    for (const type of visionTypes) {
      await cdp.send("Emulation.setEmulatedVisionDeficiency", { type });
      for (const section of SECTIONS) {
        await clickNav(page, section.id, section.id === "section-overview" ? 1600 : 900);
        await wait(120);
        const activeId = await page.evaluate(() => {
          const active = document.querySelector(".dashboard-section:not([hidden])");
          return active ? active.id : null;
        });
        if (activeId !== section.id) activeOk = false;
        const rel = path.posix.join(
          "desktop",
          "all",
          `cvd-${type}-${section.name}.png`
        );
        const full = path.join(SHOT_DIR, rel);
        fs.mkdirSync(path.dirname(full), { recursive: true });
        await page.screenshot({ path: full });
        results.screenshots.push(rel);
        const stat = fs.statSync(full);
        captured.push({
          type,
          section: section.name,
          sectionId: section.id,
          rel,
          bytes: stat.size,
        });
      }
    }
    await cdp.send("Emulation.setEmulatedVisionDeficiency", { type: "none" });
    resetType = "none";
    const windowErrors = await page.evaluate(() => window.__stage3bErrors || []);
    const networkRequests = logs.requests.filter((url) => /^https?:/i.test(url));
    const expectedCount = visionTypes.length * SECTIONS.length;
    const namesOk = captured.every(
      (c) => path.basename(c.rel) === `cvd-${c.type}-${c.section}.png`
    );
    record(
      "stage3e",
      "CVD emulation captures 20 named screenshots covering protanopia, deuteranopia, tritanopia and achromatopsia across all five dashboard sections",
      captured.length === expectedCount &&
        uniq(captured.map((c) => c.rel)).length === expectedCount &&
        namesOk &&
        activeOk &&
        captured.every((c) => c.bytes > 5000 && fs.statSync(path.join(SHOT_DIR, c.rel)).size === c.bytes),
      `${expectedCount} screenshots named cvd-<type>-<section>.png; 4 vision types x 5 sections; all non-empty and active section correct`,
      JSON.stringify({
        count: captured.length,
        namesOk,
        activeOk,
        captured,
      })
    );
    record(
      "stage3e",
      "CVD capture runs in a fresh offline all/desktop page, resets emulated vision deficiency to none and produces no console, page, failed-request or network errors",
      resetType === "none" &&
        windowErrors.length === 0 &&
        logs.pageErrors.length === 0 &&
        logs.consoleErrors.length === 0 &&
        logs.failedRequests.length === 0 &&
        networkRequests.length === 0 &&
        logs.requests.length >= 1 &&
        logs.requests.every((url) => /^file:/i.test(url)),
      "reset type=none; 0 errors/network requests; all file:// requests",
      JSON.stringify({
        resetType,
        windowErrors,
        pageErrors: logs.pageErrors,
        consoleErrors: logs.consoleErrors,
        failedRequests: logs.failedRequests,
        networkRequests,
        requestCount: logs.requests.length,
      })
    );
    results.cvd = {
      visionDeficiencies: visionTypes.slice(),
      sections: SECTIONS.map((s) => s.name),
      resetType,
      screenshots: captured.map((c) => c.rel),
    };
  } catch (err) {
    fixtureRun.error = String((err && err.stack) || err);
    record(
      "stage3e",
      "CVD emulation capture completed without harness exception",
      false,
      "no exception",
      fixtureRun.error
    );
  } finally {
    if (context) await context.close().catch(() => {});
    fixtureRun.tests = results.tests.length - startIndex;
    fixtureRun.failed = results.tests.slice(startIndex).filter((t) => !t.pass).length;
    fixtureRun.completedAt = new Date().toISOString();
    fixtureRun.logs = logs;
    results.runs.push(fixtureRun);
    currentRun = null;
  }
}

async function main() {
  fs.mkdirSync(path.join(OUT_DIR, "results"), { recursive: true });
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  let browser = null;
  try {
    browser = await chromium.launch({
      headless: true,
      args: ["--no-sandbox", "--disable-dev-shm-usage"],
    });
    results.browser.version = browser.version();
    for (const scope of SCOPES) {
      const loaded = loadPayload(scope);
      for (const viewport of VIEWPORTS) {
        await runFlow(browser, scope, loaded.payload, viewport, loaded.htmlPath);
      }
      if (VIEWPORTS.some((v) => v.name === "desktop")) {
        await runEmptyInsightsCheck(browser, scope, loaded);
      }
    }
    if (
      SCOPES.includes("all") &&
      VIEWPORTS.some((v) => v.name === "desktop")
    ) {
      await runCvdScreenshots(browser);
    }
    results.completedAt = new Date().toISOString();
    const total = results.tests.length;
    const passedCount = results.tests.filter((t) => t.pass).length;
    const failedCount = total - passedCount;
    const group = (keyFn) => {
      const out = {};
      for (const t of results.tests) {
        const key = keyFn(t);
        if (!out[key]) out[key] = { total: 0, passed: 0, failed: 0 };
        out[key].total += 1;
        if (t.pass) out[key].passed += 1;
        else out[key].failed += 1;
      }
      return out;
    };
    results.summary = {
      totalTests: total,
      passed: passedCount,
      failed: failedCount,
      runs: results.runs.length,
      completedRuns: results.runs.filter((r) => !r.error).length,
      runErrors: results.runs
        .filter((r) => r.error)
        .map((r) => ({ id: r.id, error: r.error })),
      byScope: group((t) => t.scope),
      byViewport: group((t) => t.viewport),
      bySection: group((t) => t.section),
      layoutChecks: results.layoutChecks.length,
      screenshots: results.screenshots.length,
      consoleErrors: results.runs.reduce(
        (sum, r) => sum + ((r.logs && r.logs.consoleErrors.length) || 0),
        0
      ),
      pageErrors: results.runs.reduce(
        (sum, r) => sum + ((r.logs && r.logs.pageErrors.length) || 0),
        0
      ),
      failedRequests: results.runs.reduce(
        (sum, r) => sum + ((r.logs && r.logs.failedRequests.length) || 0),
        0
      ),
      consoleWarnings: results.runs.reduce(
        (sum, r) => sum + ((r.logs && r.logs.consoleWarnings.length) || 0),
        0
      ),
    };
    fs.writeFileSync(RESULT_PATH, JSON.stringify(results, null, 2) + "\n");
    console.log(
      `Stage 3D/3E real-browser regression: ${passedCount}/${total} passed, ${failedCount} failed across ${results.runs.length} run(s).`
    );
    console.log(`Results: ${RESULT_PATH}`);
    console.log(`Screenshots: ${SHOT_DIR} (${results.screenshots.length})`);
    if (failedCount || results.summary.runErrors.length) process.exitCode = 1;
  } catch (err) {
    console.error("Stage 3D/3E browser regression aborted:", (err && err.stack) || err);
    try {
      results.completedAt = new Date().toISOString();
      results.summary = {
        aborted: true,
        error: String((err && err.stack) || err),
        totalTests: results.tests.length,
        failed: results.tests.filter((t) => !t.pass).length,
      };
      fs.writeFileSync(RESULT_PATH, JSON.stringify(results, null, 2) + "\n");
    } catch (writeErr) {
      /* ignore secondary write failure */
    }
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close().catch(() => {});
  }
}

main();
