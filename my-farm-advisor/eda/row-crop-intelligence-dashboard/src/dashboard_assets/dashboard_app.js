/* Row Crop Intelligence Dashboard — offline farmer interface.
 * No network requests, external fonts, tiles or live APIs. */
(function () {
  "use strict";
  const P = JSON.parse(document.getElementById("dashboard-payload").textContent);
  const pal = P.palette || {};
  const UI = pal.ui || {};
  const FONT = 'ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif';
  const PLOT_CONFIG = { responsive: true, displaylogo: false, modeBarButtonsToRemove: ["lasso2d", "select2d", "sendDataToCloud"], locale: "en" };
  const CROPS = Object.assign({ "Wheat": "#20346C", "Canola": "#1FC287", "Barley": "#F5B700", "Narrow Leaf Lupin": "#EF8275", "Faba Bean": "#8A8AC4", "Pasture – Annual Pasture": "#B7C1CC" }, pal.crops || {});
  const HVVI_RAMP = (pal.hvvi_ramp && pal.hvvi_ramp.length >= 2) ? pal.hvvi_ramp : ["#DCEAF5", "#B8D8E9", "#8AB5D1", "#578EB6", "#2473A8", "#20346C", "#02163B"];
  const SOIL_RAMP = (pal.soil_ramp && pal.soil_ramp.length >= 2) ? pal.soil_ramp : ["#EEE0CB", "#DCC3A5", "#C4A17D", "#A6805F", "#8D6346"];
  const FARM_IDENTITY = Object.assign({
    brentwood: "#315A96", caroleese: "#168A83", kanoona: "#D47732",
    rio: "#8664A8", tullokan: "#B74F75", woodlands: "#657F39"
  }, pal.farm_identity || {});
  const FARM_MARKERS = ["circle", "square", "diamond", "triangle-up", "cross", "star"];
  const COLOURS = {
    navy: "#02163B", deepNavy: "#20346C", mint: "#1FC287", mintSoft: "#DDF5EC",
    page: "#F4F7FB", surface: "#FFFFFF", ink: "#0B1B34", muted: "#4A5B73",
    line: "#D9E2EC", grid: "#E2E8F0", rainfall: "#5794D0", vegetation: "#167C80",
    temperature: "#EF8275", soil: "#B08968", missing: "#E3E9F0",
    accumulatedHeat: pal.accumulated_heat || "#8A8AC4",
    hvviLow: HVVI_RAMP[0], hvviHigh: HVVI_RAMP[HVVI_RAMP.length - 1]
  };
  const SOIL_COMPAT = (P.environment && P.environment.soil_geometry_compatibility) || {};
  const MONTHS_SHORT = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  const MONTHS_LONG = ["January","February","March","April","May","June","July","August","September","October","November","December"];
  const BAND_LABELS = { "0-59": "0–59 days after sowing", "60-119": "60–119 days after sowing", "120-179": "120–179 days after sowing" };
  const HIST = (P.history && P.history.managed_field_years) || [];
  const CLIMATE = (P.environment && P.environment.climate) || [];
  const MONTHLY = (P.environment && P.environment.monthly_climate) || [];
  const DAILY_WEATHER = (P.environment && P.environment.daily_weather) || {};
  const FIELD_SEASON_EVENT_RULES = Object.assign({
    heavy_rain_mm: 15, low_rain_max_mm: 1, low_rain_min_days: 14,
    heat_tmax_c: 30, frost_tmin_c: 0, ndvi_rise_delta: 0.10,
    ndvi_fall_delta: -0.15, max_gap_days: 30, max_annotations: 6,
    event_families: ["ndvi_rise", "ndvi_fall", "low_rain", "heavy_rain", "heat", "frost"]
  }, (P.thresholds && P.thresholds.field_season_events) || {});
  const FIELD_SEASON_REF_COLOURS = { heat: "#B23A2E", frost: "#6E8CA0" };
  const FIELD_SEASON_PANEL = { ndvi_rise: 1, ndvi_fall: 1, low_rain: 2, heavy_rain: 2, heat: 3, frost: 3 };
  const FIELD_SEASON_OFFSETS = {
    ndvi_rise: { ax: 0, ay: -34 }, ndvi_fall: { ax: 0, ay: -34 },
    low_rain: { ax: -16, ay: -30 }, heavy_rain: { ax: 18, ay: 32 },
    heat: { ax: -14, ay: -32 }, frost: { ax: 14, ay: 32 }
  };
  const VEG = P.vegetation || {};
  const SOIL = (P.environment && P.environment.soil_depth) || {};
  const GEOM = (P.geometry && P.geometry.features) || {};
  const TRANS = ((P.history && P.history.rotation_transitions_summary) || {}).transitions || [];
  const PROFILES = (P.overview && P.overview.farm_profiles) || [];
  const SCOPE_ALL = (P.meta && P.meta.farm_scope) === "all";
  const FARM_NAMES = {};
  PROFILES.forEach(function (p) { FARM_NAMES[p.farm_slug] = p.farm_label; });
  HIST.forEach(function (r) { if (!FARM_NAMES[r.farm_slug]) FARM_NAMES[r.farm_slug] = r.farm_label; });
  const YEAR_SET = {};
  HIST.forEach(function (r) { YEAR_SET[r.year] = true; });
  CLIMATE.forEach(function (r) { YEAR_SET[r.year] = true; });
  const YEARS = Object.keys(YEAR_SET).map(Number).sort(function (a, b) { return a - b; });
  const LATEST_YEAR = YEARS.length ? YEARS[YEARS.length - 1] : 2026;
  const FIRST_YEAR = YEARS.length ? YEARS[0] : LATEST_YEAR;
  const CROP_LIST = Object.keys(CROPS).filter(function (c) { return !isPastureName(c); });

  function isPastureName(c) { return /^pasture/i.test(String(c || "")); }
  function isCropRow(r) { return r && !isPastureName(r.crop_history) && r.pasture_class !== "established_pasture" && r.pasture_class !== "sown_pasture"; }
  function $(id) { return document.getElementById(id); }
  function esc(v) {
    return String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function fmt(n, d) {
    if (n === null || n === undefined || !isFinite(Number(n))) return "—";
    const digits = d === undefined ? 1 : d;
    return Number(n).toLocaleString("en-AU", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }
  function fmtInt(n) { return (n === null || n === undefined || !isFinite(Number(n))) ? "—" : Math.round(Number(n)).toLocaleString("en-AU"); }
  function pct(part, whole) { return whole > 0 ? (part / whole) * 100 : null; }
  function farmLabel(slug) { return slug === "all" || !slug ? "All farms" : (FARM_NAMES[slug] || slug); }
  function farmColour(slug) { return FARM_IDENTITY[slug] || COLOURS.deepNavy; }
  function cropColour(crop) { return CROPS[crop] || "#B7C1CC"; }
  function hexRgb(hex) {
    const raw = String(hex || "").replace("#", "").trim();
    if (raw.length === 3) {
      const r = parseInt(raw[0] + raw[0], 16), g = parseInt(raw[1] + raw[1], 16), b = parseInt(raw[2] + raw[2], 16);
      if (!isFinite(r) || !isFinite(g) || !isFinite(b)) return null;
      return [r, g, b];
    }
    if (raw.length !== 6) return null;
    const r = parseInt(raw.slice(0, 2), 16), g = parseInt(raw.slice(2, 4), 16), b = parseInt(raw.slice(4, 6), 16);
    if (!isFinite(r) || !isFinite(g) || !isFinite(b)) return null;
    return [r, g, b];
  }
  function rampColour(ramp, t) {
    const stops = (ramp || []).map(hexRgb).filter(Boolean);
    if (!stops.length) return "#8AB5D1";
    const clamped = Math.max(0, Math.min(1, isFinite(Number(t)) ? Number(t) : 0.5));
    if (stops.length === 1) return "rgb(" + stops[0].join(",") + ")";
    const pos = clamped * (stops.length - 1);
    const idx = Math.floor(pos);
    const frac = pos - idx;
    const a = stops[idx];
    const b = stops[Math.min(idx + 1, stops.length - 1)];
    const c = a.map(function (v, i) { return Math.round(v + (b[i] - v) * frac); });
    return "rgb(" + c.join(",") + ")";
  }
  function matchesFarm(r, farm) { return farm === "all" || !farm || r.farm_slug === farm; }
  function parseTime(s) { if (!s) return null; const t = Date.parse(String(s) + "T00:00:00Z"); return isNaN(t) ? null : t; }
  function monthDayTime(s) {
    const m = String(s || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return null;
    return Date.UTC(2020, Number(m[2]) - 1, Number(m[3]));
  }
  function dayOfYear(s) {
    const m = String(s || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return null;
    return Math.round((Date.UTC(2020, Number(m[2]) - 1, Number(m[3])) - Date.UTC(2020, 0, 1)) / 86400000);
  }
  function doyLabel(doy) {
    if (doy === null || doy === undefined || !isFinite(doy)) return "—";
    const d = new Date(Date.UTC(2020, 0, 1) + Math.round(doy) * 86400000);
    return d.getUTCDate() + " " + MONTHS_SHORT[d.getUTCMonth()];
  }
  function dateLabel(s) {
    const m = String(s || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return "—";
    return Number(m[3]) + " " + MONTHS_SHORT[Number(m[2]) - 1];
  }
  function dateLabelYear(s) {
    const m = String(s || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return "—";
    return Number(m[3]) + " " + MONTHS_SHORT[Number(m[2]) - 1] + " " + m[1];
  }
  function median(values) {
    const a = values.filter(function (v) { return v !== null && v !== undefined && isFinite(Number(v)); }).map(Number).sort(function (x, y) { return x - y; });
    if (!a.length) return null;
    const mid = Math.floor(a.length / 2);
    return a.length % 2 ? a[mid] : (a[mid - 1] + a[mid]) / 2;
  }
  function uniq(arr) { const seen = {}; return arr.filter(function (x) { if (seen[x]) return false; seen[x] = true; return true; }); }
  function fillSelect(id, options, value) {
    const el = $(id);
    if (!el) return value;
    el.innerHTML = options.map(function (o) {
      return '<option value="' + esc(o.value) + '">' + esc(o.label) + "</option>";
    }).join("");
    const vals = options.map(function (o) { return String(o.value); });
    if (value !== undefined && value !== null && vals.indexOf(String(value)) >= 0) el.value = String(value);
    else if (options.length) el.value = String(options[0].value);
    return el.value;
  }
  function farmOptions() {
    const list = [];
    if (SCOPE_ALL) list.push({ value: "all", label: "All farms" });
    PROFILES.forEach(function (p) { list.push({ value: p.farm_slug, label: p.farm_label }); });
    if (!list.length) {
      Object.keys(FARM_NAMES).forEach(function (slug) { list.push({ value: slug, label: FARM_NAMES[slug] }); });
    }
    return list;
  }
  function yearOptions() { return YEARS.map(function (y) { return { value: String(y), label: String(y) }; }); }
  function cropOptionsIncludeAll(rows) {
    const opts = [{ value: "all", label: "All crops" }];
    rows.forEach(function (r) { if (isCropRow(r) && !opts.some(function (o) { return o.value === r.crop_history; })) opts.push({ value: r.crop_history, label: r.crop_history }); });
    return opts;
  }
  const plotSpecs = {};
  const pendingPlots = {};
  function elementVisible(el) {
    if (!el) return false;
    // The dependency-free DOM test harness has no layout API: treat plots as
    // immediately visible there so chart specifications are still recorded.
    if (typeof el.getClientRects !== "function") return true;
    if (el.closest && el.closest("[hidden]")) return false;
    let node = el;
    while (node && node.nodeType === 1) {
      if (node.hidden) return false;
      if (node.style && node.style.display === "none") return false;
      node = node.parentNode;
    }
    const rects = el.getClientRects();
    if (!rects || !rects.length) return false;
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    if (rect && (rect.width <= 0 || rect.height <= 0)) return false;
    return true;
  }
  function resizePlot(el) {
    if (!el || !window.Plotly || !window.Plotly.Plots || typeof window.Plotly.Plots.resize !== "function") return;
    try { window.Plotly.Plots.resize(el); } catch (e) { /* keep the offline page usable */ }
  }
  function bindPlotClick(el, spec) {
    if (!el || typeof el.on !== "function" || el.__rcidClickBound) return;
    el.__rcidClickBound = true;
    el.on("plotly_click", function (ev) {
      const current = plotSpecs[el.id];
      if (current && typeof current.onClick === "function") {
        try { current.onClick(ev); } catch (e) { /* keep the offline page usable */ }
      }
    });
  }
  function renderPlotNow(id, spec, requestResize) {
    const el = $(id);
    if (!el || !window.Plotly) return false;
    const lay = Object.assign({
      font: { family: FONT, color: COLOURS.ink, size: 12 },
      paper_bgcolor: COLOURS.surface, plot_bgcolor: COLOURS.surface,
      margin: { l: 58, r: 20, t: 18, b: 50 },
      showlegend: true, legend: { orientation: "h", x: 0, y: -0.2, font: { size: 11 } },
      hoverlabel: { bgcolor: COLOURS.navy, bordercolor: COLOURS.navy, font: { color: "#FFFFFF", family: FONT } },
      xaxis: { gridcolor: COLOURS.grid, zeroline: false, linecolor: COLOURS.line, automargin: true },
      yaxis: { gridcolor: COLOURS.grid, zeroline: false, linecolor: COLOURS.line, automargin: true }
    }, spec.layout || {});
    try {
      let result = null;
      if (window.Plotly.react) result = window.Plotly.react(el, spec.traces, lay, PLOT_CONFIG);
      else if (window.Plotly.newPlot) result = window.Plotly.newPlot(el, spec.traces, lay, PLOT_CONFIG);
      bindPlotClick(el, spec);
      if (requestResize) {
        if (result && typeof result.then === "function") {
          result.then(function () { if (elementVisible(el)) resizePlot(el); }, function () {});
        } else {
          resizePlot(el);
        }
      }
      return true;
    } catch (e) { return false; }
  }
  function plot(id, traces, layout, options) {
    const el = $(id);
    if (!el) return;
    const spec = {
      traces: traces,
      layout: layout || {},
      onClick: options && typeof options.onClick === "function" ? options.onClick : null
    };
    plotSpecs[id] = spec;
    if (!window.Plotly) return;
    if (elementVisible(el)) {
      delete pendingPlots[id];
      renderPlotNow(id, spec, false);
    } else {
      pendingPlots[id] = true;
    }
  }
  function flushVisiblePlots() {
    Object.keys(pendingPlots).forEach(function (id) {
      const el = $(id);
      if (!el) { delete pendingPlots[id]; delete plotSpecs[id]; return; }
      if (!elementVisible(el)) return;
      const spec = plotSpecs[id];
      delete pendingPlots[id];
      if (spec) renderPlotNow(id, spec, true);
    });
  }
  function resizeVisiblePlots() {
    Object.keys(plotSpecs).forEach(function (id) {
      if (pendingPlots[id]) return;
      const el = $(id);
      if (el && elementVisible(el) && (el.data || el.__plotly)) resizePlot(el);
    });
  }
  function emptyPlot(id, message) {
    plot(id, [], { annotations: [{ text: message, xref: "paper", yref: "paper", x: 0.5, y: 0.5, showarrow: false, font: { color: COLOURS.muted, size: 13 } }], xaxis: { visible: false }, yaxis: { visible: false }, showlegend: false });
  }
  function currentFarmLabel(farm) { return farmLabel(farm); }

  const state = {
    farm: SCOPE_ALL ? "all" : (P.meta.farm_scope || "all"),
    season: LATEST_YEAR,
    history: { farm: SCOPE_ALL ? "all" : P.meta.farm_scope, from: FIRST_YEAR, to: LATEST_YEAR, rangeSynced: true, areaMode: "ha", hidden: {}, sowingMode: "crop", search: "", cropFilter: "all" },
    ndvi: { farm: SCOPE_ALL ? "all" : P.meta.farm_scope, season: LATEST_YEAR, crop: null, paddocks: ["", "", ""] },
    hvvi: { farm: SCOPE_ALL ? "all" : P.meta.farm_scope, season: LATEST_YEAR, crop: null, band: "0-59" },
    climate: { farm: SCOPE_ALL ? "all" : P.meta.farm_scope, season: LATEST_YEAR, period: "growing_season_apr_nov", field: null },
    soil: { farm: SCOPE_ALL ? "all" : P.meta.farm_scope, property: null, paddock: null }
  };

  function scopedRows(rows, farm, year) {
    return rows.filter(function (r) {
      if (!matchesFarm(r, farm)) return false;
      if (year !== undefined && year !== null && year !== "all" && Number(r.year) !== Number(year)) return false;
      return true;
    });
  }
  function setHiddenSections(activeId) {
    document.querySelectorAll(".dashboard-section").forEach(function (sec) {
      const on = sec.id === activeId;
      sec.hidden = !on;
      sec.classList.toggle("active", on);
    });
    document.querySelectorAll(".nav-button").forEach(function (btn) {
      const on = btn.getAttribute("data-target") === activeId;
      btn.classList.toggle("active", on);
      if (on) btn.setAttribute("aria-current", "page"); else btn.removeAttribute("aria-current");
    });
  }
  function openSection(id) {
    setHiddenSections(id);
    const target = $(id);
    if (target) {
      flushVisiblePlots();
      resizeVisiblePlots();
      if (typeof window.requestAnimationFrame === "function") {
        window.requestAnimationFrame(function () { flushVisiblePlots(); resizeVisiblePlots(); });
      }
      if (target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }
  function syncGlobalSeason(value) {
    const year = Number(value) || LATEST_YEAR;
    state.season = year;
    const seasonEl = $("season-select");
    if (seasonEl) seasonEl.value = String(year);
    if (state.history.rangeSynced) {
      state.history.to = year;
      if (state.history.from > year) state.history.from = year;
    }
    state.ndvi.season = year; state.ndvi.paddocks = ["", "", ""];
    state.hvvi.season = year;
    state.climate.season = year; state.climate.field = null;
    renderAll();
  }

  function geomFeaturesFor(farm, year) {
    const out = [];
    Object.keys(GEOM).forEach(function (k) {
      const f = GEOM[k];
      if (farm !== "all" && f.farm_slug !== farm) return;
      if (year !== undefined && year !== null && Number(f.year) !== Number(year)) return;
      out.push(f);
    });
    return out;
  }
  function featureKeyFor(row) {
    return row.farm_slug + "|" + row.year + "|" + String(row.runtime_field_id || row.unit_key);
  }
  function featureLookup(features) {
    const map = {};
    features.forEach(function (f) {
      const key = f.farm_slug + "|" + f.year + "|" + String(f.unit_key || (f.key ? f.key.split("|")[2] : ""));
      map[key] = f;
      map[f.key] = f;
    });
    return map;
  }
  function polygonTraces(feature, colour, hoverData, hoverTemplate, lineColour, traceName) {
    const xs = [], ys = [], customdata = [];
    const data = Array.isArray(hoverData) ? hoverData : [hoverData];
    (feature.polygons || []).forEach(function (poly) {
      (poly || []).forEach(function (ring) {
        (ring || []).forEach(function (pt) {
          xs.push(pt[0]); ys.push(pt[1]); customdata.push(data.slice());
        });
        xs.push(null); ys.push(null); customdata.push(data.slice());
      });
    });
    if (!xs.length) return null;
    return {
      type: "scatter", x: xs, y: ys, mode: "lines", fill: "toself",
      fillcolor: colour, line: { color: lineColour || "#FFFFFF", width: 1.2 },
      customdata: customdata,
      hovertemplate: hoverTemplate || "%{customdata[0]}<extra></extra>",
      hoveron: "fills", showlegend: false,
      name: traceName || "Paddock"
    };
  }
  function mapLayout(extra) {
    return Object.assign({
      showlegend: false,
      margin: { l: 48, r: 16, t: 12, b: 42 },
      xaxis: { title: { text: "Local easting (m)" }, gridcolor: COLOURS.grid, zeroline: false, scaleanchor: "x", scaleratio: 1, automargin: true },
      yaxis: { title: { text: "Local northing (m)" }, gridcolor: COLOURS.grid, zeroline: false, automargin: true }
    }, extra || {});
  }
  function buildMapTraces(farm, year, rowByKey, colourForRow, hoverDataForRow, hoverTemplate) {
    const features = geomFeaturesFor(farm, year);
    const traces = [];
    features.forEach(function (f) {
      const key = f.farm_slug + "|" + f.year + "|" + String(f.unit_key || (f.key ? f.key.split("|")[2] : ""));
      const row = rowByKey[key];
      if (!row) return;
      const tr = polygonTraces(f, colourForRow(row, f), hoverDataForRow(row, f), hoverTemplate, "#FFFFFF", row.paddock || row.paddock_name || f.paddock || "Paddock");
      if (tr) traces.push(tr);
    });
    return traces;
  }

  function renderOverview() {
    const farm = state.farm;
    const season = Number(state.season);
    const scope = HIST.filter(function (r) { return matchesFarm(r, farm) && Number(r.year) === season; });
    const managed = scope.reduce(function (sum, r) { return sum + (Number(r.area_ha) || 0); }, 0);
    const paddockKeys = {};
    scope.forEach(function (r) { paddockKeys[r.farm_slug + "|" + (r.unit_key || r.paddock)] = true; });
    const activeFarms = uniq(scope.map(function (r) { return r.farm_slug; }));
    const cropTypes = uniq(scope.filter(isCropRow).map(function (r) { return r.crop_history; }));
    const kpiHtml = [
      { label: "Managed area", value: fmt(managed, 0) + " ha", detail: farmLabel(farm) + " · " + season },
      { label: "Active farms", value: fmtInt(activeFarms.length), detail: "with cropping records in " + season },
      { label: "Paddocks", value: fmtInt(Object.keys(paddockKeys).length), detail: "recorded paddocks in " + season },
      { label: "Crop types", value: fmtInt(cropTypes.length), detail: "excluding pasture" }
    ].map(function (k) {
      return '<div class="metric-card"><div class="label">' + esc(k.label) + '</div><div class="value">' + esc(k.value) + '</div><div class="detail">' + esc(k.detail) + '</div></div>';
    }).join("");
    $("overview-kpis").innerHTML = kpiHtml;
    const note = $("overview-scope-note");
    if (!scope.length) {
      note.innerHTML = '<div class="callout info-callout">No cropping records are available for ' + esc(farmLabel(farm)) + " in " + esc(season) + ". Choose another farm or season above to view available records.</div>";
    } else note.innerHTML = "";

    // Crop-mix donut excludes pasture from its denominator.
    const cropRows = scope.filter(isCropRow);
    const byCrop = {};
    cropRows.forEach(function (r) { byCrop[r.crop_history] = (byCrop[r.crop_history] || 0) + (Number(r.area_ha) || 0); });
    const crops = Object.keys(byCrop).sort(function (a, b) { return byCrop[b] - byCrop[a]; });
    const cropTotal = crops.reduce(function (s, c) { return s + byCrop[c]; }, 0);
    $("crop-mix-caption").textContent = cropTotal > 0 ? (season + " · cropped area " + fmt(cropTotal, 1) + " ha") : "No cropped area recorded";
    if (cropTotal > 0) {
      const labels = crops.map(function (c) { return c; });
      const values = crops.map(function (c) { return byCrop[c]; });
      const cropData = crops.map(function (c) { return [fmt(byCrop[c], 1), fmt(pct(byCrop[c], cropTotal), 1)]; });
      plot("chart-crop-mix", [{
        type: "pie", name: "Crop mix", labels: labels, values: values, customdata: cropData, hole: 0.58, sort: false, direction: "clockwise",
        marker: { colors: crops.map(cropColour), line: { color: "#FFFFFF", width: 2 } },
        hovertemplate: "<b>%{label}</b><br>%{customdata[0]} ha · %{customdata[1]}%<extra></extra>",
        textinfo: "none", textposition: "inside"
      }], {
        showlegend: true, legend: { orientation: "v", x: 1.02, y: 0.5, font: { size: 11 } },
        margin: { l: 16, r: 150, t: 8, b: 8 },
        annotations: [{ text: "<b>" + fmt(cropTotal, 0) + " ha</b><br><span style='font-size:11px'>cropped area</span>", x: 0.5, y: 0.5, xref: "paper", yref: "paper", showarrow: false, font: { color: COLOURS.ink, size: 14 } }]
      });
    } else emptyPlot("chart-crop-mix", "No cropped area recorded for this farm and season.");
    const pastureRows = scope.filter(function (r) { return !isCropRow(r); });
    const pastureArea = pastureRows.reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
    $("crop-mix-note").textContent = pastureArea > 0
      ? "Historical pasture (" + fmt(pastureArea, 1) + " ha) is excluded from crop-mix percentages and is shown in Crop history."
      : "Historical pasture is excluded from crop-mix percentages and is shown in Crop history.";

    // Annual stacked crop area for selected farm across seasons.
    const annualRows = HIST.filter(function (r) { return matchesFarm(r, farm) && isCropRow(r); });
    const annualCrops = uniq(annualRows.map(function (r) { return r.crop_history; })).sort();
    const annualTraces = annualCrops.map(function (crop) {
      const ys = YEARS.map(function (y) {
        const rows = annualRows.filter(function (r) { return Number(r.year) === y && r.crop_history === crop; });
        return rows.reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
      });
      const customdata = YEARS.map(function (y, i) { return [String(y), Number(ys[i]) || 0]; });
      return { type: "bar", name: crop, x: YEARS.map(String), y: ys, customdata: customdata, marker: { color: cropColour(crop), line: { color: "#FFFFFF", width: 0.6 } }, hovertemplate: "<b>%{customdata[0]} · " + esc(crop) + "</b><br>Crop area: %{customdata[1]:.1f} ha<extra></extra>" };
    });
    if (annualTraces.length) {
      plot("chart-crop-area-year", annualTraces, {
        barmode: "stack", bargap: 0.32, xaxis: { title: { text: "Season" }, type: "category" },
        yaxis: { title: { text: "Crop area (ha)" } }, legend: { orientation: "h", x: 0, y: -0.22 }
      }, {
        onClick: function (ev) {
          const point = ev && ev.points && ev.points[0];
          if (!point) return;
          const match = String(point.x === undefined || point.x === null ? "" : point.x).match(/\d{4}/);
          if (!match) return;
          const year = Number(match[0]);
          if (YEARS.indexOf(year) >= 0) syncGlobalSeason(year);
        }
      });
    } else emptyPlot("chart-crop-area-year", "No crop area records are available for this farm.");

    // Farm maps for records in selected farm/season only; identify farms with no records.
    const mapFarms = farm === "all" ? farmOptions().filter(function (o) { return o.value !== "all"; }).map(function (o) { return o.value; }) : [farm];
    const mapRowsByFarm = {};
    mapFarms.forEach(function (slug) {
      const rows = HIST.filter(function (r) { return r.farm_slug === slug && Number(r.year) === season && isCropRow(r); });
      mapRowsByFarm[slug] = rows;
    });
    const withData = mapFarms.filter(function (slug) { return mapRowsByFarm[slug].length > 0; });
    const withoutData = mapFarms.filter(function (slug) { return mapRowsByFarm[slug].length === 0; });
    const host = $("overview-map-host");
    host.classList.toggle("multi", withData.length > 1);
    let mapHtml = "";
    let mapIndex = 0;
    withData.forEach(function (slug) {
      const rows = mapRowsByFarm[slug];
      const area = rows.reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
      mapHtml += '<div class="overview-map-card-item"><div class="overview-map-title"><strong>' + esc(farmLabel(slug)) + "</strong><span>" + fmtInt(rows.length) + " cropped paddocks · " + fmt(area, 1) + ' ha</span></div><div id="overview-map-' + mapIndex + '" class="overview-map-plot" role="img" aria-label="Map of paddocks and crops for ' + esc(farmLabel(slug)) + " in " + season + '"></div></div>';
      mapIndex += 1;
    });
    withoutData.forEach(function (slug) {
      mapHtml += '<div class="overview-map-card-item overview-map-empty"><div class="overview-map-title"><strong>' + esc(farmLabel(slug)) + "</strong><span>" + esc(season) + '</span></div><p class="no-record-note">No cropping records for ' + esc(farmLabel(slug)) + " in " + esc(season) + ".</p></div>";
    });
    host.innerHTML = mapHtml;
    $("overview-map-caption").textContent = withData.length
      ? "Hover a paddock for paddock, area, crop, variety and sowing date"
      : "No mapped paddocks for the selected farm and season";
    const mapLegendCrops = uniq(scope.filter(isCropRow).map(function (r) { return r.crop_history; })).sort();
    $("overview-map-legend").innerHTML = mapLegendCrops.map(function (c) {
      return '<span class="crop-legend-item"><span class="swatch" style="background:' + cropColour(c) + '"></span>' + esc(c) + "</span>";
    }).join("");
    mapIndex = 0;
    withData.forEach(function (slug) {
      const rows = mapRowsByFarm[slug];
      const lookup = {};
      rows.forEach(function (r) {
        lookup[r.farm_slug + "|" + r.year + "|" + String(r.runtime_field_id || r.unit_key)] = r;
      });
      const traces = buildMapTraces(slug, season, lookup,
        function (row) { return cropColour(row.crop_history); },
        function (row, f) {
          return [row.paddock || f.paddock, farmLabel(row.farm_slug), fmt(row.area_ha, 1), row.crop_history || "—", row.variety || "—", row.sowing_date || "—"];
        },
        "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]} ha<br>Crop: %{customdata[3]}<br>Variety: %{customdata[4]}<br>Sown: %{customdata[5]}<extra></extra>");
      if (traces.length) plot("overview-map-" + mapIndex, traces, mapLayout());
      else emptyPlot("overview-map-" + mapIndex, "No mapped paddock boundaries are available.");
      mapIndex += 1;
    });
  }

  function historyRangeRows() {
    const h = state.history;
    const lo = Math.min(Number(h.from), Number(h.to));
    const hi = Math.max(Number(h.from), Number(h.to));
    return HIST.filter(function (r) { return matchesFarm(r, h.farm) && Number(r.year) >= lo && Number(r.year) <= hi; });
  }
  function historyYearsInRange() {
    const h = state.history;
    const lo = Math.min(Number(h.from), Number(h.to));
    const hi = Math.max(Number(h.from), Number(h.to));
    const out = [];
    for (let y = lo; y <= hi; y += 1) out.push(y);
    return out;
  }
  function syncHistoryControls() {
    const h = state.history;
    const farmOpts = farmOptions();
    fillSelect("history-farm", farmOpts, h.farm);
    h.farm = $("history-farm").value || farmOpts[0].value;
    fillSelect("history-year-from", yearOptions(), String(h.from));
    fillSelect("history-year-to", yearOptions(), String(h.to));
    h.from = Number($("history-year-from").value);
    h.to = Number($("history-year-to").value);
    if (h.from > h.to) { h.from = h.to; $("history-year-from").value = String(h.from); }
    $("history-area-mode").value = h.areaMode;
  }
  function renderHistory() {
    syncHistoryControls();
    const h = state.history;
    const rows = historyRangeRows();
    const years = historyYearsInRange();

    // Primary crop area chart, including pasture where managed.
    const allCrops = CROP_LIST.concat(["Pasture – Annual Pasture"]);
    const cropNames = uniq(rows.map(function (r) { return r.crop_history; })).sort(function (a, b) {
      const ia = allCrops.indexOf(a); const ib = allCrops.indexOf(b);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || String(a).localeCompare(String(b));
    });
    const totalsByYear = {};
    years.forEach(function (y) {
      totalsByYear[y] = rows.filter(function (r) { return Number(r.year) === y; }).reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
    });
    const areaTraces = cropNames.map(function (crop) {
      const values = years.map(function (y) {
        const a = rows.filter(function (r) { return Number(r.year) === y && r.crop_history === crop; }).reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
        if (h.areaMode === "pct") return totalsByYear[y] > 0 ? (a / totalsByYear[y]) * 100 : 0;
        return a;
      });
      const areas = years.map(function (y) {
        return rows.filter(function (r) { return Number(r.year) === y && r.crop_history === crop; }).reduce(function (s, r) { return s + (Number(r.area_ha) || 0); }, 0);
      });
      const hover = h.areaMode === "pct"
        ? "<b>%{customdata[0]} · " + esc(crop) + "</b><br>Share of managed area: %{y:.1f}%<br>Crop area: %{customdata[1]:.1f} ha<extra></extra>"
        : "<b>%{customdata[0]} · " + esc(crop) + "</b><br>Crop area: %{customdata[1]:.1f} ha<extra></extra>";
      const customdata = years.map(function (y, i) { return [String(y), Number(areas[i]) || 0]; });
      return { type: "bar", name: crop, x: years.map(String), y: values, customdata: customdata, marker: { color: cropColour(crop), line: { color: "#FFFFFF", width: 0.6 } }, hovertemplate: hover };
    });
    $("history-area-caption").textContent = cropNames.length ? (h.areaMode === "pct" ? "Share of managed area by season" : "Managed area by season · hectares") : "No records in selected range";
    if (areaTraces.length) {
      plot("chart-history-area", areaTraces, {
        barmode: "stack", bargap: 0.32,
        xaxis: { title: { text: "Season" }, type: "category" },
        yaxis: { title: { text: h.areaMode === "pct" ? "Share of managed area (%)" : "Area (ha)" }, ticksuffix: h.areaMode === "pct" ? "%" : "" },
        legend: { orientation: "h", x: 0, y: -0.24 }
      });
    } else emptyPlot("chart-history-area", "No cropping records match the selected farm and seasons.");
    $("history-area-note").textContent = h.areaMode === "pct"
      ? "Percentages use total managed area for the season, including pasture where managed."
      : "Includes pasture where managed. Areas are recorded paddock areas in hectares.";

    // Rotation timeline with crop legend toggling and stable positions.
    const rowKey = function (r) { return r.farm_slug + "|" + String(r.unit_key || r.runtime_field_id || r.paddock) + "|" + r.paddock; };
    const groups = {};
    rows.forEach(function (r) {
      const k = rowKey(r);
      if (!groups[k]) groups[k] = { key: k, farm_slug: r.farm_slug, farm_label: r.farm_label, paddock: r.paddock, byYear: {}, allByYear: {} };
      groups[k].byYear[String(r.year)] = r;
    });
    // Full-history lookup for boundary-change flag relative to previous recorded season.
    HIST.forEach(function (r) {
      const k = rowKey(r);
      if (!groups[k]) return;
      groups[k].allByYear[String(r.year)] = r;
    });
    const rowsTimeline = Object.keys(groups).map(function (k) { return groups[k]; }).sort(function (a, b) {
      return String(a.farm_label).localeCompare(String(b.farm_label)) || String(a.paddock).localeCompare(String(b.paddock));
    });
    const tlCrops = uniq(rows.map(function (r) { return r.crop_history; })).sort(function (a, b) {
      const ia = allCrops.indexOf(a); const ib = allCrops.indexOf(b);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || String(a).localeCompare(String(b));
    });
    $("rotation-timeline-legend").innerHTML = tlCrops.map(function (c) {
      const hidden = Boolean(h.hidden[c]);
      return '<button type="button" class="crop-legend-item" data-crop="' + esc(c) + '" aria-pressed="' + (hidden ? "false" : "true") + '"><span class="swatch" style="background:' + cropColour(c) + '"></span>' + esc(c) + "</button>";
    }).join("");
    let tlHtml = '<table class="rotation-timeline-table"><thead><tr><th>Farm</th><th>Paddock</th>';
    years.forEach(function (y) { tlHtml += "<th>" + y + "</th>"; });
    tlHtml += "</tr></thead><tbody>";
    rowsTimeline.forEach(function (grp) {
      tlHtml += "<tr><td class=\"tl-farm\">" + esc(grp.farm_label) + '</td><td class="tl-paddock">' + esc(grp.paddock) + "</td>";
      years.forEach(function (y) {
        const r = grp.byYear[String(y)];
        if (!r) { tlHtml += "<td></td>"; return; }
        const crop = r.crop_history || "—";
        const hidden = Boolean(h.hidden[crop]);
        const colour = cropColour(crop);
        const textColour = crop === "Wheat" ? "#FFFFFF" : "#0B1B34";
        const bgStyle = hidden ? "background:#EEF3F8;color:#4A5B73" : ("background:" + colour + ";color:" + textColour);
        let flag = "";
        const prev = grp.allByYear[String(Number(y) - 1)];
        if (prev && (prev.boundary_source !== r.boundary_source || Math.abs((Number(prev.area_ha) || 0) - (Number(r.area_ha) || 0)) > 0.01)) {
          flag = ' <span class="boundary-flag" title="Mapped paddock boundary changed from the previous season">◌</span>';
        }
        tlHtml += '<td><span class="timeline-chip' + (hidden ? " crop-hidden" : "") + '" style="' + bgStyle + '"><strong>' + esc(crop) + flag + "</strong>" + (r.variety ? "<small>" + esc(r.variety) + "</small>" : "") + "</span></td>";
      });
      tlHtml += "</tr>";
    });
    tlHtml += "</tbody></table>";
    $("rotation-timeline-wrap").innerHTML = rowsTimeline.length ? tlHtml : '<p class="chart-note" style="padding:1rem">No records match the selected farm and seasons.</p>';
    document.querySelectorAll("#rotation-timeline-legend button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const crop = btn.getAttribute("data-crop");
        state.history.hidden[crop] = !state.history.hidden[crop];
        renderHistory();
      });
    });

    // Historical sowing calendar: calendar day axis independent of year.
    const sowingRows = rows.filter(function (r) { return Boolean(r.sowing_date); });
    const sowMode = h.sowingMode;
    $("sowing-mode").value = sowMode;
    if (sowingRows.length) {
      const categories = sowMode === "crop"
        ? uniq(sowingRows.map(function (r) { return r.crop_history; })).sort(function (a, b) {
            const ia = allCrops.indexOf(a); const ib = allCrops.indexOf(b);
            return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || String(a).localeCompare(String(b));
          })
        : uniq(sowingRows.map(function (r) { return r.variety || "Variety not recorded"; })).sort();
      const byCrop = {};
      sowingRows.forEach(function (r) {
        const key = r.crop_history || "—";
        if (!byCrop[key]) byCrop[key] = { x: [], y: [], customdata: [] };
        const cat = sowMode === "crop" ? key : (r.variety || "Variety not recorded");
        byCrop[key].x.push(dayOfYear(r.sowing_date));
        byCrop[key].y.push(cat);
        byCrop[key].customdata.push([
          dateLabelYear(r.sowing_date), r.farm_label, r.paddock, r.crop_history || "—",
          r.variety || "—", r.sowing_date, fmt(r.area_ha, 1)
        ]);
      });
      const traces = Object.keys(byCrop).map(function (crop) {
        return {
          type: "scatter", mode: "markers", name: crop,
          x: byCrop[crop].x, y: byCrop[crop].y, customdata: byCrop[crop].customdata,
          hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>Crop: %{customdata[3]}<br>Variety: %{customdata[4]}<br>Sown: %{customdata[5]}<br>Area: %{customdata[6]} ha<extra></extra>",
          marker: { color: cropColour(crop), size: 11, line: { color: "#FFFFFF", width: 1 } }
        };
      });
      const tickvals = [], ticktext = [];
      for (let m = 0; m < 12; m += 1) {
        tickvals.push(Math.round((Date.UTC(2020, m, 1) - Date.UTC(2020, 0, 1)) / 86400000));
        ticktext.push(MONTHS_SHORT[m]);
      }
      plot("chart-history-sowing", traces, {
        showlegend: true, legend: { orientation: "h", x: 0, y: -0.25 },
        margin: { l: 70, r: 20, t: 16, b: 66 },
        xaxis: { title: { text: "Calendar date (month)" }, range: [0, 365], tickvals: tickvals, ticktext: ticktext, gridcolor: COLOURS.grid },
        yaxis: { title: { text: sowMode === "crop" ? "Crop" : "Variety" }, type: "category", categoryorder: "array", categoryarray: categories, automargin: true }
      });
    } else emptyPlot("chart-history-sowing", "No recorded sowing dates match the selected farm and seasons.");

    // Concise expandable Paddock records table.
    const recordRows = rows.filter(function (r) {
      if (h.cropFilter !== "all" && r.crop_history !== h.cropFilter) return false;
      const q = String(h.search || "").trim().toLowerCase();
      if (!q) return true;
      return [r.farm_label, r.paddock, r.crop_history, r.variety, r.sowing_date, r.year].some(function (v) { return String(v || "").toLowerCase().indexOf(q) >= 0; });
    }).sort(function (a, b) {
      return String(a.farm_label).localeCompare(String(b.farm_label)) || String(a.paddock).localeCompare(String(b.paddock)) || Number(a.year) - Number(b.year);
    });
    const cropFilterEl = $("history-crop-filter");
    const filterOpts = [{ value: "all", label: "All crops" }].concat(uniq(rows.map(function (r) { return r.crop_history; })).sort().map(function (c) { return { value: c, label: c }; }));
    fillSelect("history-crop-filter", filterOpts, h.cropFilter);
    h.cropFilter = cropFilterEl.value || "all";
    // If prior selection is unavailable in new scope, keep All crops.
    if (h.cropFilter !== "all" && !filterOpts.some(function (o) { return o.value === h.cropFilter; })) {
      h.cropFilter = "all"; cropFilterEl.value = "all";
    }
    $("history-search").value = h.search || "";
    $("history-records-count").textContent = recordRows.length + " record" + (recordRows.length === 1 ? "" : "s");
    let table = '<table class="history-records-table"><thead><tr><th>Farm</th><th>Paddock</th><th>Season</th><th>Crop</th><th>Variety</th><th>Sown</th><th class="num">Area (ha)</th></tr></thead><tbody>';
    if (!recordRows.length) table += '<tr><td colspan="7">No records match your search or filters.</td></tr>';
    recordRows.forEach(function (r) {
      table += "<tr><td>" + esc(r.farm_label) + "</td><td>" + esc(r.paddock) + "</td><td>" + esc(r.year) + "</td><td>" + esc(r.crop_history || "—") +
        "</td><td>" + esc(r.variety || "—") + "</td><td>" + esc(r.sowing_date || "—") + '</td><td class="num">' + fmt(r.area_ha, 1) + "</td></tr>";
    });
    table += "</tbody></table>";
    $("history-table-wrap").innerHTML = table;
  }

  function parsePaddockValue(v) {
    const parts = String(v || "").split("|");
    return parts.length >= 3 ? { farm: parts[0], unit: parts[1], paddock: parts.slice(2).join("|") } : null;
  }
  function renderVegetation() {
    // ----- Vegetation development (NDVI) -----
    const n = state.ndvi;
    fillSelect("ndvi-farm", farmOptions(), n.farm);
    n.farm = $("ndvi-farm").value;
    fillSelect("ndvi-season", yearOptions(), String(n.season));
    n.season = Number($("ndvi-season").value);
    const ndviScopeRows = (VEG.ndvi_acquisitions || []).filter(function (r) {
      return matchesFarm(r, n.farm) && Number(r.year) === n.season && r.pasture_class === "sown_crop" &&
        !isPastureName(r.crop_history) && r.valid_base === true;
    });
    const availCrops = uniq(ndviScopeRows.map(function (r) { return r.crop_history; })).filter(Boolean);
    availCrops.sort(function (a, b) {
      const ia = CROP_LIST.indexOf(a); const ib = CROP_LIST.indexOf(b);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || String(a).localeCompare(String(b));
    });
    const nCropOpts = availCrops.length ? availCrops.map(function (c) { return { value: c, label: c }; }) : [{ value: "", label: "No crop available" }];
    fillSelect("ndvi-crop", nCropOpts, n.crop);
    n.crop = $("ndvi-crop").value;
    if (!availCrops.length) n.crop = null;
    const cropRows = ndviScopeRows.filter(function (r) { return r.crop_history === n.crop; });
    const paddockMap = {};
    cropRows.forEach(function (r) {
      const key = r.farm_slug + "|" + String(r.unit_key) + "|" + r.paddock;
      if (!paddockMap[key]) paddockMap[key] = { value: key, farm: r.farm_slug, unit: String(r.unit_key), paddock: r.paddock, label: (n.farm === "all" ? farmLabel(r.farm_slug) + " · " : "") + r.paddock };
    });
    const paddockOpts = Object.keys(paddockMap).map(function (k) { return paddockMap[k]; }).sort(function (a, b) {
      return String(a.label).localeCompare(String(b.label));
    });
    const mainOpts = paddockOpts.length ? paddockOpts.map(function (o) { return { value: o.value, label: o.label }; }) : [{ value: "", label: "No paddock available" }];
    fillSelect("ndvi-paddock", mainOpts, n.paddocks[0]);
    n.paddocks[0] = $("ndvi-paddock").value;
    const compareOpts = [{ value: "", label: "None" }].concat(paddockOpts.map(function (o) { return { value: o.value, label: o.label }; }));
    fillSelect("ndvi-paddock-2", compareOpts, n.paddocks[1] || "");
    n.paddocks[1] = $("ndvi-paddock-2").value || "";
    fillSelect("ndvi-paddock-3", compareOpts, n.paddocks[2] || "");
    n.paddocks[2] = $("ndvi-paddock-3").value || "";
    // Keep selected paddocks unique and available.
    const validValues = paddockOpts.map(function (o) { return o.value; });
    n.paddocks.forEach(function (v, idx) {
      if (v && (validValues.indexOf(v) < 0 || n.paddocks.slice(0, idx).indexOf(v) >= 0)) n.paddocks[idx] = "";
    });
    if (!n.paddocks[0] && paddockOpts.length) n.paddocks[0] = paddockOpts[0].value;
    $("ndvi-paddock-2").value = n.paddocks[1] || "";
    $("ndvi-paddock-3").value = n.paddocks[2] || "";
    $("ndvi-scope-caption").textContent = farmLabel(n.farm) + " · " + n.season + (n.crop ? " · " + n.crop : "");
    const activePaddocks = uniq(n.paddocks.filter(Boolean));
    const ndviTraces = [];
    activePaddocks.forEach(function (pv) {
      const info = parsePaddockValue(pv);
      if (!info) return;
      const obs = cropRows.filter(function (r) {
        return r.farm_slug === info.farm && String(r.unit_key) === info.unit && r.paddock === info.paddock;
      }).sort(function (a, b) { return parseTime(a.scene_date) - parseTime(b.scene_date); });
      if (!obs.length) return;
      const xs = [], ys = [], customdata = [];
      let prevTime = null;
      obs.forEach(function (r) {
        const t = parseTime(r.scene_date);
        if (prevTime !== null && t !== null && (t - prevTime) > 30 * 86400000) {
          xs.push(null); ys.push(null); customdata.push(["", "", "", "", ""]);
        }
        xs.push(r.scene_date); ys.push(Number(r.ndvi_mean));
        customdata.push([
          dateLabelYear(r.scene_date), farmLabel(r.farm_slug), r.paddock,
          r.crop_history || "—", fmt(r.ndvi_mean, 2)
        ]);
        prevTime = t;
      });
      const traceColour = activePaddocks.length > 1 ? [COLOURS.deepNavy, COLOURS.mint, COLOURS.temperature][ndviTraces.length % 3] : COLOURS.vegetation;
      const cropName = obs[0].crop_history || "Crop";
      ndviTraces.push({
        type: "scatter", mode: "lines+markers",
        name: farmLabel(info.farm) + " · " + info.paddock + " · " + cropName + " · " + n.season,
        x: xs, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>Crop: %{customdata[3]}<br>NDVI: %{customdata[4]}<extra></extra>",
        connectgaps: false,
        line: { color: traceColour, width: 2.4 },
        marker: { size: 7, color: traceColour, line: { color: "#FFFFFF", width: 1 } }
      });
    });
    const ndviNote = $("ndvi-note");
    if (!ndviTraces.length) {
      ndviNote.hidden = false;
      ndviNote.textContent = n.crop
        ? "No NDVI observations are available for the selected paddocks in this farm, season and crop."
        : "No NDVI observations are available for the selected farm and season.";
      emptyPlot("chart-ndvi-series", "No NDVI observations are available for the selected scope.");
    } else {
      ndviNote.hidden = true; ndviNote.textContent = "";
      // Rebuild hover texts using the final trace arrays (kept simple and exact).
      plot("chart-ndvi-series", ndviTraces, {
        margin: { l: 58, r: 20, t: 16, b: 62 },
        xaxis: { title: { text: "Satellite observation date" }, type: "date", tickformat: "%d %b", gridcolor: COLOURS.grid, automargin: true },
        yaxis: { title: { text: "NDVI" }, gridcolor: COLOURS.grid, rangemode: "tozero", automargin: true },
        legend: { orientation: "h", x: 0, y: -0.24 }
      });
    }

    // ----- Within-paddock variability (HVVI) -----
    const hv = state.hvvi;
    fillSelect("hvvi-farm", farmOptions(), hv.farm);
    hv.farm = $("hvvi-farm").value;
    fillSelect("hvvi-season", yearOptions(), String(hv.season));
    hv.season = Number($("hvvi-season").value);
    const hvviBase = (VEG.hvvi_das_band_summary || []).filter(function (r) {
      return matchesFarm(r, hv.farm) && Number(r.year) === hv.season &&
        r.pasture_class !== "established_pasture" && !isPastureName(r.crop_history);
    });
    const hvCrops = uniq(hvviBase.map(function (r) { return r.crop_history; })).filter(Boolean);
    hvCrops.sort(function (a, b) {
      const ia = CROP_LIST.indexOf(a); const ib = CROP_LIST.indexOf(b);
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || String(a).localeCompare(String(b));
    });
    const hvCropOpts = hvCrops.length ? hvCrops.map(function (c) { return { value: c, label: c }; }) : [{ value: "", label: "No crop available" }];
    fillSelect("hvvi-crop", hvCropOpts, hv.crop);
    hv.crop = $("hvvi-crop").value;
    if (!hvCrops.length) hv.crop = null;
    $("hvvi-band").value = hv.band;
    hv.band = $("hvvi-band").value || "0-59";
    const hvRows = hvviBase.filter(function (r) { return r.crop_history === hv.crop && r.das_band === hv.band; }).sort(function (a, b) {
      return String(a.farm_label).localeCompare(String(b.farm_label)) || String(a.paddock).localeCompare(String(b.paddock));
    });
    const computedHv = hvRows.filter(function (r) { return r.hvvi_status === "computed" && r.hvvi_median_spatial_cv_pct !== null && r.hvvi_median_spatial_cv_pct !== undefined && Number(r.n_hvvi_observations) >= 3; });
    $("hvvi-scope-caption").textContent = farmLabel(hv.farm) + " · " + hv.season + (hv.crop ? " · " + hv.crop : "") + " · " + (BAND_LABELS[hv.band] || hv.band);
    const availability = $("hvvi-availability");
    availability.hidden = false;
    if (!computedHv.length) availability.textContent = "No variability results are available for these paddocks in this period. At least three usable satellite observations are required.";
    else availability.textContent = computedHv.length + " of " + hvRows.length + " paddocks have variability results for this period. At least three usable satellite observations are required.";

    // Per-farm map panels with one shared quantitative HVVI scale.
    const farmsInMap = hv.farm === "all" ? uniq(hvRows.map(function (r) { return r.farm_slug; })).sort(function (a, b) { return farmLabel(a).localeCompare(farmLabel(b)); }) : [hv.farm];
    const allComputed = computedHv.map(function (r) { return Number(r.hvvi_median_spatial_cv_pct); });
    const minCv = allComputed.length ? Math.min.apply(null, allComputed) : 0;
    const maxCv = allComputed.length ? Math.max.apply(null, allComputed) : 1;
    function hvviFill(value) {
      const t = maxCv > minCv ? Math.max(0, Math.min(1, (Number(value) - minCv) / (maxCv - minCv))) : 0.5;
      return rampColour(HVVI_RAMP, t);
    }
    const hvviHost = $("chart-paddock-map");
    const hvviPanels = [];
    if (farmsInMap.length) {
      farmsInMap.forEach(function (slug, idx) {
        hvviPanels.push({ id: "hvvi-map-" + idx, slug: slug });
      });
    } else {
      hvviPanels.push({ id: "hvvi-map-0", slug: hv.farm });
    }
    hvviHost.classList.toggle("multi", hvviPanels.length > 1);
    hvviHost.innerHTML = hvviPanels.map(function (panel) {
      const panelRows = hvRows.filter(function (r) { return r.farm_slug === panel.slug; });
      const panelComputed = panelRows.filter(function (r) { return computedHv.indexOf(r) >= 0; }).length;
      return '<div class="farm-map-panel"><div class="farm-map-title"><strong>' + esc(farmLabel(panel.slug)) + "</strong><span>" +
        panelComputed + " of " + panelRows.length + ' paddocks with results</span></div><div id="' + panel.id +
        '" class="farm-map-plot" role="img" aria-label="Paddock map of within-paddock variability for ' +
        esc(farmLabel(panel.slug)) + " in " + esc(hv.season) + '"></div></div>';
    }).join("");
    hvviPanels.forEach(function (panel) {
      const slug = panel.slug;
      const features = geomFeaturesFor(slug, hv.season);
      const lookup = {};
      hvRows.filter(function (r) { return r.farm_slug === slug; }).forEach(function (r) {
        const key = r.farm_slug + "|" + r.year + "|" + String(r.runtime_field_id || r.unit_key);
        lookup[key] = r;
      });
      const mapTraces = [];
      features.forEach(function (f) {
        const key = f.farm_slug + "|" + f.year + "|" + String(f.unit_key || (f.key ? f.key.split("|")[2] : ""));
        const row = lookup[key];
        if (!row) return;
        const isComputed = computedHv.indexOf(row) >= 0;
        const val = row.hvvi_median_spatial_cv_pct;
        const fill = isComputed ? hvviFill(val) : COLOURS.missing;
        const hvviText = isComputed
          ? fmt(val, 1) + "% (IQR " + fmt(row.hvvi_q1_spatial_cv_pct, 1) + "–" + fmt(row.hvvi_q3_spatial_cv_pct, 1) + "%)"
          : "Not available";
        const observations = row.n_hvvi_observations === null || row.n_hvvi_observations === undefined ? "0" : String(row.n_hvvi_observations);
        const tr = polygonTraces(
          f, fill,
          [row.paddock, farmLabel(row.farm_slug), row.crop_history || "—", BAND_LABELS[row.das_band] || row.das_band, hvviText, observations],
          "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>Crop: %{customdata[2]}<br>Window: %{customdata[3]}<br>HVVI: %{customdata[4]}<br>Observations: %{customdata[5]}<extra></extra>",
          isComputed ? "#FFFFFF" : "#B45309", row.paddock
        );
        if (tr) mapTraces.push(tr);
      });
      if (mapTraces.length) plot(panel.id, mapTraces, mapLayout({ hovermode: "closest" }));
      else emptyPlot(panel.id, "No paddock map is available for this farm and season.");
    });
    const hvviLegend = $("hvvi-map-legend");
    if (hvviLegend) {
      let legendHtml = '<span class="numeric-legend-title">HVVI — within-paddock spatial CV (%) · shared scale</span>';
      if (allComputed.length) {
        legendHtml += '<span class="numeric-legend-scale"><span class="numeric-legend-end">' + fmt(minCv, 1) +
          '%</span><span class="numeric-legend-bar" style="background:linear-gradient(90deg,' + HVVI_RAMP.join(",") +
          ')"></span><span class="numeric-legend-end">' + fmt(maxCv, 1) + '%</span></span>';
      }
      legendHtml += '<span class="legend-item"><span class="swatch swatch-missing" aria-hidden="true"></span>Not available</span>';
      hvviLegend.innerHTML = legendHtml;
    }

    // Dot plot in neutral alphabetical order; no ranking and missing values are not plotted as zero.
    if (computedHv.length) {
      const labels = computedHv.map(function (r) { return (hv.farm === "all" ? r.farm_label + " · " : "") + r.paddock; });
      const x = computedHv.map(function (r) { return Number(r.hvvi_median_spatial_cv_pct); });
      const errPlus = [], errMinus = [], customdata = [];
      computedHv.forEach(function (r) {
        const med = Number(r.hvvi_median_spatial_cv_pct);
        const q1 = Number(r.hvvi_q1_spatial_cv_pct);
        const q3 = Number(r.hvvi_q3_spatial_cv_pct);
        errMinus.push(q1 !== null && isFinite(q1) ? Math.max(0, med - q1) : 0);
        errPlus.push(q3 !== null && isFinite(q3) ? Math.max(0, q3 - med) : 0);
        customdata.push([
          r.paddock, farmLabel(r.farm_slug), r.crop_history || "—", BAND_LABELS[r.das_band] || r.das_band,
          fmt(med, 1), fmt(q1, 1) + "–" + fmt(q3, 1), r.n_hvvi_observations === null || r.n_hvvi_observations === undefined ? "0" : String(r.n_hvvi_observations)
        ]);
      });
      plot("chart-paddock-dot", [{
        type: "scatter", mode: "markers", name: "Paddock HVVI", x: x, y: labels, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>%{customdata[3]}<br>HVVI: %{customdata[4]}%<br>IQR: %{customdata[5]}%<br>Observations: %{customdata[6]}<extra></extra>",
        marker: { color: COLOURS.vegetation, size: 11, line: { color: "#FFFFFF", width: 1 } },
        error_x: { type: "data", symmetric: false, array: errPlus, arrayminus: errMinus, color: COLOURS.muted, thickness: 1.5, width: 5 }
      }], {
        showlegend: false, margin: { l: 150, r: 28, t: 16, b: 52 },
        xaxis: { title: { text: "HVVI — spatial CV (%)" }, rangemode: "tozero", gridcolor: COLOURS.grid, automargin: true },
        yaxis: { title: { text: "" }, type: "category", categoryorder: "array", categoryarray: labels.slice().reverse(), automargin: true }
      });
    } else emptyPlot("chart-paddock-dot", "No variability results are available for this period.");

    // Table keeps every paddock visible; missing values are shown as unavailable, never zero.
    let table = '<table class="paddock-table"><thead><tr><th>Paddock</th><th class="num">HVVI</th><th class="num">Observations</th><th>Availability</th></tr></thead><tbody>';
    if (!hvRows.length) table += '<tr><td colspan="4">No paddocks are recorded for this crop and season.</td></tr>';
    hvRows.forEach(function (r) {
      const ok = computedHv.indexOf(r) >= 0;
      const hvviText = ok
        ? fmt(r.hvvi_median_spatial_cv_pct, 1) + "% <span class=\"chart-caption\">(IQR " + fmt(r.hvvi_q1_spatial_cv_pct, 1) + "–" + fmt(r.hvvi_q3_spatial_cv_pct, 1) + "%)</span>"
        : "—";
      let avail = "Available";
      if (!ok) {
        avail = Number(r.n_hvvi_observations || 0) > 0 ? "Fewer than 3 usable observations" : "No usable observations";
      }
      const label = (hv.farm === "all" ? r.farm_label + " · " : "") + r.paddock;
      table += "<tr><td>" + esc(label) + '</td><td class="num">' + hvviText + '</td><td class="num">' + esc(r.n_hvvi_observations === null || r.n_hvvi_observations === undefined ? 0 : r.n_hvvi_observations) + "</td><td>" + esc(avail) + "</td></tr>";
    });
    table += "</tbody></table>";
    $("paddock-table-wrap").innerHTML = table;
  }

  function monthAxisLabel(row) {
    const year = row.year;
    const m = Number(row.month);
    const base = MONTHS_SHORT[m - 1];
    if (row.completeness_status && row.completeness_status !== "complete_calendar_month") {
      const endStr = row.period_end_effective || row.common_reporting_cutoff || "";
      const mm = String(endStr).match(/^(\d{4})-(\d{2})-(\d{2})/);
      if (mm) return base + " " + year + " (partial to " + Number(mm[3]) + " " + MONTHS_SHORT[Number(mm[2]) - 1] + ")";
      return base + " " + year + " (partial)";
    }
    return base;
  }
  function monthHoverLabel(row) {
    const base = row.rainfall_reporting_label || monthAxisLabel(row);
    return base;
  }
  function fieldSeasonFinite(value) {
    if (value === null || value === undefined || value === "") return null;
    const n = Number(value);
    return isFinite(n) ? n : null;
  }
  function fieldSeasonDaysBetween(fromDate, toDate) {
    const a = parseTime(fromDate), b = parseTime(toDate);
    if (a === null || b === null) return null;
    return Math.round((b - a) / 86400000);
  }
  function recordedSowingDate(fieldInfo, season) {
    const row = HIST.find(function (r) {
      return r.farm_slug === fieldInfo.farm && Number(r.year) === Number(season) &&
        String(r.unit_key) === fieldInfo.unit && r.paddock === fieldInfo.paddock &&
        r.sowing_date_status === "recorded" && r.sowing_date;
    });
    return row ? String(row.sowing_date) : null;
  }
  function dailyWeatherWindow(farm, startDate, endDate) {
    const out = {
      dates: [], rain_mm: [], tmax_c: [], tmin_c: [], tavg_c: [], gdd_base_0: [],
      provenance: DAILY_WEATHER.provenance || {}
    };
    const dates = Array.isArray(DAILY_WEATHER.dates) ? DAILY_WEATHER.dates : [];
    const arrays = (DAILY_WEATHER.farms && DAILY_WEATHER.farms[farm]) || null;
    if (!arrays) return out;
    const keys = ["rain_mm", "tmax_c", "tmin_c", "tavg_c", "gdd_base_0"];
    dates.forEach(function (rawDate, i) {
      const d = String(rawDate);
      if (d < startDate || d > endDate) return;
      out.dates.push(d);
      keys.forEach(function (key) {
        const src = Array.isArray(arrays[key]) ? arrays[key] : [];
        out[key].push(fieldSeasonFinite(src[i]));
      });
    });
    return out;
  }
  function fieldSeasonNdvi(fieldInfo, season, startDate, endDate) {
    const rows = (VEG.ndvi_acquisitions || []).filter(function (r) {
      return r.farm_slug === fieldInfo.farm && Number(r.year) === Number(season) &&
        String(r.unit_key) === fieldInfo.unit && r.paddock === fieldInfo.paddock &&
        r.pasture_class === "sown_crop" && !isPastureName(r.crop_history) &&
        r.scene_date >= startDate && r.scene_date <= endDate;
    }).sort(function (a, b) { return parseTime(a.scene_date) - parseTime(b.scene_date); });
    const excludedDates = rows.filter(function (r) { return r.valid_base !== true; })
      .map(function (r) { return String(r.scene_date); });
    const valid = rows.filter(function (r) {
      return r.valid_base === true && fieldSeasonFinite(r.ndvi_mean) !== null;
    });
    const maxGap = Number(FIELD_SEASON_EVENT_RULES.max_gap_days) || 30;
    const segments = [];
    const breaks = [];
    let current = [];
    let prev = null;
    valid.forEach(function (row) {
      const d = String(row.scene_date);
      let breakReason = null;
      if (prev) {
        const gap = fieldSeasonDaysBetween(prev.scene_date, d);
        if (gap === null || gap <= 0 || gap > maxGap) {
          breakReason = "gap_over_max_days";
        } else {
          const prevDate = String(prev.scene_date);
          if (excludedDates.some(function (ed) { return ed > prevDate && ed < d; })) {
            breakReason = "excluded_observation";
          }
        }
      }
      if (breakReason && current.length) {
        breaks.push({
          from: String(prev.scene_date), to: d, reason: breakReason,
          gap_days: fieldSeasonDaysBetween(prev.scene_date, d)
        });
        segments.push(current);
        current = [];
      }
      current.push(row);
      prev = row;
    });
    if (current.length) segments.push(current);
    return {
      rows: rows, valid: valid, excludedDates: excludedDates,
      segments: segments, breaks: breaks, maxGapDays: maxGap
    };
  }
  function gddWindowFromSowing(weather, sowDate, startDate, endDate) {
    const rows = [];
    if (!sowDate) return rows;
    const windowStart = sowDate > startDate ? sowDate : startDate;
    if (windowStart > endDate) return rows;
    let cumulative = 0;
    weather.dates.forEach(function (d, i) {
      if (d < windowStart || d > endDate) return;
      const gdd = weather.gdd_base_0[i];
      if (gdd === null || gdd === undefined) return;
      cumulative += gdd;
      const das = fieldSeasonDaysBetween(sowDate, d);
      rows.push({
        date: d, gdd: gdd, cumulative: cumulative,
        daysAfterSowing: das === null ? null : das
      });
    });
    return rows;
  }
  function detectFieldSeasonEvents(ndviData, weather, sowDate, startDate, endDate) {
    const rules = FIELD_SEASON_EVENT_RULES;
    const events = [];
    const asNumber = function (v, fallback) {
      const n = Number(v);
      return isFinite(n) ? n : fallback;
    };
    const heavyMm = asNumber(rules.heavy_rain_mm, 15);
    const lowMax = asNumber(rules.low_rain_max_mm, 1);
    const lowMinDays = Math.round(asNumber(rules.low_rain_min_days, 14));
    const heatT = asNumber(rules.heat_tmax_c, 30);
    const frostT = asNumber(rules.frost_tmin_c, 0);
    const riseDelta = asNumber(rules.ndvi_rise_delta, 0.10);
    const fallDelta = asNumber(rules.ndvi_fall_delta, -0.15);

    function pushEvent(kind, panel, date, score, payload, text) {
      events.push({
        kind: kind, family: kind, panel: panel, date: date, score: score,
        payload: payload, text: text
      });
    }
    function formatDateRange(a, b) {
      if (a === b) return dateLabelYear(a);
      return dateLabel(a) + " – " + dateLabelYear(b);
    }

    // NDVI steps only between consecutive valid observations with no break.
    ndviData.segments.forEach(function (segment) {
      for (let i = 1; i < segment.length; i++) {
        const prev = segment[i - 1], cur = segment[i];
        const fromValue = fieldSeasonFinite(prev.ndvi_mean);
        const toValue = fieldSeasonFinite(cur.ndvi_mean);
        if (fromValue === null || toValue === null) continue;
        const delta = toValue - fromValue;
        if (delta >= riseDelta) {
          const fromDate = String(prev.scene_date), toDate = String(cur.scene_date);
          pushEvent(
            "ndvi_rise", 1, toDate, delta,
            { from: fromDate, to: toDate, from_value: fromValue, to_value: toValue, delta: delta, days: fieldSeasonDaysBetween(fromDate, toDate), anchor_value: toValue },
            dateLabel(fromDate) + " → " + dateLabel(toDate) + "<br>NDVI +" + fmt(delta, 2)
          );
        } else if (delta <= fallDelta) {
          const fromDate = String(prev.scene_date), toDate = String(cur.scene_date);
          pushEvent(
            "ndvi_fall", 1, toDate, -delta,
            { from: fromDate, to: toDate, from_value: fromValue, to_value: toValue, delta: delta, days: fieldSeasonDaysBetween(fromDate, toDate), anchor_value: toValue },
            dateLabel(fromDate) + " → " + dateLabel(toDate) + "<br>NDVI −" + fmt(Math.abs(delta), 2)
          );
        }
      }
    });

    // Rain events across the selected period.
    const rain = weather.rain_mm;
    weather.dates.forEach(function (d, i) {
      const mm = rain[i];
      if (mm !== null && mm >= heavyMm) {
        pushEvent(
          "heavy_rain", 2, d, mm,
          { mm: mm, anchor_value: mm },
          dateLabelYear(d) + "<br>" + fmt(mm, 1) + " mm rainfall"
        );
      }
    });
    let runStart = null;
    function closeRun(endIdx) {
      if (runStart === null) return;
      const days = endIdx - runStart + 1;
      if (days >= lowMinDays) {
        const startD = weather.dates[runStart], endD = weather.dates[endIdx];
        let total = 0;
        for (let j = runStart; j <= endIdx; j++) total += rain[j] || 0;
        pushEvent(
          "low_rain", 2, startD, days,
          { start: startD, end: endD, days: days, total_mm: Math.round(total * 100) / 100, anchor_value: 0 },
          formatDateRange(startD, endD) + "<br>" + days + " days under " + fmt(lowMax, lowMax % 1 === 0 ? 0 : 1) + " mm"
        );
      }
      runStart = null;
    }
    for (let i = 0; i < rain.length; i++) {
      const isLow = rain[i] !== null && rain[i] < lowMax;
      if (isLow) { if (runStart === null) runStart = i; }
      else closeRun(i - 1);
    }
    if (rain.length) closeRun(rain.length - 1);

    // Heat and frost only from the recorded sowing date through period end.
    if (sowDate) {
      const tempStart = sowDate > startDate ? sowDate : startDate;
      if (tempStart <= endDate) {
        weather.dates.forEach(function (d, i) {
          if (d < tempStart || d > endDate) return;
          const tmax = weather.tmax_c[i];
          if (tmax !== null && tmax >= heatT) {
            pushEvent(
              "heat", 3, d, tmax,
              { c: tmax, anchor_value: tmax },
              dateLabelYear(d) + "<br>" + fmt(tmax, 1) + " °C maximum"
            );
          }
          const tmin = weather.tmin_c[i];
          if (tmin !== null && tmin <= frostT) {
            pushEvent(
              "frost", 3, d, -tmin,
              { c: tmin, anchor_value: tmin },
              dateLabelYear(d) + "<br>" + fmt(tmin, 1) + " °C minimum"
            );
          }
        });
      }
    }
    return events;
  }
  function selectFieldSeasonEvents(events) {
    const rules = FIELD_SEASON_EVENT_RULES;
    const families = Array.isArray(rules.event_families) ? rules.event_families : ["ndvi_rise", "ndvi_fall", "low_rain", "heavy_rain", "heat", "frost"];
    const maxAnnotations = Number(rules.max_annotations) || 6;
    const chosen = [];
    families.forEach(function (family) {
      const candidates = events.filter(function (e) { return e.family === family; });
      if (!candidates.length) return;
      candidates.sort(function (a, b) {
        return (Number(b.score) - Number(a.score)) || (parseTime(a.date) - parseTime(b.date));
      });
      chosen.push(candidates[0]);
    });
    chosen.sort(function (a, b) {
      return (parseTime(a.date) - parseTime(b.date)) || String(a.kind).localeCompare(String(b.kind));
    });
    return chosen.slice(0, maxAnnotations);
  }
  function buildFieldSeasonSeries(segments, valueFn, customFn) {
    const out = { x: [], y: [], customdata: [] };
    segments.forEach(function (segment, sIdx) {
      if (sIdx > 0) {
        out.x.push(null); out.y.push(null); out.customdata.push(["", "", "", ""]);
      }
      segment.forEach(function (row) {
        out.x.push(String(row.scene_date));
        out.y.push(valueFn(row));
        out.customdata.push(customFn(row));
      });
    });
    return out;
  }
  function renderFieldSeasonHero(fieldInfo, season, period, startDate, endDate, periodLabel, fieldOpts, selectedFieldValue) {
    const linkedNote = $("climate-linked-note");
    const dynamicNote = $("climate-field-season-note");
    const ndviData = fieldSeasonNdvi(fieldInfo, season, startDate, endDate);
    const cropName = (fieldOpts.find(function (f) { return f.value === selectedFieldValue; }) || {}).crop || "";
    $("climate-linked-caption").textContent = farmLabel(fieldInfo.farm) + " · " + season + " · " + fieldInfo.paddock + (cropName ? " · " + cropName : "") + " · " + periodLabel;
    if (!ndviData.valid.length) {
      linkedNote.hidden = false;
      linkedNote.textContent = "No NDVI observations are available for the selected paddock and season.";
      if (dynamicNote) dynamicNote.textContent = "";
      emptyPlot("chart-climate-ndvi-rain", "No NDVI observations are available for this farm and season.");
      return;
    }
    linkedNote.hidden = true;
    linkedNote.textContent = "";
    const weather = dailyWeatherWindow(fieldInfo.farm, startDate, endDate);
    const sowDate = recordedSowingDate(fieldInfo, season);
    const gddRows = gddWindowFromSowing(weather, sowDate, startDate, endDate);
    const events = detectFieldSeasonEvents(ndviData, weather, sowDate, startDate, endDate);
    const selectedEvents = selectFieldSeasonEvents(events);
    const maxGap = ndviData.maxGapDays;

    // ----- Panel 1: paddock NDVI with percentile band and explicit breaks -----
    const meanSeries = buildFieldSeasonSeries(ndviData.segments, function (r) {
      return fieldSeasonFinite(r.ndvi_mean);
    }, function (r) {
      const p10 = fieldSeasonFinite(r.ndvi_p10), p90 = fieldSeasonFinite(r.ndvi_p90);
      return [
        dateLabelYear(r.scene_date), fieldInfo.paddock, r.crop_history || "—",
        fmt(r.ndvi_mean, 2), (p10 !== null && p90 !== null ? fmt(p10, 2) + "–" + fmt(p90, 2) : "—")
      ];
    });
    const upperSeries = buildFieldSeasonSeries(ndviData.segments, function (r) {
      return fieldSeasonFinite(r.ndvi_p90);
    }, function (r) {
      return [dateLabelYear(r.scene_date), fieldInfo.paddock, fmt(r.ndvi_p90, 2)];
    });
    const lowerSeries = buildFieldSeasonSeries(ndviData.segments, function (r) {
      return fieldSeasonFinite(r.ndvi_p10);
    }, function (r) {
      return [dateLabelYear(r.scene_date), fieldInfo.paddock, fmt(r.ndvi_p10, 2)];
    });
    const hasBand = upperSeries.y.some(function (v) { return v !== null; }) && lowerSeries.y.some(function (v) { return v !== null; });
    const traces = [];
    if (hasBand) {
      traces.push({
        type: "scatter", mode: "lines", name: "NDVI 90th percentile band edge",
        x: upperSeries.x, y: upperSeries.y, xaxis: "x", yaxis: "y",
        customdata: upperSeries.customdata, connectgaps: false, showlegend: false,
        line: { width: 0, color: "rgba(22,124,128,0)" },
        hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>NDVI 90th percentile: %{customdata[2]}<extra></extra>"
      });
      traces.push({
        type: "scatter", mode: "lines", name: "NDVI 10th–90th percentile band",
        x: lowerSeries.x, y: lowerSeries.y, xaxis: "x", yaxis: "y",
        customdata: lowerSeries.customdata, connectgaps: false, showlegend: false,
        fill: "tonexty", fillcolor: "rgba(22,124,128,0.16)",
        line: { width: 0, color: "rgba(22,124,128,0)" },
        hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>NDVI 10th percentile: %{customdata[2]}<extra></extra>"
      });
    }
    traces.push({
      type: "scatter", mode: "lines+markers",
      name: "Paddock NDVI · " + fieldInfo.paddock + " · " + season,
      x: meanSeries.x, y: meanSeries.y, xaxis: "x", yaxis: "y",
      customdata: meanSeries.customdata, connectgaps: false,
      line: { color: COLOURS.vegetation, width: 2.4 },
      marker: { color: COLOURS.vegetation, size: 6, line: { color: "#FFFFFF", width: 1 } },
      hovertemplate: "<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]}<br>NDVI: %{customdata[3]}<br>10th–90th percentile: %{customdata[4]}<extra></extra>"
    });

    // ----- Panel 2: daily rainfall bars + cumulative rainfall (right axis) -----
    let cumulative = 0;
    const cumulativeValues = weather.rain_mm.map(function (mm) {
      cumulative += mm === null ? 0 : mm;
      return Math.round(cumulative * 100) / 100;
    });
    if (weather.dates.length) {
      traces.push({
        type: "bar", name: "Daily rainfall · " + farmLabel(fieldInfo.farm),
        x: weather.dates, y: weather.rain_mm, xaxis: "x2", yaxis: "y2",
        customdata: weather.dates.map(function (d, i) {
          return [dateLabelYear(d), fmt(weather.rain_mm[i], 1), fmt(cumulativeValues[i], 1)];
        }),
        hovertemplate: "<b>%{customdata[0]}</b><br>Daily rainfall: %{customdata[1]} mm<br>Cumulative rainfall: %{customdata[2]} mm<extra></extra>",
        marker: { color: COLOURS.rainfall, line: { width: 0 } }
      });
      traces.push({
        type: "scatter", mode: "lines", name: "Cumulative rainfall · " + farmLabel(fieldInfo.farm),
        x: weather.dates, y: cumulativeValues, xaxis: "x2", yaxis: "y5",
        customdata: weather.dates.map(function (d, i) {
          return [dateLabelYear(d), fmt(cumulativeValues[i], 1), fmt(weather.rain_mm[i], 1)];
        }),
        hovertemplate: "<b>%{customdata[0]}</b><br>Cumulative rainfall: %{customdata[1]} mm<br>Daily rainfall: %{customdata[2]} mm<extra></extra>",
        line: { color: COLOURS.deepNavy, width: 2 }, connectgaps: false
      });
    }

    // ----- Panel 3: daily temperature range/mean + 30 °C / 0 °C shapes -----
    let tempMin = 0, tempMax = 30;
    weather.tmin_c.forEach(function (v) { if (v !== null) tempMin = Math.min(tempMin, v); });
    weather.tmax_c.forEach(function (v) { if (v !== null) tempMax = Math.max(tempMax, v); });
    const tempPad = Math.max(2, (tempMax - tempMin) * 0.08);
    if (weather.dates.length) {
      traces.push({
        type: "scatter", mode: "lines", name: "Daily maximum temperature band edge",
        x: weather.dates, y: weather.tmax_c, xaxis: "x3", yaxis: "y3",
        customdata: weather.dates.map(function (d, i) {
          return [dateLabelYear(d), fmt(weather.tmax_c[i], 1)];
        }),
        connectgaps: false, showlegend: false, line: { width: 0, color: "rgba(239,130,117,0)" },
        hovertemplate: "<b>%{customdata[0]}</b><br>Maximum temperature: %{customdata[1]} °C<extra></extra>"
      });
      traces.push({
        type: "scatter", mode: "lines", name: "Daily temperature range",
        x: weather.dates, y: weather.tmin_c, xaxis: "x3", yaxis: "y3",
        customdata: weather.dates.map(function (d, i) {
          return [dateLabelYear(d), fmt(weather.tmin_c[i], 1)];
        }),
        connectgaps: false, showlegend: false, fill: "tonexty",
        fillcolor: "rgba(239,130,117,0.22)", line: { width: 0, color: "rgba(239,130,117,0)" },
        hovertemplate: "<b>%{customdata[0]}</b><br>Minimum temperature: %{customdata[1]} °C<extra></extra>"
      });
      traces.push({
        type: "scatter", mode: "lines", name: "Daily mean temperature",
        x: weather.dates, y: weather.tavg_c, xaxis: "x3", yaxis: "y3",
        customdata: weather.dates.map(function (d, i) {
          return [dateLabelYear(d), fmt(weather.tavg_c[i], 1)];
        }),
        connectgaps: false, line: { color: COLOURS.temperature, width: 2 },
        hovertemplate: "<b>%{customdata[0]}</b><br>Mean temperature: %{customdata[1]} °C<extra></extra>"
      });
    }

    // ----- Panel 4: cumulative GDD from recorded sowing with days-after-sowing -----
    if (gddRows.length) {
      traces.push({
        type: "scatter", mode: "lines",
        name: "Cumulative heat from recorded sowing",
        x: gddRows.map(function (r) { return r.date; }),
        y: gddRows.map(function (r) { return Math.round(r.cumulative * 100) / 100; }),
        xaxis: "x4", yaxis: "y4",
        customdata: gddRows.map(function (r) {
          return [dateLabelYear(r.date), fmt(r.gdd, 1), fmt(r.cumulative, 1), r.daysAfterSowing];
        }),
        connectgaps: false, fill: "tozeroy", fillcolor: "rgba(138,138,196,0.18)",
        line: { color: COLOURS.accumulatedHeat, width: 2.2 },
        hovertemplate: "<b>%{customdata[0]}</b><br>Daily heat: %{customdata[1]} °C·d<br>Cumulative heat: %{customdata[2]} °C·d<br>Days after sowing: %{customdata[3]}<extra></extra>"
      });
    }

    const shapes = [
      { type: "line", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: 30, y1: 30,
        line: { color: FIELD_SEASON_REF_COLOURS.heat, width: 1.2, dash: "dot" }, layer: "below" },
      { type: "line", xref: "paper", yref: "y3", x0: 0, x1: 1, y0: 0, y1: 0,
        line: { color: FIELD_SEASON_REF_COLOURS.frost, width: 1.2, dash: "dot" }, layer: "below" }
    ];

    const annotations = selectedEvents.map(function (event) {
      const panel = event.panel;
      const xref = panel === 1 ? "x" : (panel === 2 ? "x2" : "x3");
      const yref = panel === 1 ? "y" : (panel === 2 ? "y2" : "y3");
      const offsets = FIELD_SEASON_OFFSETS[event.kind] || { ax: 0, ay: -30 };
      return {
        name: "event:" + event.kind,
        meta: { event_kind: event.kind, family: event.family, panel: panel, event_date: event.date },
        text: event.text,
        x: event.date, y: event.payload.anchor_value,
        xref: xref, yref: yref,
        showarrow: true, arrowhead: 0, arrowwidth: 1, arrowcolor: "#4A5B73",
        ax: offsets.ax, ay: offsets.ay, standoff: 2,
        bgcolor: "rgba(255,255,255,0.92)", bordercolor: COLOURS.line, borderwidth: 1,
        borderpad: 3, font: { family: FONT, size: 10, color: COLOURS.ink },
        align: "left"
      };
    });

    const lastGdd = gddRows.length ? gddRows[gddRows.length - 1] : null;
    const prov = weather.provenance || {};
    const commonCutoff = String(prov.common_reporting_cutoff || "");
    const lastWeatherDate = weather.dates.length ? weather.dates[weather.dates.length - 1] : "";
    const selectedMeta = selectedEvents.map(function (event) {
      return {
        family: event.family, kind: event.kind, panel: event.panel,
        date: event.date, score: Number(event.score), text: event.text,
        payload: event.payload
      };
    });
    const fieldSeasonMeta = {
      farm: fieldInfo.farm, farm_label: farmLabel(fieldInfo.farm),
      season: Number(season), paddock: fieldInfo.paddock, crop: cropName,
      period: period, period_label: periodLabel,
      date_start: startDate, date_end: endDate,
      weather_date_start: weather.dates.length ? weather.dates[0] : "",
      weather_date_end: lastWeatherDate,
      common_reporting_cutoff: commonCutoff,
      sowing_date: sowDate || "",
      days_after_sowing_end: lastGdd ? lastGdd.daysAfterSowing : null,
      days_after_sowing_end_date: lastGdd ? lastGdd.date : "",
      accumulated_heat_end: lastGdd ? Math.round(lastGdd.cumulative * 100) / 100 : null,
      ndvi_valid_observations: ndviData.valid.length,
      ndvi_excluded_observations: ndviData.excludedDates.length,
      ndvi_segments: ndviData.segments.length,
      ndvi_breaks: ndviData.breaks,
      max_gap_days: maxGap,
      events_detected: events.length,
      annotation_count: selectedEvents.length,
      selected_events: selectedMeta,
      reference_lines_c: [30, 0],
      no_stage_inference: true,
      no_causal_claims: true
    };

    const baseX = {
      domain: [0, 1], range: [startDate, endDate], type: "date",
      showgrid: false, zeroline: false, linecolor: COLOURS.line, showline: true,
      fixedrange: false
    };
    const baseY = {
      gridcolor: COLOURS.grid, zeroline: false, linecolor: COLOURS.line,
      showline: true, automargin: false, title: { standoff: 8 }
    };
    const layout = {
      showlegend: false, hovermode: "closest",
      margin: { l: 88, r: 82, t: 26, b: 54 },
      meta: { field_season: fieldSeasonMeta },
      annotations: annotations,
      shapes: shapes,
      xaxis: Object.assign({}, baseX, { anchor: "y", showticklabels: false, matches: "x4" }),
      yaxis: Object.assign({}, baseY, { domain: [0.775, 0.985], anchor: "x", title: Object.assign({ text: "Paddock NDVI" }, baseY.title) }),
      xaxis2: Object.assign({}, baseX, { anchor: "y2", showticklabels: false, matches: "x4" }),
      yaxis2: Object.assign({}, baseY, { domain: [0.525, 0.725], anchor: "x2", rangemode: "tozero", title: Object.assign({ text: "Daily rainfall (mm)" }, baseY.title) }),
      yaxis5: Object.assign({}, baseY, { overlaying: "y2", anchor: "x2", side: "right", showgrid: false, rangemode: "tozero", title: Object.assign({ text: "Cumulative rain (mm)" }, baseY.title) }),
      xaxis3: Object.assign({}, baseX, { anchor: "y3", showticklabels: false, matches: "x4" }),
      yaxis3: Object.assign({}, baseY, {
        domain: [0.275, 0.475], anchor: "x3",
        range: [Math.floor((tempMin - tempPad) * 10) / 10, Math.ceil((tempMax + tempPad) * 10) / 10],
        title: Object.assign({ text: "Temperature (°C)" }, baseY.title)
      }),
      xaxis4: Object.assign({}, baseX, {
        anchor: "y4", showticklabels: true, nticks: 7, tickformat: "%d %b",
        title: { text: "Calendar date", standoff: 8 }
      }),
      yaxis4: Object.assign({}, baseY, { domain: [0.045, 0.225], anchor: "x4", rangemode: "tozero", title: Object.assign({ text: "Cumulative heat (°C·d)" }, baseY.title) })
    };
    delete layout.yaxis.title.standoff; // keep explicit nested title objects clean
    ["yaxis2", "yaxis5", "yaxis3", "yaxis4"].forEach(function (key) {
      if (layout[key] && layout[key].title) delete layout[key].title.standoff;
    });
    plot("chart-climate-ndvi-rain", traces, layout);

    // Dynamic note: partial weather cutoff, recorded sowing and days-after-sowing end context.
    if (dynamicNote) {
      const parts = [];
      if (weather.dates.length) {
        const partialEnd = commonCutoff && commonCutoff >= startDate && endDate > commonCutoff ? commonCutoff : (lastWeatherDate && lastWeatherDate < endDate ? lastWeatherDate : "");
        if (partialEnd) parts.push("Daily weather for " + farmLabel(fieldInfo.farm) + " is shown to " + dateLabelYear(partialEnd) + " within the selected period.");
        else parts.push("Daily weather for " + farmLabel(fieldInfo.farm) + " covers the selected period.");
      } else {
        parts.push("No daily weather is available for " + farmLabel(fieldInfo.farm) + " in the selected period.");
      }
      if (sowDate) {
        if (lastGdd) {
          parts.push("Recorded sowing was " + dateLabelYear(sowDate) + "; by " + dateLabelYear(lastGdd.date) + " this is " + lastGdd.daysAfterSowing + " days after sowing, with " + fmt(lastGdd.cumulative, 0) + " °C·d accumulated.");
        } else {
          parts.push("Recorded sowing was " + dateLabelYear(sowDate) + ", outside the selected period.");
        }
      } else {
        parts.push("No recorded sowing date is available for this paddock and season, so accumulated heat and days after sowing are not shown.");
      }
      parts.push("Reference lines mark 30 °C and 0 °C. Event callouts are descriptive and do not imply cause.");
      dynamicNote.textContent = parts.join(" ");
    }
  }
  function renderClimate() {
    const c = state.climate;
    fillSelect("climate-farm", farmOptions(), c.farm);
    c.farm = $("climate-farm").value;
    fillSelect("climate-season", yearOptions(), String(c.season));
    c.season = Number($("climate-season").value);
    $("climate-period").value = c.period;
    c.period = $("climate-period").value || "growing_season_apr_nov";
    const periodLabel = c.period === "growing_season_apr_nov" ? "Growing season (Apr–Nov)" : "Calendar year (Jan–Dec)";
    const farmSlugs = c.farm === "all" ? uniq(CLIMATE.filter(function (r) { return r.period === c.period; }).map(function (r) { return r.farm_slug; })).sort(function (a, b) { return farmLabel(a).localeCompare(farmLabel(b)); }) : [c.farm];

    // 1. Seasonal weather — growing-season rainfall by year.
    const periodRows = CLIMATE.filter(function (r) { return r.period === c.period && matchesFarm(r, c.farm); });
    $("climate-rain-title").textContent = (c.period === "growing_season_apr_nov" ? "Growing-season rainfall by year" : "Calendar-year rainfall by year");
    const rainfallYears = uniq(periodRows.map(function (r) { return r.year; })).sort(function (a, b) { return a - b; });
    const rainTraces = farmSlugs.map(function (slug) {
      const rowsForFarm = periodRows.filter(function (r) { return r.farm_slug === slug; });
      if (!rowsForFarm.length) return null;
      const ys = [];
      const customdata = [];
      const labels = rainfallYears.map(function (y) {
        const r = rowsForFarm.find(function (x) { return Number(x.year) === Number(y); });
        ys.push(r ? Number(r.rain_total_mm) : null);
        customdata.push(r ? [
          farmLabel(slug), String(y), periodLabel, fmt(r.rain_total_mm, 1),
          r.period_complete === false ? ("Partial period to " + (r.period_end || "")) : "Full period"
        ] : ["", String(y), periodLabel, "", "No record"]);
        return String(y) + (r && r.period_complete === false ? " (partial)" : "");
      });
      return {
        type: "bar", name: farmLabel(slug), x: labels, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]} · %{customdata[1]}</b><br>%{customdata[2]}<br>Rainfall: %{customdata[3]} mm<br>%{customdata[4]}<extra></extra>",
        marker: { color: c.farm === "all" ? farmColour(slug) : COLOURS.rainfall, line: { color: "#FFFFFF", width: 0.7 } }
      };
    }).filter(Boolean);
    if (rainTraces.length) {
      plot("chart-climate-rain", rainTraces, {
        barmode: "group", bargap: 0.26, showlegend: c.farm === "all" && rainTraces.length > 1,
        xaxis: { title: { text: "Season" }, type: "category", gridcolor: COLOURS.grid },
        yaxis: { title: { text: "Rainfall (mm)" }, rangemode: "tozero", gridcolor: COLOURS.grid },
        margin: { l: 58, r: 20, t: 16, b: (c.farm === "all" && rainTraces.length > 1 ? 78 : 54) },
        legend: { orientation: "h", x: 0, y: -0.24 }
      });
    } else emptyPlot("chart-climate-rain", "No rainfall records are available for the selected farm and period.");
    $("climate-rain-caption").textContent = farmLabel(c.farm) + " · " + periodLabel + (c.farm === "all" ? " · each farm shown separately" : "");
    const partialRain = periodRows.some(function (r) { return r.period_complete === false; });
    $("climate-rain-note").textContent = c.farm === "all"
      ? "Each farm is shown separately; rainfall is not summed or averaged across farms." + (partialRain ? " Partial periods are labelled on the axis." : "")
      : "Farm-level rainfall totals in millimetres for " + farmLabel(c.farm) + "." + (partialRain ? " Partial periods are labelled on the axis." : "");

    // Selected season summary line (short, plain).
    const selClim = periodRows.find(function (r) { return Number(r.year) === c.season && (c.farm === "all" || r.farm_slug === c.farm); });
    if (c.farm !== "all" && selClim) {
      $("climate-summary").innerHTML = '<div class="callout info-callout">' + esc(farmLabel(c.farm)) + " · " + esc(c.season) + " · " + esc(periodLabel) + ": " + fmt(selClim.rain_total_mm, 1) + " mm rainfall, average temperature " + fmt(selClim.tmean_mean_c, 1) + " °C.</div>";
    } else {
      $("climate-summary").innerHTML = '<div class="callout info-callout">' + esc(periodLabel) + " · " + esc(c.season) + (c.farm === "all" ? " · select a farm for a single-farm summary." : "") + "</div>";
    }

    // Monthly rainfall and monthly mean temperature.
    const monthRows = MONTHLY.filter(function (r) {
      if (!matchesFarm(r, c.farm) || Number(r.year) !== c.season) return false;
      const m = Number(r.month);
      return c.period === "growing_season_apr_nov" ? (m >= 4 && m <= 11) : true;
    }).sort(function (a, b) { return Number(a.month) - Number(b.month) || farmLabel(a.farm_slug).localeCompare(farmLabel(b.farm_slug)); });
    const months = uniq(monthRows.map(function (r) { return Number(r.month); })).sort(function (a, b) { return a - b; });
    const monthLabels = months.map(function (m) {
      const r = monthRows.find(function (x) { return Number(x.month) === m; });
      return r ? monthAxisLabel(r) : MONTHS_SHORT[m - 1];
    });
    const monthlyFarms = uniq(monthRows.map(function (r) { return r.farm_slug; })).sort(function (a, b) { return farmLabel(a).localeCompare(farmLabel(b)); });
    const rainMonthlyTraces = monthlyFarms.map(function (slug) {
      const rowsForFarm = monthRows.filter(function (r) { return r.farm_slug === slug; });
      const ys = [];
      const customdata = [];
      months.forEach(function (m) {
        const r = rowsForFarm.find(function (x) { return Number(x.month) === m; });
        ys.push(r ? Number(r.rain_total_mm) : null);
        customdata.push(r ? [
          farmLabel(slug), r.month_name, String(r.year), monthHoverLabel(r), fmt(r.rain_total_mm, 1)
        ] : ["", MONTHS_LONG[m - 1], "", "", ""]);
      });
      return {
        type: "bar", name: farmLabel(slug), x: monthLabels, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]} · %{customdata[1]} %{customdata[2]}</b><br>%{customdata[3]}<br>Rainfall: %{customdata[4]} mm<extra></extra>",
        marker: { color: c.farm === "all" ? farmColour(slug) : COLOURS.rainfall, line: { color: "#FFFFFF", width: 0.6 } }
      };
    });
    const tempMonthlyTraces = monthlyFarms.map(function (slug, idx) {
      const rowsForFarm = monthRows.filter(function (r) { return r.farm_slug === slug; });
      const ys = [];
      const customdata = [];
      months.forEach(function (m) {
        const r = rowsForFarm.find(function (x) { return Number(x.month) === m; });
        ys.push(r ? Number(r.tmean_mean_c) : null);
        customdata.push(r ? [
          farmLabel(slug), r.month_name, String(r.year), fmt(r.tmean_mean_c, 1)
        ] : ["", MONTHS_LONG[m - 1], "", ""]);
      });
      const multi = c.farm === "all" && monthlyFarms.length > 1;
      const colour = multi ? farmColour(slug) : COLOURS.temperature;
      return {
        type: "scatter", mode: "lines+markers", name: farmLabel(slug), x: monthLabels, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]} · %{customdata[1]} %{customdata[2]}</b><br>Average temperature: %{customdata[3]} °C<extra></extra>",
        connectgaps: false,
        line: { color: colour, width: 3 },
        marker: { color: colour, symbol: multi ? FARM_MARKERS[idx % FARM_MARKERS.length] : "circle", size: 8, line: { color: "#FFFFFF", width: 1 } }
      };
    });
    const multiMonthly = c.farm === "all" && monthlyFarms.length > 1;
    const monthlyMargin = { l: 56, r: 16, t: 16, b: multiMonthly ? 86 : 62 };
    if (rainMonthlyTraces.length) {
      plot("chart-climate-monthly-rain", rainMonthlyTraces, {
        barmode: "group", showlegend: multiMonthly,
        margin: monthlyMargin,
        xaxis: { title: { text: "" }, type: "category", gridcolor: COLOURS.grid, tickangle: -25 },
        yaxis: { title: { text: "Rainfall (mm)" }, rangemode: "tozero", gridcolor: COLOURS.grid, automargin: true },
        legend: { orientation: "h", x: 0, y: -0.3 }
      });
      plot("chart-climate-monthly-temp", tempMonthlyTraces, {
        showlegend: multiMonthly,
        margin: monthlyMargin,
        xaxis: { title: { text: "" }, type: "category", gridcolor: COLOURS.grid, tickangle: -25 },
        yaxis: { title: { text: "Average temperature (°C)" }, gridcolor: COLOURS.grid, automargin: true },
        legend: { orientation: "h", x: 0, y: -0.3 }
      });
    } else {
      emptyPlot("chart-climate-monthly-rain", "No monthly rainfall records are available.");
      emptyPlot("chart-climate-monthly-temp", "No monthly temperature records are available.");
    }
    $("climate-monthly-rain-caption").textContent = farmLabel(c.farm) + " · " + c.season + " · " + periodLabel;
    $("climate-monthly-temp-caption").textContent = farmLabel(c.farm) + " · " + c.season + " · " + periodLabel + " · monthly average";
    const partialMonths = monthRows.filter(function (r) { return r.completeness_status !== "complete_calendar_month"; });
    let partialNote = "";
    if (partialMonths.length) {
      const p = partialMonths[0];
      const mm = String(p.period_end_effective || p.common_reporting_cutoff || "").match(/^(\d{4})-(\d{2})-(\d{2})/);
      if (mm) partialNote = " " + p.month_name + " " + p.year + " is partial to " + Number(mm[3]) + " " + MONTHS_LONG[Number(mm[2]) - 1] + ".";
    }
    $("climate-monthly-note").textContent = "Monthly values for the selected farm and season." + partialNote;

    // 2. Field-season hero: four stacked panels on one shared calendar axis.
    const ndviAll = (VEG.ndvi_acquisitions || []).filter(function (r) {
      return matchesFarm(r, c.farm) && Number(r.year) === c.season && r.valid_base === true && r.pasture_class === "sown_crop" && !isPastureName(r.crop_history);
    });
    const fieldMap = {};
    ndviAll.forEach(function (r) {
      const key = r.farm_slug + "|" + String(r.unit_key) + "|" + r.paddock;
      if (!fieldMap[key]) fieldMap[key] = { value: key, farm: r.farm_slug, unit: String(r.unit_key), paddock: r.paddock, crop: r.crop_history, label: (c.farm === "all" ? farmLabel(r.farm_slug) + " · " : "") + r.paddock + (r.crop_history ? " (" + r.crop_history + ")" : "") };
    });
    const fieldOpts = Object.keys(fieldMap).map(function (k) { return fieldMap[k]; }).sort(function (a, b) { return String(a.label).localeCompare(String(b.label)); });
    const fieldSelectOpts = fieldOpts.length ? fieldOpts.map(function (o) { return { value: o.value, label: o.label }; }) : [{ value: "", label: "No paddock available" }];
    fillSelect("climate-ndvi-field", fieldSelectOpts, c.field);
    c.field = $("climate-ndvi-field").value || "";
    const fieldInfo = parsePaddockValue(c.field);
    const yearStr = String(c.season);
    const startDate = c.period === "growing_season_apr_nov" ? yearStr + "-04-01" : yearStr + "-01-01";
    const endDate = c.period === "growing_season_apr_nov" ? yearStr + "-11-30" : yearStr + "-12-31";
    const linkedNote = $("climate-linked-note");
    if (fieldInfo) {
      renderFieldSeasonHero(fieldInfo, c.season, c.period, startDate, endDate, periodLabel, fieldOpts, c.field);
    } else {
      linkedNote.hidden = false;
      linkedNote.textContent = "No paddock NDVI observations are available for the selected farm and season.";
      $("climate-linked-caption").textContent = farmLabel(c.farm) + " · " + c.season + " · no paddock observations";
      const dynamicNote = $("climate-field-season-note");
      if (dynamicNote) dynamicNote.textContent = "";
      emptyPlot("chart-climate-ndvi-rain", "No NDVI observations are available for this farm and season.");
    }

    renderSoil();
  }

  function soilCompatibilityText() {
    const checked = Number(SOIL_COMPAT.checked_field_count || 0);
    const compatible = Number(SOIL_COMPAT.compatible_field_count || 0);
    const incompatible = Number(SOIL_COMPAT.incompatible_field_count || 0);
    if (!checked) return "Soil map uses current audited field boundaries where available.";
    const years = (SOIL_COMPAT.current_geometry_years || []).slice().sort(function (a, b) { return Number(a) - Number(b); });
    let yearText = "";
    if (years.length === 1) yearText = " (" + years[0] + ")";
    else if (years.length > 1) {
      const consecutive = years.every(function (y, i) { return i === 0 || Number(y) === Number(years[i - 1]) + 1; });
      yearText = " (" + (consecutive ? years[0] + "–" + years[years.length - 1] : years.join(", ")) + ")";
    }
    if (incompatible > 0) {
      return compatible + " of " + checked + " mapped paddocks match current audited field boundaries" + yearText +
        ". " + incompatible + " paddock" + (incompatible === 1 ? " is" : "s are") + " not shown because a matching current boundary is unavailable.";
    }
    return "All " + compatible + " mapped paddocks match current audited field boundaries" + yearText + ".";
  }
  function soilMapEmpty(message) {
    const host = $("chart-soil-map");
    if (host) {
      host.classList.remove("multi");
      host.innerHTML = '<div class="farm-map-panel"><div class="farm-map-title"><strong>Mapped paddocks</strong><span>Soil estimate by paddock</span></div><div id="soil-map-0" class="farm-map-plot" role="img" aria-label="Mapped paddock soil estimates"></div></div>';
    }
    emptyPlot("soil-map-0", message);
    const legend = $("soil-map-legend");
    if (legend) legend.innerHTML = "";
  }
  function renderSoil() {
    const s = state.soil;
    const compatEl = $("soil-map-compatibility");
    if (compatEl) compatEl.textContent = soilCompatibilityText();
    const props = SOIL.properties || [];
    const propOpts = props.map(function (p) { return { value: p.property, label: p.attribute }; });
    if (!propOpts.length) {
      emptyPlot("chart-soil-depth-farm", "No mapped soil estimates are available.");
      emptyPlot("chart-soil-depth-paddock", "No mapped soil estimates are available.");
      soilMapEmpty("No mapped soil estimates are available.");
      return;
    }
    fillSelect("soil-property-select", propOpts, s.property);
    s.property = $("soil-property-select").value || propOpts[0].value;
    const propMeta = props.find(function (p) { return p.property === s.property; }) || props[0];
    const attribute = propMeta.attribute || propMeta.property;
    const units = propMeta.units || "";
    fillSelect("soil-depth-farm", farmOptions(), s.farm);
    s.farm = $("soil-depth-farm").value;

    const depths = (SOIL.depths || []).map(function (d) { return d.depth; });
    const depthLabels = depths.map(function (d) { return String(d).replace("-", "–"); });
    const summaryRows = (SOIL.farm_summary || []).filter(function (r) {
      return r.property === s.property && matchesFarm(r, s.farm) && depths.indexOf(r.depth) >= 0;
    });
    const summaryFarms = uniq(summaryRows.map(function (r) { return r.farm_slug; })).sort(function (a, b) { return farmLabel(a).localeCompare(farmLabel(b)); });

    $("soil-property-title").textContent = attribute + " by depth";
    $("soil-farm-title").textContent = "Farm summary — average of paddock estimates, not area-weighted";
    const farmTraces = summaryFarms.map(function (slug) {
      const rowsForFarm = summaryRows.filter(function (r) { return r.farm_slug === slug; });
      const ys = [];
      const customdata = [];
      depths.forEach(function (d) {
        const row = rowsForFarm.find(function (r) { return r.depth === d; });
        ys.push(row ? Number(row.unweighted_mean_of_paddock_estimates) : null);
        customdata.push(row ? [
          farmLabel(slug), String(d).replace("-", "–"), fmt(row.unweighted_mean_of_paddock_estimates, 2), units,
          String(row.paddock_count), fmt(row.min_of_paddock_estimates, 2) + "–" + fmt(row.max_of_paddock_estimates, 2)
        ] : [farmLabel(slug), String(d).replace("-", "–"), "", units, "", ""]);
      });
      return {
        type: "bar", name: farmLabel(slug), x: depthLabels, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]} · %{customdata[1]}</b><br>" + attribute.replace(/%/g, "%%") + ": %{customdata[2]} %{customdata[3]}<br>Average of %{customdata[4]} paddock estimates<br>Range: %{customdata[5]} %{customdata[3]}<extra></extra>",
        marker: { color: farmColour(slug), line: { color: "#FFFFFF", width: 0.7 } }
      };
    });
    if (farmTraces.length) {
      plot("chart-soil-depth-farm", farmTraces, {
        barmode: "group", showlegend: summaryFarms.length > 1,
        margin: { l: 64, r: 16, t: 16, b: summaryFarms.length > 1 ? 82 : 54 },
        xaxis: { title: { text: "Soil depth" }, type: "category", gridcolor: COLOURS.grid },
        yaxis: { title: { text: attribute + (units ? " (" + units + ")" : "") }, gridcolor: COLOURS.grid, automargin: true },
        legend: { orientation: "h", x: 0, y: -0.26 }
      });
    } else emptyPlot("chart-soil-depth-farm", "No mapped depth profiles are available for this farm.");

    const profRows = (SOIL.paddock_profiles || []).filter(function (r) { return r.property === s.property && matchesFarm(r, s.farm) && depths.indexOf(r.depth) >= 0; });
    const paddockMap = {};
    profRows.forEach(function (r) {
      const key = r.farm_slug + "|" + String(r.field_id) + "|" + r.paddock_name;
      if (!paddockMap[key]) paddockMap[key] = { value: key, farm: r.farm_slug, field: String(r.field_id), paddock: r.paddock_name, label: (s.farm === "all" ? farmLabel(r.farm_slug) + " · " : "") + r.paddock_name };
    });
    const pOpts = Object.keys(paddockMap).map(function (k) { return paddockMap[k]; }).sort(function (a, b) { return String(a.label).localeCompare(String(b.label)); });
    const pSelectOpts = pOpts.length ? pOpts.map(function (o) { return { value: o.value, label: o.label }; }) : [{ value: "", label: "No paddock available" }];
    fillSelect("soil-depth-paddock", pSelectOpts, s.paddock);
    s.paddock = $("soil-depth-paddock").value || "";
    const pInfo = parsePaddockValue(s.paddock);
    const pRows = pInfo ? profRows.filter(function (r) { return r.farm_slug === pInfo.farm && String(r.field_id) === pInfo.unit && r.paddock_name === pInfo.paddock; }) : [];
    if (pInfo && pRows.length) {
      const ys = [];
      const customdata = [];
      depths.forEach(function (d) {
        const row = pRows.find(function (r) { return r.depth === d; });
        ys.push(row ? Number(row.mean) : null);
        customdata.push(row ? [
          pInfo.paddock, String(d).replace("-", "–"), farmLabel(pInfo.farm), fmt(row.mean, 2), units
        ] : [pInfo.paddock, String(d).replace("-", "–"), farmLabel(pInfo.farm), "", units]);
      });
      $("soil-paddock-title").textContent = "Selected paddock profile — " + pInfo.paddock;
      $("soil-paddock-summary").textContent = farmLabel(pInfo.farm) + " · " + pInfo.paddock + " · mapped estimates by depth.";
      plot("chart-soil-depth-paddock", [{
        type: "bar", name: pInfo.paddock, x: depthLabels, y: ys, customdata: customdata,
        hovertemplate: "<b>%{customdata[0]} · %{customdata[1]}</b><br>%{customdata[2]}<br>" + attribute.replace(/%/g, "%%") + ": %{customdata[3]} %{customdata[4]}<extra></extra>",
        marker: { color: COLOURS.mint, line: { color: "#FFFFFF", width: 0.7 } }
      }], {
        showlegend: false, margin: { l: 64, r: 16, t: 16, b: 54 },
        xaxis: { title: { text: "Soil depth" }, type: "category", gridcolor: COLOURS.grid },
        yaxis: { title: { text: attribute + (units ? " (" + units + ")" : "") }, gridcolor: COLOURS.grid, automargin: true }
      });
    } else {
      emptyPlot("chart-soil-depth-paddock", "No paddock profiles are available for this property and farm.");
      $("soil-paddock-summary").textContent = "";
    }
    $("soil-farm-summary").textContent = summaryFarms.length > 1
      ? "Each farm is shown separately; each bar is the unweighted average of paddock estimates."
      : (summaryFarms.length ? "Average of paddock estimates for " + farmLabel(summaryFarms[0]) + "; paddock count and range are shown on hover." : "No farm summary is available for this property.");

    // Mapped paddock-level 0–30 cm soil estimates using exact current audited
    // geometry keys supplied by the payload (never historical or guessed keys).
    const fieldKeyMap = {
      BULKDENSITY: "bulk_density_g_cm3_0_30", CARBON: "organic_carbon_pct_0_30", CEC: "cec_meq_100g_0_30",
      CLAY: "clay_pct_0_30", PHCALCIUMCHLORIDE: "ph_cacl2_0_30", SAND: "sand_pct_0_30", SILT: "silt_pct_0_30"
    };
    const fieldKey = fieldKeyMap[s.property];
    function compatibleRow(r) {
      if (!fieldKey || r.current_geometry_compatible !== true || !r.current_geometry_key) return false;
      const value = r[fieldKey];
      if (value === null || value === undefined || value === "" || !isFinite(Number(value))) return false;
      const feature = GEOM[r.current_geometry_key];
      if (!feature || feature.boundary_source !== "runtime_boundary") return false;
      if (r.farm_slug !== undefined && feature.farm_slug !== undefined && feature.farm_slug !== r.farm_slug) return false;
      return true;
    }
    const soilFields = (P.environment.soil_field_context || []).filter(function (r) { return matchesFarm(r, s.farm) && compatibleRow(r); });
    const soilFarmSlugs = uniq(soilFields.map(function (r) { return r.farm_slug; })).sort(function (a, b) { return farmLabel(a).localeCompare(farmLabel(b)); });
    const vals = soilFields.map(function (r) { return Number(r[fieldKey]); });
    const minV = vals.length ? Math.min.apply(null, vals) : 0;
    const maxV = vals.length ? Math.max.apply(null, vals) : 1;
    $("soil-map-title").textContent = "Mapped paddock " + attribute.toLowerCase() + " estimates";
    $("soil-map-caption").textContent = soilFields.length
      ? "0–30 cm mapped estimate · " + attribute + " (" + units + ") · earth-tone shading from pale to dark for lower to higher values; hover for values"
      : "0–30 cm mapped estimates";
    const host = $("chart-soil-map");
    const legend = $("soil-map-legend");
    if (!soilFields.length) {
      if (legend) legend.innerHTML = "";
      soilMapEmpty("No mapped paddock soil estimates are available for this farm and property.");
      return;
    }
    host.classList.toggle("multi", soilFarmSlugs.length > 1);
    host.innerHTML = soilFarmSlugs.map(function (slug, idx) {
      const farmRows = soilFields.filter(function (r) { return r.farm_slug === slug; });
      return '<div class="farm-map-panel"><div class="farm-map-title"><strong>' + esc(farmLabel(slug)) +
        "</strong><span>" + farmRows.length + " mapped paddock" + (farmRows.length === 1 ? "" : "s") +
        '</span></div><div id="soil-map-' + idx + '" class="farm-map-plot" role="img" aria-label="Mapped 0 to 30 cm ' +
        esc(attribute) + " for " + esc(farmLabel(slug)) + '"></div></div>';
    }).join("");
    soilFarmSlugs.forEach(function (slug, idx) {
      const farmRows = soilFields.filter(function (r) { return r.farm_slug === slug; });
      const mapTraces = [];
      farmRows.forEach(function (row) {
        const feature = GEOM[row.current_geometry_key];
        if (!feature) return;
        const value = Number(row[fieldKey]);
        const t = maxV > minV ? (value - minV) / (maxV - minV) : 0.5;
        const fill = rampColour(SOIL_RAMP, t);
        const tr = polygonTraces(
          feature, fill,
          [row.paddock_name, farmLabel(slug), attribute, fmt(value, 2) + (units ? " " + units : "")],
          "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]} (0–30 cm): %{customdata[3]}<br>Mapped estimate — check with soil sampling<extra></extra>",
          "#FFFFFF", row.paddock_name
        );
        if (tr) mapTraces.push(tr);
      });
      if (mapTraces.length) plot("soil-map-" + idx, mapTraces, mapLayout({ hovermode: "closest" }));
      else emptyPlot("soil-map-" + idx, "No mapped paddock soil estimates are available for this farm and property.");
    });
    if (legend) {
      let legendHtml = '<span class="numeric-legend-title">Mapped ' + esc(attribute) + " (0–30 cm)" +
        (units ? " · " + esc(units) : "") + ' · shared scale</span>';
      legendHtml += '<span class="numeric-legend-scale"><span class="numeric-legend-end">' + fmt(minV, 2) +
        '</span><span class="numeric-legend-bar" style="background:linear-gradient(90deg,' + SOIL_RAMP.join(",") +
        ')"></span><span class="numeric-legend-end">' + fmt(maxV, 2) + (units ? " " + esc(units) : "") + "</span></span>";
      legend.innerHTML = legendHtml;
    }
  }

  function miniBars(items) {
    return '<div class="insight-bars">' + items.map(function (it) {
      const w = Math.max(0, Math.min(100, Number(it.width) || 0));
      return '<div class="insight-bar-row"><span class="insight-bar-label">' + esc(it.label) + '</span><span class="insight-bar-value">' + esc(it.value) + '</span><div class="insight-bar-track"><span class="insight-bar-fill" style="width:' + w.toFixed(1) + '%;background:' + (it.color || COLOURS.deepNavy) + '"></span></div></div>';
    }).join("") + "</div>";
  }
  function insightCardHtml(card) {
    return '<article class="insight-card">' +
      '<span class="insight-scope-chip">' + esc(card.chip) + "</span>" +
      "<h4>" + esc(card.headline) + "</h4>" +
      '<div class="insight-figure"><span class="figure-value">' + esc(card.figure) + '</span><span class="figure-sub">' + esc(card.figureSub) + "</span></div>" +
      (card.chartHtml || "") +
      '<p>' + esc(card.observation) + "</p>" +
      '<div class="insight-consideration"><strong>Consider:</strong> ' + esc(card.consideration) + "</div>" +
      '<button type="button" class="insight-link" data-goto="' + esc(card.goto) + '">' + esc(card.gotoLabel) + "</button>" +
      "</article>";
  }
  function quantile(sorted, q) {
    if (!sorted.length) return null;
    const pos = (sorted.length - 1) * q;
    const base = Math.floor(pos);
    const rest = pos - base;
    if (sorted[base + 1] !== undefined) return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
    return sorted[base];
  }
  function buildInsights() {
    const farm = state.farm;
    const season = Number(state.season);
    const scope = HIST.filter(function (r) { return matchesFarm(r, farm) && Number(r.year) === season; });
    const cropRows = scope.filter(isCropRow);
    const cards = [];
    let feature = null;

    // Prominent feature: crop area composition for the selected farm/season.
    if (cropRows.length) {
      const byCrop = {};
      cropRows.forEach(function (r) { byCrop[r.crop_history] = (byCrop[r.crop_history] || 0) + (Number(r.area_ha) || 0); });
      const crops = Object.keys(byCrop).sort(function (a, b) { return byCrop[b] - byCrop[a]; });
      const total = crops.reduce(function (s, c) { return s + byCrop[c]; }, 0);
      const top = crops[0];
      const share = pct(byCrop[top], total);
      let headline;
      if (top === "Canola" && share > 50 && farm === "all") headline = "Canola accounted for more than half of cropped area in " + season + ".";
      else if (share >= 99.5) headline = top + " accounted for all cropped area in " + season + ".";
      else if (share > 50) headline = top + " accounted for more than half of cropped area in " + season + ".";
      else headline = top + " was the largest crop by area in " + season + ".";
      const bars = crops.map(function (c) {
        return { label: c, value: fmt(pct(byCrop[c], total), 1) + "% · " + fmt(byCrop[c], 1) + " ha", width: pct(byCrop[c], total), color: cropColour(c) };
      });
      feature = {
        chip: "Selected season · " + farmLabel(farm) + " · " + season,
        headline: headline,
        figure: fmt(share, 1) + "%",
        figureSub: fmt(byCrop[top], 1) + " ha of " + fmt(total, 1) + " ha cropped area",
        chartHtml: miniBars(bars),
        observation: top + " was the largest crop " + (farm === "all" ? "across all farms with records" : "in " + farmLabel(farm)) + " in " + season + ", covering " + fmt(byCrop[top], 1) + " ha." + (farm === "all" ? " Farm inclusion changes across years, so compare like-for-like records for each farm." : " This is based on recorded paddocks for this farm and season."),
        consideration: "Review the role of " + top + " in next season's rotation and check paddock records in Crop history.",
        goto: "section-history", gotoLabel: "Open Crop history"
      };
    } else {
      feature = {
        chip: "Selected season · " + farmLabel(farm) + " · " + season,
        headline: "No cropping records are available for " + farmLabel(farm) + " in " + season + ".",
        figure: "0 ha", figureSub: "No recorded cropped area in this season",
        chartHtml: "",
        observation: "There are no recorded paddock crop records for " + farmLabel(farm) + " in " + season + ". Other seasons may contain records.",
        consideration: "Choose another season above or check Paddock records in Crop history for this farm's recorded seasons.",
        goto: "section-history", gotoLabel: "Open Crop history"
      };
    }

    // Consecutive-season crop changes (same farm/unit/consecutive year only).
    const trForSeason = TRANS.filter(function (r) { return matchesFarm(r, farm) && Number(r.to_year) === season && Number(r.from_year) === season - 1; });
    if (trForSeason.length) {
      const supported = trForSeason.length;
      const changed = trForSeason.filter(function (r) { return r.same_crop === false; }).length;
      const changedPct = pct(changed, supported);
      cards.push({
        chip: "Selected season · " + (season - 1) + " → " + season,
        headline: changed + " of " + supported + " paddocks changed crop between " + (season - 1) + " and " + season + ".",
        figure: fmt(changedPct, 1) + "%", figureSub: changed + " changed crop out of " + supported + " comparable paddocks",
        chartHtml: miniBars([
          { label: "Changed crop", value: changed + " paddocks", width: changedPct, color: COLOURS.deepNavy },
          { label: "Stayed in same crop", value: (supported - changed) + " paddocks", width: 100 - changedPct, color: COLOURS.line }
        ]),
        observation: "Where the same paddock had physically continuous boundaries in both seasons, " + changed + " of " + supported + " changed crop.",
        consideration: "Review rotation choices in Crop history and check which paddocks stayed in the same crop.",
        goto: "section-history", gotoLabel: "Open Crop history"
      });
    }

    // Specific paddock observed vegetation variability with support.
    const hvRows = (VEG.hvvi_das_band_summary || []).filter(function (r) {
      return matchesFarm(r, farm) && Number(r.year) === season && r.pasture_class !== "established_pasture" && !isPastureName(r.crop_history) &&
        r.hvvi_status === "computed" && r.hvvi_median_spatial_cv_pct !== null && r.hvvi_median_spatial_cv_pct !== undefined && Number(r.n_hvvi_observations) >= 3;
    }).sort(function (a, b) {
      return String(a.farm_label).localeCompare(String(b.farm_label)) || String(a.paddock).localeCompare(String(b.paddock)) || String(a.das_band).localeCompare(String(b.das_band));
    });
    if (hvRows.length) {
      const r = hvRows[0];
      const med = Number(r.hvvi_median_spatial_cv_pct);
      const q1 = r.hvvi_q1_spatial_cv_pct === null || r.hvvi_q1_spatial_cv_pct === undefined ? med : Number(r.hvvi_q1_spatial_cv_pct);
      const q3 = r.hvvi_q3_spatial_cv_pct === null || r.hvvi_q3_spatial_cv_pct === undefined ? med : Number(r.hvvi_q3_spatial_cv_pct);
      const maxBar = Math.max(q3 * 1.25, med * 1.25, 1);
      const win = BAND_LABELS[r.das_band] || r.das_band;
      cards.push({
        chip: "Selected season · " + r.farm_label + " · " + r.crop_history,
        headline: r.farm_label + " · " + r.paddock + " had a median HVVI of " + fmt(med, 1) + "% in " + season + ".",
        figure: fmt(med, 1) + "%", figureSub: "Median within-paddock spatial variation · " + win + " · " + r.n_hvvi_observations + " observations",
        chartHtml: miniBars([
          { label: "Lower quartile", value: fmt(q1, 1) + "%", width: (q1 / maxBar) * 100, color: COLOURS.hvviLow },
          { label: "Median", value: fmt(med, 1) + "%", width: (med / maxBar) * 100, color: COLOURS.hvviHigh },
          { label: "Upper quartile", value: fmt(q3, 1) + "%", width: (q3 / maxBar) * 100, color: COLOURS.hvviLow }
        ]),
        observation: r.paddock + " (" + r.crop_history + ") showed this median spatial variation in vegetation greenness during " + win + " in " + season + ", based on " + r.n_hvvi_observations + " usable observations.",
        consideration: "Inspect NDVI for this paddock and check any variation on the ground; greater variation does not necessarily mean poorer crop health.",
        goto: "section-vegetation", gotoLabel: "Open Crop development"
      });
    }

    // Complete comparable growing-season rainfall difference.
    const growRows = CLIMATE.filter(function (r) { return r.period === "growing_season_apr_nov" && matchesFarm(r, farm) && r.period_complete === true; });
    if (farm === "all") {
      const current = growRows.filter(function (r) { return Number(r.year) === season; }).sort(function (a, b) { return Number(a.rain_total_mm) - Number(b.rain_total_mm); });
      if (current.length > 1) {
        const low = current[0], high = current[current.length - 1];
        const maxRain = Math.max.apply(null, current.map(function (r) { return Number(r.rain_total_mm); }));
        cards.push({
          chip: "Selected season · All farms · " + season,
          headline: "Growing-season rainfall ranged from " + fmt(low.rain_total_mm, 0) + " mm to " + fmt(high.rain_total_mm, 0) + " mm across farms in " + season + ".",
          figure: fmt(low.rain_total_mm, 0) + "–" + fmt(high.rain_total_mm, 0) + " mm", figureSub: "Complete April–November rainfall · " + current.length + " farms",
          chartHtml: miniBars(current.map(function (r) {
            return { label: r.farm_label, value: fmt(r.rain_total_mm, 1) + " mm", width: (Number(r.rain_total_mm) / maxRain) * 100, color: COLOURS.rainfall };
          })),
          observation: low.farm_label + " recorded " + fmt(low.rain_total_mm, 1) + " mm and " + high.farm_label + " " + fmt(high.rain_total_mm, 1) + " mm for the complete April–November growing season.",
          consideration: "Review vegetation development alongside rainfall for individual paddocks; rainfall alone does not explain vegetation patterns.",
          goto: "section-climate", gotoLabel: "Open Climate & landscape"
        });
      }
    } else {
      const cur = growRows.find(function (r) { return Number(r.year) === season; });
      const prevCandidates = growRows.filter(function (r) { return Number(r.year) < season; }).sort(function (a, b) { return Number(b.year) - Number(a.year); });
      const prev = prevCandidates[0];
      if (cur && prev) {
        const diff = Number(cur.rain_total_mm) - Number(prev.rain_total_mm);
        const maxRain = Math.max(Number(cur.rain_total_mm), Number(prev.rain_total_mm), 1);
        cards.push({
          chip: "Selected season vs previous complete season · " + cur.farm_label,
          headline: cur.farm_label + " growing-season rainfall was " + fmt(cur.rain_total_mm, 0) + " mm in " + season + ", " + (diff >= 0 ? "up from " : "down from ") + fmt(prev.rain_total_mm, 0) + " mm in " + prev.year + ".",
          figure: fmt(cur.rain_total_mm, 0) + " mm", figureSub: (diff >= 0 ? "+" : "") + fmt(diff, 0) + " mm vs " + prev.year + " · complete April–November totals",
          chartHtml: miniBars([
            { label: String(prev.year), value: fmt(prev.rain_total_mm, 1) + " mm", width: (Number(prev.rain_total_mm) / maxRain) * 100, color: COLOURS.rainfall },
            { label: String(season), value: fmt(cur.rain_total_mm, 1) + " mm", width: (Number(cur.rain_total_mm) / maxRain) * 100, color: COLOURS.rainfall }
          ]),
          observation: "Complete growing-season rainfall at " + cur.farm_label + " was " + fmt(prev.rain_total_mm, 1) + " mm in " + prev.year + " and " + fmt(cur.rain_total_mm, 1) + " mm in " + season + ".",
          consideration: "Review NDVI alongside rainfall for individual paddocks; rainfall alone does not explain vegetation patterns.",
          goto: "section-climate", gotoLabel: "Open Climate & landscape"
        });
      }
    }

    // Specific mapped soil property difference with sampling limitation.
    const soilRows = (P.environment.soil_field_context || []).filter(function (r) { return matchesFarm(r, farm); });
    const soilProps = [
      { label: "clay", key: "clay_pct_0_30", units: "%" },
      { label: "cation exchange capacity", key: "cec_meq_100g_0_30", units: "meq/100g" },
      { label: "organic carbon", key: "organic_carbon_pct_0_30", units: "%" },
      { label: "pH", key: "ph_cacl2_0_30", units: "pH" },
      { label: "bulk density", key: "bulk_density_g_cm3_0_30", units: "g/cm3" }
    ];
    let bestSoil = null;
    soilProps.forEach(function (sp) {
      const vals = soilRows.map(function (r) { return r[sp.key]; }).filter(function (v) { return v !== null && v !== undefined && isFinite(Number(v)); }).map(Number);
      if (!vals.length) return;
      const lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
      const rel = (hi - lo) / Math.max(Math.abs(lo), 1e-9);
      if (!bestSoil || rel > bestSoil.rel) {
        const perFarm = {};
        soilRows.forEach(function (r) {
          const v = r[sp.key];
          if (v === null || v === undefined || !isFinite(Number(v))) return;
          if (!perFarm[r.farm_slug]) perFarm[r.farm_slug] = { vals: [], label: r.farm_label };
          perFarm[r.farm_slug].vals.push(Number(v));
        });
        bestSoil = { sp: sp, vals: vals, lo: lo, hi: hi, rel: rel, perFarm: perFarm };
      }
    });
    if (bestSoil && soilRows.length && bestSoil.vals.length > 1 && bestSoil.hi > bestSoil.lo) {
      const sp = bestSoil.sp;
      const unitText = sp.units;
      const loTxt = fmt(bestSoil.lo, 2), hiTxt = fmt(bestSoil.hi, 2);
      const unitSuffix = unitText === "pH" ? "" : (unitText === "%" ? "%" : " " + unitText);
      let bars = [];
      if (farm === "all") {
        const farmKeys = Object.keys(bestSoil.perFarm).sort(function (a, b) { return String(bestSoil.perFarm[a].label).localeCompare(String(bestSoil.perFarm[b].label)); });
        const maxAvg = Math.max.apply(null, farmKeys.map(function (k) { const arr = bestSoil.perFarm[k].vals; return arr.reduce(function (a, b) { return a + b; }, 0) / arr.length; }));
        bars = farmKeys.map(function (k) {
          const arr = bestSoil.perFarm[k].vals;
          const avg = arr.reduce(function (a, b) { return a + b; }, 0) / arr.length;
          return { label: bestSoil.perFarm[k].label, value: fmt(avg, 2) + unitSuffix, width: (avg / Math.max(maxAvg, 1e-9)) * 100, color: COLOURS.deepNavy };
        });
      } else {
        const maxVal = Math.max.apply(null, bestSoil.vals);
        const fRows = soilRows.filter(function (r) { return r[sp.key] !== null && r[sp.key] !== undefined; }).sort(function (a, b) { return String(a.paddock_name).localeCompare(String(b.paddock_name)); });
        bars = fRows.map(function (r) {
          return { label: r.paddock_name, value: fmt(r[sp.key], 2) + unitSuffix, width: (Number(r[sp.key]) / Math.max(maxVal, 1e-9)) * 100, color: COLOURS.deepNavy };
        });
      }
      const farmPhrase = farm === "all" ? "across recorded paddocks" : "across " + farmLabel(farm) + " paddocks";
      cards.push({
        chip: "Mapped soil estimate · 0–30 cm · " + farmLabel(farm),
        headline: "Mapped topsoil " + sp.label + " ranged from " + loTxt + unitSuffix + " to " + hiTxt + unitSuffix + " " + farmPhrase + ".",
        figure: loTxt + "–" + hiTxt + unitSuffix, figureSub: "Mapped 0–30 cm estimates for " + soilRows.length + " paddocks",
        chartHtml: miniBars(bars),
        observation: "These mapped estimates show the range across " + soilRows.length + " paddocks in the selected scope. They are general guidance, not soil sample results.",
        consideration: "Check mapped differences against soil sampling before changing management.",
        goto: "section-climate", gotoLabel: "Open Climate & landscape"
      });
    }

    // Historical sowing window (preferred historical coverage card).
    const sowScopeRows = HIST.filter(function (r) { return matchesFarm(r, farm) && r.sowing_date && isCropRow(r); });
    if (sowScopeRows.length) {
      const byCrop = {};
      sowScopeRows.forEach(function (r) { (byCrop[r.crop_history] = byCrop[r.crop_history] || []).push(r); });
      const cropChoice = Object.keys(byCrop).sort(function (a, b) { return byCrop[b].length - byCrop[a].length || String(a).localeCompare(String(b)); })[0];
      const cropRows2 = byCrop[cropChoice];
      const doys = cropRows2.map(function (r) { return dayOfYear(r.sowing_date); }).filter(function (d) { return d !== null; }).sort(function (a, b) { return a - b; });
      if (doys.length) {
        const minD = doys[0], maxD = doys[doys.length - 1], q1 = quantile(doys, 0.25), q3 = quantile(doys, 0.75), med = quantile(doys, 0.5);
        const span = (q3 - q1) >= 3 && doys.length >= 4;
        const lowD = span ? q1 : minD, highD = span ? q3 : maxD;
        const years = uniq(cropRows2.map(function (r) { return r.year; })).sort(function (a, b) { return a - b; });
        const yearRange = years.length ? (years[0] === years[years.length - 1] ? String(years[0]) : years[0] + "–" + years[years.length - 1]) : "";
        cards.push({
          chip: "Historical coverage · all recorded seasons " + yearRange,
          headline: (span ? "Half of recorded " : "Recorded ") + cropChoice.toLowerCase() + " sowings fell between " + doyLabel(lowD) + " and " + doyLabel(highD) + ".",
          figure: doyLabel(lowD) + " – " + doyLabel(highD), figureSub: (span ? "Middle 50% of " : "Range of ") + cropRows2.length + " recorded paddock sowings · " + yearRange,
          chartHtml: miniBars([
            { label: "Earliest", value: doyLabel(minD), width: Math.max(2, (minD / 365) * 100), color: COLOURS.deepNavy },
            { label: "Middle", value: doyLabel(med), width: Math.max(2, (med / 365) * 100), color: cropColour(cropChoice) },
            { label: "Latest", value: doyLabel(maxD), width: Math.max(2, (maxD / 365) * 100), color: COLOURS.muted }
          ]),
          observation: "Across all recorded seasons in this scope, " + cropChoice + " sowings ranged from " + doyLabel(minD) + " to " + doyLabel(maxD) + " (" + cropRows2.length + " paddock records).",
          consideration: "Compare this historical range with planned sowing dates; it shows past records, not an optimal window.",
          goto: "section-history", gotoLabel: "Open sowing calendar"
        });
      }
    }
    return { feature: feature, cards: cards.slice(0, 4) };
  }
  function renderInsights() {
    const farm = state.farm;
    const season = Number(state.season);
    const built = buildInsights();
    $("insights-scope").textContent = "Showing " + farmLabel(farm) + " · " + season;
    const feature = built.feature;
    let html = '<article class="insight-feature" id="insight-feature"><span class="insight-scope-chip">' + esc(feature.chip) + "</span>" +
      "<h3>" + esc(feature.headline) + "</h3>" +
      '<div class="insight-top"><div class="insight-figure"><span class="figure-value">' + esc(feature.figure) + '</span><span class="figure-sub">' + esc(feature.figureSub) + "</span></div>" +
      '<div class="insight-small-chart">' + (feature.chartHtml || "") + "</div></div>" +
      "<p>" + esc(feature.observation) + "</p>" +
      '<div class="insight-consideration"><strong>Consider:</strong> ' + esc(feature.consideration) + "</div>" +
      '<button type="button" class="insight-link" data-goto="' + esc(feature.goto) + '">' + esc(feature.gotoLabel) + "</button></article>";
    if (built.cards.length) {
      html += '<div class="insight-grid">' + built.cards.map(insightCardHtml).join("") + "</div>";
    }
    $("insights-wrap").innerHTML = html;
    document.querySelectorAll("#insights-wrap [data-goto]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = btn.getAttribute("data-goto");
        if (target) openSection(target);
      });
    });
  }

  function renderAll() {
    renderOverview();
    renderHistory();
    renderVegetation();
    renderClimate();
    renderInsights();
  }

  function bindEvents() {
    document.querySelectorAll(".nav-button").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const target = btn.getAttribute("data-target");
        if (target) openSection(target);
      });
    });
    $("farm-select").addEventListener("change", function () {
      const v = $("farm-select").value || "all";
      state.farm = v;
      state.history.farm = v;
      state.ndvi.farm = v; state.ndvi.crop = null; state.ndvi.paddocks = ["", "", ""];
      state.hvvi.farm = v; state.hvvi.crop = null;
      state.climate.farm = v; state.climate.field = null;
      state.soil.farm = v; state.soil.paddock = null;
      renderAll();
    });
    $("season-select").addEventListener("change", function () {
      syncGlobalSeason($("season-select").value);
    });
    $("history-farm").addEventListener("change", function () { state.history.farm = $("history-farm").value || "all"; state.history.cropFilter = "all"; state.history.search = ""; renderHistory(); });
    $("history-year-from").addEventListener("change", function () {
      state.history.from = Number($("history-year-from").value);
      if (state.history.from > state.history.to) state.history.to = state.history.from;
      state.history.rangeSynced = false;
      renderHistory();
    });
    $("history-year-to").addEventListener("change", function () {
      state.history.to = Number($("history-year-to").value);
      if (state.history.to < state.history.from) state.history.from = state.history.to;
      state.history.rangeSynced = false;
      renderHistory();
    });
    $("history-area-mode").addEventListener("change", function () { state.history.areaMode = $("history-area-mode").value === "pct" ? "pct" : "ha"; renderHistory(); });
    $("rotation-reset").addEventListener("click", function () { state.history.hidden = {}; renderHistory(); });
    $("sowing-mode").addEventListener("change", function () { state.history.sowingMode = $("sowing-mode").value === "variety" ? "variety" : "crop"; renderHistory(); });
    $("history-search").addEventListener("input", function () { state.history.search = $("history-search").value || ""; renderHistory(); });
    $("history-search").addEventListener("change", function () { state.history.search = $("history-search").value || ""; renderHistory(); });
    $("history-crop-filter").addEventListener("change", function () { state.history.cropFilter = $("history-crop-filter").value || "all"; renderHistory(); });
    $("ndvi-farm").addEventListener("change", function () { state.ndvi.farm = $("ndvi-farm").value; state.ndvi.crop = null; state.ndvi.paddocks = ["", "", ""]; renderVegetation(); });
    $("ndvi-season").addEventListener("change", function () { state.ndvi.season = Number($("ndvi-season").value); state.ndvi.paddocks = ["", "", ""]; renderVegetation(); });
    $("ndvi-crop").addEventListener("change", function () { state.ndvi.crop = $("ndvi-crop").value || null; state.ndvi.paddocks = ["", "", ""]; renderVegetation(); });
    ["ndvi-paddock", "ndvi-paddock-2", "ndvi-paddock-3"].forEach(function (id, idx) {
      $(id).addEventListener("change", function () {
        state.ndvi.paddocks[idx] = $(id).value || "";
        if (idx === 0 && state.ndvi.paddocks[0]) {
          [1, 2].forEach(function (j) { if (state.ndvi.paddocks[j] === state.ndvi.paddocks[0]) state.ndvi.paddocks[j] = ""; });
        }
        renderVegetation();
      });
    });
    $("hvvi-farm").addEventListener("change", function () { state.hvvi.farm = $("hvvi-farm").value; state.hvvi.crop = null; renderVegetation(); });
    $("hvvi-season").addEventListener("change", function () { state.hvvi.season = Number($("hvvi-season").value); renderVegetation(); });
    $("hvvi-crop").addEventListener("change", function () { state.hvvi.crop = $("hvvi-crop").value || null; renderVegetation(); });
    $("hvvi-band").addEventListener("change", function () { state.hvvi.band = $("hvvi-band").value || "0-59"; renderVegetation(); });
    $("climate-farm").addEventListener("change", function () { state.climate.farm = $("climate-farm").value; state.climate.field = null; renderClimate(); });
    $("climate-season").addEventListener("change", function () { state.climate.season = Number($("climate-season").value); state.climate.field = null; renderClimate(); });
    $("climate-period").addEventListener("change", function () { state.climate.period = $("climate-period").value || "growing_season_apr_nov"; renderClimate(); });
    $("climate-ndvi-field").addEventListener("change", function () { state.climate.field = $("climate-ndvi-field").value || null; renderClimate(); });
    $("soil-property-select").addEventListener("change", function () { state.soil.property = $("soil-property-select").value; state.soil.paddock = null; renderSoil(); });
    $("soil-depth-farm").addEventListener("change", function () { state.soil.farm = $("soil-depth-farm").value; state.soil.paddock = null; renderSoil(); });
    $("soil-depth-paddock").addEventListener("change", function () { state.soil.paddock = $("soil-depth-paddock").value || null; renderSoil(); });
  }

  function init() {
    fillSelect("farm-select", farmOptions(), state.farm);
    fillSelect("season-select", yearOptions(), String(state.season));
    bindEvents();
    if (typeof window.addEventListener === "function") {
      window.addEventListener("resize", function () { resizeVisiblePlots(); });
    }
    setHiddenSections("section-overview");
    renderAll();
  }
  init();
})();
