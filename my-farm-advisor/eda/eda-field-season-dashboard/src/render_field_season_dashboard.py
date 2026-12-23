#!/usr/bin/env python3
"""Render the one-field, one-season storyline figure.

Four panels on one shared season axis: canopy NDVI with a Zadoks ribbon, daily
and cumulative rain, temperature extremes, and cumulative GDD. Notable events
are detected from the data and labelled from templates whose numbers are all
computed at render time, so a caption cannot disagree with the chart.

Inputs are read, never written:

* ``examples/<field>_<year>_ndvi_acquisitions.csv`` — per-acquisition NDVI from
  ``build_ndvi_acquisitions.py``;
* ``examples/field_metadata.csv`` and ``examples/field_operations.csv`` — the
  paddock identity and the grower's in-crop dates;
* ``<runtime>/growers/<grower>/farms/<farm>/derived/tables/weather_daily.csv``
  — daily SILO weather.

See GUIDE.md for the stage-dating model, the palette and the callout budget.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common as C  # noqa: E402

SKILL_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _rows(path: Path, **match: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if all(str(row.get(key, "")).strip() == str(value) for key, value in match.items()):
                rows.append(row)
    return rows


@dataclass
class FieldYear:
    field_id: str
    farm_slug: str
    paddock: str
    farm: str
    region: str
    year: int
    crop: str
    variety: str
    area_ha: float
    season_start: dt.date
    sowing: dt.date
    harvest: dt.date
    operations: list[dict[str, str]]


def load_field_year(skill_root: Path, field_id: str, year: str) -> FieldYear:
    meta = _rows(skill_root / "examples" / "field_metadata.csv",
                 field_id=field_id, year=year)
    if not meta:
        raise SystemExit(f"no field_metadata.csv row for {field_id}/{year}")
    meta = meta[0]
    operations = sorted(_rows(skill_root / "examples" / "field_operations.csv",
                              field_id=field_id, year=year),
                        key=lambda row: row["date"])
    by_name = {row["operation"]: row for row in operations}
    for required in ("sowing", "harvest"):
        if required not in by_name:
            raise SystemExit(f"field_operations.csv has no {required} row")
    return FieldYear(
        field_id=field_id,
        farm_slug=meta["farm_slug"],
        paddock=meta["paddock_name"],
        farm=meta["farm"],
        region=meta["region"],
        year=int(year),
        crop=meta["crop"],
        variety=meta["variety"],
        area_ha=float(meta["area_ha"]),
        season_start=dt.date.fromisoformat(meta["season_start"]),
        sowing=dt.date.fromisoformat(by_name["sowing"]["date"]),
        harvest=dt.date.fromisoformat(by_name["harvest"]["date"]),
        operations=operations,
    )


def load_ndvi(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    frame["date"] = pd.to_datetime(frame["scene_date"]).dt.date
    for column in ("ndvi_median", "ndvi_p10", "ndvi_p90"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["ndvi_median"]).sort_values("date")
    if frame.empty:
        raise SystemExit(f"no usable NDVI rows in {path}")
    return frame.reset_index(drop=True)


def load_weather(runtime_root: Path, farm_slug: str, grower_slug: str,
                 start: dt.date, end: dt.date) -> pd.DataFrame:
    path = (runtime_root / "growers" / grower_slug / "farms" / farm_slug
            / "derived" / "tables" / "weather_daily.csv")
    if not path.exists():
        raise SystemExit(f"no daily weather at {path}")
    frame = pd.read_csv(path, parse_dates=["date"])
    frame["date"] = frame["date"].dt.date
    frame = frame[(frame["date"] >= start) & (frame["date"] <= end)].copy()
    if frame.empty:
        raise SystemExit(f"no weather rows between {start} and {end}")
    return frame.sort_values("date").reset_index(drop=True)


def resolve_runtime_root(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    shared = os.environ.get("DATA_PIPELINE_DATA_ROOT", "").strip()
    if not shared:
        raise SystemExit(
            "DATA_PIPELINE_DATA_ROOT is not set; pass --data-root or export it"
        )
    return (Path(shared).expanduser() / "data-pipeline").resolve()


# ---------------------------------------------------------------------------
# Crop stages
# ---------------------------------------------------------------------------

@dataclass
class PhaseEdge:
    key: str
    date: dt.date
    source: str

    @property
    def inferred(self) -> bool:
        return self.source in C.INFERRED_SOURCES


def _ndvi_takeoff(ndvi: pd.DataFrame) -> dt.date:
    values = ndvi["ndvi_median"].to_numpy()
    threshold = float(values.min()) + C.PHASE_RULES["takeoff_above_min"]
    for index in range(len(values) - 2):
        if values[index] >= threshold and values[index + 1] > values[index] \
                and values[index + 2] > values[index + 1]:
            return ndvi["date"].iloc[index]
    return ndvi["date"].iloc[int(np.argmax(values))]


def _ndvi_plateau(ndvi: pd.DataFrame) -> dt.date:
    values = ndvi["ndvi_median"].to_numpy()
    tolerance = C.PHASE_RULES["plateau_tolerance"]
    return ndvi["date"].iloc[int(np.flatnonzero(values >= values.max() - tolerance)[0])]


def resolve_phases(field: FieldYear, ndvi: pd.DataFrame) -> list[PhaseEdge]:
    anthesis = field.harvest - dt.timedelta(
        days=C.PHASE_RULES["anthesis_days_before_harvest"])
    edges: list[PhaseEdge] = []
    for key, rule, source in C.PHASE_EDGES:
        if rule[0] == "observed":
            matches = [row for row in field.operations if row["operation"] == rule[1]]
            if not matches:
                raise SystemExit(f"phase edge {key} needs a {rule[1]} operation")
            value = dt.date.fromisoformat(matches[0]["date"])
        elif rule[0] == "ndvi_takeoff":
            value = _ndvi_takeoff(ndvi)
        elif rule[0] == "ndvi_plateau":
            value = _ndvi_plateau(ndvi)
        elif rule[0] == "harvest_minus_days":
            value = field.harvest - dt.timedelta(days=C.PHASE_RULES[rule[1]])
        elif rule[0] == "anthesis_plus_days":
            value = anthesis + dt.timedelta(days=C.PHASE_RULES[rule[1]])
        else:
            raise SystemExit(f"unknown phase rule {rule}")
        edges.append(PhaseEdge(key=key, date=value, source=source))

    dates = [edge.date for edge in edges]
    if dates != sorted(dates) or len(set(dates)) != len(dates):
        raise SystemExit(f"phase edges are not monotonic: {dates}")
    return edges


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

@dataclass
class Event:
    panel: int
    kind: str
    date: dt.date
    score: float
    payload: dict[str, object]


def _runs(mask: list[bool]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, flag in enumerate(mask):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start, index - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask) - 1))
    return runs


def detect_events(field: FieldYear, weather: pd.DataFrame,
                  ndvi: pd.DataFrame, edges: list[PhaseEdge]) -> list[Event]:
    rules = C.EVENT_RULES
    dates = list(weather["date"])
    rain = weather["rain_mm"].to_numpy(dtype=float)
    tmax = weather["tmax_c"].to_numpy(dtype=float)
    tmin = weather["tmin_c"].to_numpy(dtype=float)

    # -- rain: heavy falls and dry spells, over the whole season -----------
    heavy: list[Event] = [
        Event(panel=2, kind="heavy_rain", date=date, score=float(depth),
              payload={"mm": float(depth)})
        for date, depth in zip(dates, rain)
        if field.season_start <= date <= field.harvest
        and depth >= rules["heavy_rain_mm"]
    ]

    dry: list[Event] = []
    for start, stop in _runs([value < rules["dry_spell_max_mm"] for value in rain]):
        start_date, stop_date = dates[start], dates[stop]
        days = (stop_date - start_date).days + 1
        if days < rules["dry_spell_days"] or stop_date > field.harvest:
            continue
        dry.append(Event(
            panel=2, kind="dry_spell", date=start_date, score=float(days),
            payload={"start": start_date, "end": stop_date, "days": days,
                     "mm": float(rain[start:stop + 1].sum())},
        ))

    # A heavy fall that breaks a dry spell is part of that story, not a rival
    # callout. Fold it in, then keep only unclaimed heavy falls.
    for spell in dry:
        limit = spell.payload["end"] + dt.timedelta(days=rules["dry_spell_breaker_days"])
        breakers = [event for event in heavy
                    if spell.payload["end"] < event.date <= limit]
        if breakers:
            breaker = min(breakers, key=lambda event: event.date)
            spell.payload["breaker_date"] = breaker.date
            spell.payload["breaker_mm"] = breaker.payload["mm"]
            heavy.remove(breaker)

    # -- heat: hottest day in crop ----------------------------------------
    if crop_heat := [(date, value) for date, value in zip(dates, tmax)
                     if field.sowing <= date <= field.harvest
                     and value >= rules["heat_tmax_c"]]:
        hot_date, hot_value = max(crop_heat, key=lambda pair: pair[1])
        heat = [Event(panel=3, kind="heat", date=hot_date, score=float(hot_value),
                      payload={"c": float(hot_value)})]
    else:
        heat = []

    # -- frost: the meiosis block is what matters; the coldest night is a
    #    label, not a callout ----------------------------------------------
    frosts = [(date, value) for date, value in zip(dates, tmin)
              if field.sowing <= date <= field.harvest
              and value <= rules["frost_tmin_c"]]
    frost: list[Event] = []
    if frosts:
        block_start = edges[C.MEIOSIS_BLOCK].date
        block_stop = edges[C.MEIOSIS_BLOCK + 1].date
        for date, value in frosts:
            if block_start <= date < block_stop:
                frost.append(Event(panel=3, kind="frost", date=date,
                                   score=abs(float(value)) + 10.0,
                                   payload={"c": float(value), "in_meiosis": True}))

    # -- NDVI landmarks and steps -----------------------------------------
    peak_edge = next(edge for edge in edges if edge.key == "gs45")
    peak_value = float(ndvi.loc[ndvi["date"] == peak_edge.date, "ndvi_median"].iloc[0])
    ndvi_events = [Event(panel=1, kind="ndvi_peak", date=peak_edge.date,
                         score=peak_value, payload={"value": peak_value})]

    previous = None
    for _, row in ndvi.iterrows():
        if previous is not None:
            delta = float(row["ndvi_median"]) - float(previous["ndvi_median"])
            step = {"from": previous["date"], "from_value": float(previous["ndvi_median"]),
                    "to_value": float(row["ndvi_median"]), "delta": delta}
            if delta >= rules["ndvi_rise"]:
                ndvi_events.append(Event(panel=1, kind="ndvi_rise", date=row["date"],
                                         score=delta, payload=step))
            elif delta <= rules["ndvi_fall"]:
                ndvi_events.append(Event(panel=1, kind="ndvi_fall", date=row["date"],
                                         score=abs(delta), payload=step))
        previous = row

    return dry + heavy + heat + frost + ndvi_events


def select_callouts(events: list[Event]) -> dict[int, list[Event]]:
    """One event family per slot, severity only ranking within a family."""
    selected: dict[int, list[Event]] = {}
    for panel, kinds in C.PANEL_SELECTION.items():
        chosen: list[Event] = []
        for kind in kinds:
            family = sorted((event for event in events
                             if event.panel == panel and event.kind == kind),
                            key=lambda event: event.score, reverse=True)
            if family:
                chosen.append(family[0])
        selected[panel] = chosen[:C.CALLOUTS_PER_PANEL]

    total = sum(len(value) for value in selected.values())
    if total > C.CALLOUTS_TOTAL:
        raise SystemExit(f"callout budget exceeded: {total} > {C.CALLOUTS_TOTAL}")
    return selected


# ---------------------------------------------------------------------------
# Season
# ---------------------------------------------------------------------------

@dataclass
class Season:
    field: FieldYear
    weather: pd.DataFrame
    ndvi: pd.DataFrame
    edges: list[PhaseEdge]
    events: list[Event]
    callouts: dict[int, list[Event]]
    rain_cumulative: np.ndarray
    gdd_window: pd.DataFrame
    gdd_cumulative: np.ndarray

    @property
    def anthesis(self) -> dt.date:
        return next(edge.date for edge in self.edges if edge.key == "anthesis")

    @property
    def gdd_total(self) -> float:
        return float(self.gdd_cumulative[-1])

    def phase_for(self, date: dt.date) -> str:
        for index, edge in enumerate(self.edges[1:]):
            if date < edge.date:
                return C.PHASE_NAMES[index]
        return C.PHASE_NAMES[-1]


def build_season(field: FieldYear, weather: pd.DataFrame,
                 ndvi: pd.DataFrame) -> Season:
    edges = resolve_phases(field, ndvi)
    events = detect_events(field, weather, ndvi, edges)
    gdd_window = weather[weather["date"] >= field.sowing]
    return Season(
        field=field,
        weather=weather,
        ndvi=ndvi,
        edges=edges,
        events=events,
        callouts=select_callouts(events),
        rain_cumulative=weather[weather["date"] >= field.season_start]["rain_mm"]
        .cumsum().to_numpy(),
        gdd_window=gdd_window,
        gdd_cumulative=gdd_window["gdd_base_0"].cumsum().to_numpy(),
    )


# ---------------------------------------------------------------------------
# Captions
# ---------------------------------------------------------------------------

def caption(event: Event, season: Season) -> str:
    payload = event.payload
    if event.kind == "heavy_rain":
        return f"{C.fmt_day(event.date)}: {payload['mm']:.0f} mm\nlargest in-crop fall"
    if event.kind == "dry_spell":
        text = (f"{C.fmt_range(payload['start'], payload['end'])}: "
                f"{payload['days']} days, {payload['mm']:.1f} mm")
        if "breaker_date" in payload:
            text += f"\nbroken by {C.fmt_day(payload['breaker_date'])}, {payload['breaker_mm']:.0f} mm"
        return text
    if event.kind == "heat":
        return (f"{C.fmt_day(event.date)}: {payload['c']:.1f} \u00b0C\n"
                f"in {season.phase_for(event.date).lower()}")
    if event.kind == "frost":
        return (f"{C.fmt_day(event.date)}: {payload['c']:.1f} \u00b0C\n"
                f"at the start of the meiosis/anthesis block")
    if event.kind == "ndvi_peak":
        rise = max((other for other in season.events
                    if other.kind == "ndvi_rise" and other.date <= event.date),
                   key=lambda other: other.payload["delta"], default=None)
        text = f"{C.fmt_day(event.date)}: peak {payload['value']:.2f}"
        if rise is not None:
            # Name the step's own interval: it is the largest single rise, not
            # the climb into the peak date (the peak is a plateau, not a spike).
            text += (f"\nlargest rise +{rise.payload['delta']:.2f}, "
                     f"{C.fmt_range(rise.payload['from'], rise.date)}")
        return text
    if event.kind == "ndvi_fall":
        return (f"{C.fmt_day(payload['from'])} \u2192 {C.fmt_day(event.date)}\n"
                f"{payload['delta']:.2f} in {(event.date - payload['from']).days} days")
    raise SystemExit(f"no caption for {event.kind}")


def header_lines(season: Season) -> list[str]:
    field = season.field

    dry = max((event for event in season.events if event.kind == "dry_spell"),
              key=lambda event: event.payload["days"], default=None)
    rain_to_sow = float(season.weather[
        (season.weather["date"] >= field.season_start)
        & (season.weather["date"] <= field.sowing)]["rain_mm"].sum())
    first = f"Sowing {C.fmt_day(field.sowing)} into {rain_to_sow:.0f} mm of season rain."
    if dry is not None and "breaker_date" in dry.payload:
        first = (f"A {dry.payload['days']}-day dry spell; the break came "
                 f"{C.fmt_day(dry.payload['breaker_date'])} "
                 f"({dry.payload['breaker_mm']:.0f} mm), and sowing followed on "
                 f"{C.fmt_day(field.sowing)} into {rain_to_sow:.0f} mm of season rain.")

    takeoff = next(edge for edge in season.edges if edge.key == "gs30")
    takeoff_value = float(season.ndvi.loc[
        season.ndvi["date"] == takeoff.date, "ndvi_median"].iloc[0])
    peak = next(event for event in season.events if event.kind == "ndvi_peak")
    second = (f"Canopy only {takeoff_value:.2f} on {C.fmt_day(takeoff.date)} \u2014 "
              f"{(takeoff.date - field.sowing).days} days after sowing \u2014 then peaked "
              f"{C.fmt_day(peak.date)} at {peak.payload['value']:.2f}")
    frost = next((event for event in season.events
                  if event.kind == "frost" and event.payload["in_meiosis"]), None)
    if frost is not None:
        second += (f"; {frost.payload['c']:.1f} \u00b0C on {C.fmt_day(frost.date)} "
                   f"fell at the start of the meiosis/anthesis block.")
    else:
        second += "."

    heat = next((event for event in season.events if event.kind == "heat"), None)
    rain_total = float(season.rain_cumulative[-1])
    third = (f"{rain_total:.0f} mm of season rain and "
             f"{season.gdd_total:,.0f} \u00b0C\u00b7d to harvest on "
             f"{C.fmt_day(field.harvest)}")
    if heat is not None:
        third += f"; grain fill took {heat.payload['c']:.1f} \u00b0C on {C.fmt_day(heat.date)}."
    else:
        third += "."
    return [first, second, third]


# ---------------------------------------------------------------------------
# Drawing
# ---------------------------------------------------------------------------

RIB_BAND = 0.085
FIGSIZE = (13.0, 15.2)
DPI = 170
PANEL_TITLES = (
    "1  Canopy  \u00b7  mean NDVI per acquisition, with crop development",
    "2  Water  \u00b7  daily rain and the season total",
    "3  Temperature  \u00b7  extremes, mean and stress thresholds",
    "4  Heat  \u00b7  cumulative growing degree days from sowing",
)


def _style_axis(ax, season: Season) -> None:
    ax.set_facecolor(C.BG)
    ax.grid(axis="y", color=C.GRID, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(C.SPINE)
        ax.spines[side].set_linewidth(0.9)
    ax.tick_params(colors=C.MUTED, labelsize=9, length=3, width=0.8)
    for label in ax.get_yticklabels():
        label.set_color(C.TEXT)
    ax.set_xlim(season.field.season_start, season.field.harvest)
    # Give every panel its own month labels, so a reader zoomed into any one
    # panel still knows where they are on the season timeline.
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.xaxis.set_minor_locator(mdates.MonthLocator(bymonthday=15))
    ax.tick_params(axis="x", which="major", length=0, pad=6, labelsize=8.8)
    ax.tick_params(axis="x", which="minor", length=3)
    for operation in ("sowing", "harvest"):
        date = next(dt.date.fromisoformat(row["date"]) for row in season.field.operations
                    if row["operation"] == operation)
        ax.axvline(date, color=C.MUTED, linewidth=0.9, alpha=0.42,
                   linestyle=(0, (1, 2)), zorder=0)


def _callout(ax, x: dt.date, y: float, text: str, accent: bool,
             dx_days: float, dy: float, ha: str | None = None,
             text_date: dt.date | None = None) -> None:
    ax.annotate(
        text,
        xy=(x, y),
        xytext=(text_date or (x + dt.timedelta(days=dx_days)), y + dy),
        ha=ha or ("left" if dx_days >= 0 else "right"),
        va="bottom" if dy >= 0 else "top",
        fontsize=8.7,
        color=C.TEXT,
        linespacing=1.3,
        zorder=9,
        annotation_clip=False,
        bbox=dict(boxstyle="round,pad=0.38", facecolor=C.BG,
                  edgecolor=C.ACCENT if accent else C.SPINE,
                  linewidth=1.25 if accent else 0.8, alpha=0.97),
        arrowprops=dict(arrowstyle="-", color=C.ACCENT if accent else C.MUTED,
                        linewidth=1.05 if accent else 0.8, shrinkA=2, shrinkB=3),
    )


def _panel1(ax, season: Season) -> None:
    ndvi = season.ndvi
    dates = [mdates.date2num(value) for value in ndvi["date"]]
    ax.fill_between(dates, ndvi["ndvi_p10"], ndvi["ndvi_p90"],
                    color=C.NDVI_RIBBON, alpha=0.35, linewidth=0, zorder=2)
    ax.plot(dates, ndvi["ndvi_median"], color=C.NDVI_LINE, linewidth=1.9, zorder=3)
    ax.plot(dates, ndvi["ndvi_median"], "o", color=C.NDVI_LINE, markersize=4.6,
            markeredgecolor=C.BG, markeredgewidth=0.9, zorder=4)

    ax.set_ylim(0.0, 0.80)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6])
    ax.set_ylabel("NDVI", fontsize=10, color=C.TEXT, labelpad=6)

    # Crop-stage ribbon, inside the axes at the base, below every observation.
    for index in range(len(season.edges) - 1):
        start, stop = season.edges[index].date, season.edges[index + 1].date
        fill = C.PHASE_FILLS[index]
        ax.axvspan(start, stop, ymin=0.0, ymax=RIB_BAND, color=fill, linewidth=0, zorder=5)
        ax.axvline(start, ymin=0.0, ymax=RIB_BAND, color=C.BG, linewidth=1.6, zorder=6)
        if season.edges[index].inferred:
            ax.axvline(start, ymin=0.0, ymax=RIB_BAND, color=C.TEXT, linewidth=0.8,
                       alpha=0.45, linestyle=(0, (2, 2)), zorder=7)
        middle = start + (stop - start) / 2
        ax.text(middle, RIB_BAND / 2, C.PHASE_SHORT[index],
                transform=ax.get_xaxis_transform(), ha="center", va="center",
                fontsize=7.4, color=C.label_colour(fill), zorder=8)

    # The pre-canopy period is genuinely flat; say why, quietly.
    takeoff = next(edge for edge in season.edges if edge.key == "gs30")
    before = ndvi[ndvi["date"] < takeoff.date].iloc[-1]
    ax.annotate(
        f"{C.fmt_day(before['date'])}: {before['ndvi_median']:.2f}\n"
        f"{(before['date'] - season.field.sowing).days} days after sowing",
        xy=(mdates.date2num(before["date"]), before["ndvi_median"]),
        xytext=(-9, 15), textcoords="offset points", ha="right", va="bottom",
        fontsize=8.2, color=C.MUTED, linespacing=1.25,
        arrowprops=dict(arrowstyle="-", color=C.MUTED, linewidth=0.7,
                        shrinkA=1, shrinkB=2),
    )

    for event in season.callouts.get(1, []):
        accent = event.kind == C.ACCENT_KIND.get(1)
        if event.kind == "ndvi_peak":
            _callout(ax, event.date, float(event.payload["value"]),
                     caption(event, season), accent=accent, dx_days=-48, dy=0.075)
        else:
            _callout(ax, event.date, float(event.payload["to_value"]),
                     caption(event, season), accent=accent, dx_days=-42, dy=-0.19)

    # Full stage legend overlaid in the empty top-left corner. The canopy there
    # is ~0.11 and the ribbon sits on the base, so no observation is hidden; the
    # translucent backing keeps the grid readable through it.
    handles = [Patch(facecolor=C.PHASE_FILLS[index], edgecolor="none",
                     label=f"{C.PHASE_ZADOKS[index]}  {name}")
               for index, name in enumerate(C.PHASE_LEGEND)]
    legend = ax.legend(handles=handles, loc="upper left",
                       bbox_to_anchor=(0.008, 0.992), borderaxespad=0.0,
                       frameon=True, framealpha=0.92, facecolor=C.BG,
                       edgecolor=C.SPINE, fontsize=7.6, handlelength=1.1,
                       handleheight=1.0, borderpad=0.5, labelspacing=0.32,
                       handletextpad=0.5)
    legend.set_zorder(12)
    legend.get_frame().set_linewidth(0.7)
    for text in legend.get_texts():
        text.set_color(C.TEXT)

    ax.set_title(PANEL_TITLES[0], loc="left", fontsize=12, fontweight="bold",
                 color=C.TEXT, pad=8)


def _panel2(ax, season: Season) -> None:
    weather = season.weather
    dates = [mdates.date2num(value) for value in weather["date"]]
    ax.bar(dates, weather["rain_mm"], width=0.92, color=C.RAIN_BAR, linewidth=0, zorder=3)
    ax.set_ylim(0, 44)
    ax.set_ylabel("Daily rain (mm)", fontsize=10, color=C.TEXT, labelpad=6)

    twin = ax.twinx()
    twin.plot(dates, season.rain_cumulative, color=C.RAIN_CUMULATIVE,
              linewidth=1.5, zorder=4)
    twin.set_ylim(0, 300)
    twin.set_ylabel("Cumulative rain (mm)", fontsize=9.5, color=C.MUTED, labelpad=8)
    twin.tick_params(colors=C.MUTED, labelsize=9, length=3, width=0.8)
    for side in ("top", "left"):
        twin.spines[side].set_visible(False)
    twin.spines["right"].set_color(C.SPINE)
    twin.spines["right"].set_linewidth(0.9)

    total = float(season.rain_cumulative[-1])
    twin.annotate(f"{total:.0f} mm", xy=(dates[-1], total), xytext=(-4, 7),
                  textcoords="offset points", ha="right", va="bottom",
                  fontsize=9, color=C.TEXT)

    for event in season.callouts.get(2, []):
        accent = event.kind == C.ACCENT_KIND.get(2)
        if event.kind == "dry_spell":
            start, end = event.payload["start"], event.payload["end"]
            # Anchor the label at the end of the rainless stretch: it sits
            # immediately before the break the caption names.
            _callout(ax, end, 1.4, caption(event, season), accent=accent,
                     dx_days=0, dy=30,
                     text_date=season.field.season_start + dt.timedelta(days=3))
        else:
            _callout(ax, event.date, float(event.payload["mm"]),
                     caption(event, season), accent=accent, dx_days=-32, dy=7)

    ax.set_title(PANEL_TITLES[1], loc="left", fontsize=12, fontweight="bold",
                 color=C.TEXT, pad=8)


def _panel3(ax, season: Season) -> None:
    weather = season.weather
    dates = [mdates.date2num(value) for value in weather["date"]]
    ax.fill_between(dates, weather["tmin_c"], weather["tmax_c"],
                    color=C.TEMP_BAND, alpha=0.45, linewidth=0, zorder=2)
    ax.plot(dates, weather["tavg_c"], color=C.TEMP_MEAN, linewidth=1.2, zorder=3)

    lower = float(weather["tmin_c"].min())
    upper = float(weather["tmax_c"].max())
    ax.set_ylim(lower - 9.0, upper + 13.0)
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    ax.set_ylabel("Temperature (\u00b0C)", fontsize=10, color=C.TEXT, labelpad=6)

    ax.axhline(C.EVENT_RULES["heat_tmax_c"], color=C.HEAT_REF, linewidth=1.1,
               linestyle=(0, (4, 2)), zorder=4)
    ax.text(season.field.season_start, C.EVENT_RULES["heat_tmax_c"] + 0.7,
            "30 \u00b0C heat stress", fontsize=8.4, color=C.HEAT_REF, va="bottom")
    ax.axhline(C.EVENT_RULES["frost_tmin_c"], color=C.FROST_REF, linewidth=1.0,
               linestyle=(0, (1, 2)), zorder=4)
    ax.text(season.field.season_start, C.EVENT_RULES["frost_tmin_c"] - 0.9,
            "0 \u00b0C frost", fontsize=8.4, color=C.FROST_REF, va="top")

    coldest_date, coldest = min(zip(weather["date"], weather["tmin_c"]),
                                key=lambda pair: pair[1])
    ax.annotate(f"{C.fmt_day(coldest_date)}  {coldest:.1f} \u00b0C",
                xy=(mdates.date2num(coldest_date), coldest), xytext=(7, -13),
                textcoords="offset points", ha="left", va="top",
                fontsize=8.2, color=C.MUTED,
                arrowprops=dict(arrowstyle="-", color=C.MUTED, linewidth=0.7,
                                shrinkA=1, shrinkB=2))

    for event in season.callouts.get(3, []):
        accent = event.kind == C.ACCENT_KIND.get(3)
        value = float(event.payload["c"])
        if event.kind == "heat":
            _callout(ax, event.date, value, caption(event, season),
                     accent=accent, dx_days=-30, dy=2.5)
        else:
            _callout(ax, event.date, value, caption(event, season),
                     accent=accent, dx_days=-4, dy=-4.5)

    ax.set_title(PANEL_TITLES[2], loc="left", fontsize=12, fontweight="bold",
                 color=C.TEXT, pad=8)


def _panel4(ax, season: Season) -> None:
    field = season.field
    dates = [mdates.date2num(value) for value in season.gdd_window["date"]]
    ax.fill_between(dates, 0, season.gdd_cumulative, color=C.GDD_LINE,
                    alpha=0.13, linewidth=0)
    ax.plot(dates, season.gdd_cumulative, color=C.GDD_LINE, linewidth=2.0, zorder=4)
    ax.set_ylim(0, season.gdd_total * 1.16)
    ax.set_ylabel("Cumulative GDD (\u00b0C\u00b7d, base 0)", fontsize=10,
                  color=C.TEXT, labelpad=6)

    ax.plot([dates[-1]], [season.gdd_total], "o", color=C.GDD_LINE, markersize=5,
            markeredgecolor=C.BG, markeredgewidth=1.0, zorder=5)
    ax.annotate(f"{season.gdd_total:,.0f} \u00b0C\u00b7d at harvest\n{C.fmt_day(field.harvest)}",
                xy=(dates[-1], season.gdd_total), xytext=(-10, 10),
                textcoords="offset points", ha="right", va="bottom",
                fontsize=9, color=C.TEXT, linespacing=1.3,
                bbox=dict(boxstyle="round,pad=0.32", facecolor=C.BG,
                          edgecolor=C.GDD_LINE, linewidth=0.9, alpha=0.97))

    ax.set_title(PANEL_TITLES[3], loc="left", fontsize=12, fontweight="bold",
                 color=C.TEXT, pad=8)
    ax.set_xlabel(f"{field.year} season  \u00b7  {C.fmt_day(field.season_start)} to harvest, "
                  f"{C.fmt_day(field.harvest)}  \u00b7  dotted rules mark sowing "
                  f"({C.fmt_day(field.sowing)}) and harvest",
                  fontsize=9.5, color=C.MUTED, labelpad=8)


def _header(fig, season: Season) -> None:
    field = season.field
    fig.text(0.062, 0.972, C.TITLE, fontsize=21, fontweight="bold", color=C.TEXT)
    identity = (f"{field.paddock}  \u00b7  {field.farm}  \u00b7  {field.region}  \u00b7  "
                f"{field.year}  \u00b7  {field.crop} ({field.variety})  \u00b7  "
                f"{field.area_ha:.2f} ha")
    fig.text(0.062, 0.947, identity, fontsize=12.5, color=C.TEXT)
    fig.text(0.062, 0.930, C.TAGLINE, fontsize=9.2, color=C.MUTED, style="italic")

    y = 0.909
    for line in header_lines(season):
        fig.text(0.062, y, line, fontsize=10.5, color=C.TEXT)
        y -= 0.0195

    # The stage legend lives inside panel 1 (see _panel1), not in the header.



def render(season: Season, out_path: Path) -> Path:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "figure.facecolor": C.BG,
        "savefig.facecolor": C.BG,
    })
    fig = plt.figure(figsize=FIGSIZE, dpi=DPI)
    grid = fig.add_gridspec(4, 1, height_ratios=[3.4, 2.1, 2.1, 2.1],
                            left=0.075, right=0.900, top=0.840, bottom=0.062,
                            hspace=0.30)
    axes = [fig.add_subplot(grid[index]) for index in range(4)]
    for ax in axes:
        _style_axis(ax, season)

    _panel1(axes[0], season)
    _panel2(axes[1], season)
    _panel3(axes[2], season)
    _panel4(axes[3], season)
    _header(fig, season)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=DPI, facecolor=C.BG)
    plt.close(fig)
    return out_path


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--field-id", default="1153763")
    parser.add_argument("--year", default="2025")
    parser.add_argument("--farm-slug", default=None)
    parser.add_argument("--grower-slug", default="au-grain-grower")
    parser.add_argument("--data-root", default=None)
    parser.add_argument("--ndvi-csv", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    runtime_root = resolve_runtime_root(args.data_root)
    field = load_field_year(SKILL_ROOT, args.field_id, args.year)
    ndvi_path = Path(args.ndvi_csv) if args.ndvi_csv else (
        SKILL_ROOT / "examples" / f"t5_tullokan_{args.year}_ndvi_acquisitions.csv")
    ndvi = load_ndvi(ndvi_path)
    weather = load_weather(runtime_root, args.farm_slug or field.farm_slug,
                           args.grower_slug, field.season_start, field.harvest)
    season = build_season(field, weather, ndvi)

    out_path = Path(args.out) if args.out else (
        SKILL_ROOT / "examples" / "output" / "fig01_field_season_dashboard.png")
    render(season, out_path)

    print(f"{len(season.ndvi)} acquisitions \u00b7 {len(weather)} weather days "
          f"\u00b7 {sum(len(value) for value in season.callouts.values())} callouts")
    for edge in season.edges:
        print(f"  {edge.key:9s} {edge.date}  "
              f"{'inferred' if edge.inferred else 'observed':8s} {edge.source}")
    for panel, events in sorted(season.callouts.items()):
        for event in events:
            print(f"  panel {panel}  {event.kind:11s} {event.date}")
    print(f"-> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
