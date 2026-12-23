"""Shared configuration for the one-field, one-season storyline figure.

Everything a reader might want to argue with lives here and nowhere else: the
palette, the crop-stage rules, the event thresholds, the callout budget and
which event carries each panel's accent.

See GUIDE.md for why each choice was made.
"""

from __future__ import annotations

import datetime as dt

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

BG = "#FBFAF7"
TEXT = "#2B2B2B"
GRID = "#E4E1DA"
SPINE = "#D8D4CC"
MUTED = "#6E6E6E"

ACCENT = "#D55E00"

NDVI_LINE = "#1F4E3D"
NDVI_RIBBON = "#9FB8AC"
RAIN_BAR = "#4B5D8A"
RAIN_CUMULATIVE = "#3A3A3A"
TEMP_BAND = "#D9B382"
TEMP_MEAN = "#4A4A4A"
HEAT_REF = "#B23A2E"
FROST_REF = "#6E8CA0"
GDD_LINE = "#7B5EA7"

# Crop-stage fills. Value alternates because under deuteranopia hue collapses
# onto one axis; adjacent dE2000: min 41.9 normal, 33.1 deuteranope.
PHASE_FILLS = (
    "#79A05A",  # vegetative
    "#8E3323",  # stem elongation and ear development
    "#2F6C9E",  # meiosis and anthesis
    "#E8C46A",  # grain filling
    "#4E3568",  # ripening to harvest
)

# ---------------------------------------------------------------------------
# Crop stages
# ---------------------------------------------------------------------------

PHASE_NAMES = (
    "Vegetative",
    "Stem elongation & ear development",
    "Meiosis & anthesis",
    "Grain filling",
    "Ripening to harvest",
)

PHASE_ZADOKS = ("GS10-29", "GS30-59", "GS45-69", "GS71-89", "GS90-99")

# Short forms for the ribbon itself.
PHASE_SHORT = ("Veg", "Stem elong.", "Meiosis", "Grain fill", "Ripening")

# Legend forms: full names except where they would make the panel-1 overlay too
# wide ("Stem elongation", "Ripening"). Keep in step with PHASE_ZADOKS.
PHASE_LEGEND = (
    "Vegetative",
    "Stem elongation",
    "Meiosis & anthesis",
    "Grain filling",
    "Ripening",
)

# Index of the phase block whose frost matters most.
MEIOSIS_BLOCK = 2

PHASE_RULES = {
    # GRDC GrowNote Barley West s4.1.3: physiological maturity is 40-50 days
    # after flowering. 45 is the midpoint.
    "anthesis_days_before_harvest": 45,
    # Hard dough (GS87) sits ~10-19 days before that maturity window closes.
    "ripening_days_after_anthesis": 31,
    # GS30 heuristic: first acquisition at least this far above the series
    # minimum whose successors keep rising.
    "takeoff_above_min": 0.10,
    # Canopy maximum plateau: acquisitions within this of the series maximum.
    "plateau_tolerance": 0.01,
}

PHASE_EDGES = (
    ("sowing", ("observed", "sowing"), "field_operations.sowing"),
    ("gs30", ("ndvi_takeoff",), "ndvi_inflection"),
    ("gs45", ("ndvi_plateau",), "ndvi_inflection"),
    ("anthesis", ("harvest_minus_days", "anthesis_days_before_harvest"),
     "grdc_maturity_window"),
    ("gs87", ("anthesis_plus_days", "ripening_days_after_anthesis"), "derived"),
    ("harvest", ("observed", "harvest"), "field_operations.harvest"),
)

INFERRED_SOURCES = {"ndvi_inflection", "derived", "grdc_maturity_window"}

# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------

EVENT_RULES = {
    "heavy_rain_mm": 15.0,
    "dry_spell_days": 14,
    "dry_spell_max_mm": 1.0,
    # A heavy fall that ends a dry spell is folded into the dry-spell story
    # rather than consuming a second callout.
    "dry_spell_breaker_days": 14,
    "heat_tmax_c": 30.0,
    "frost_tmin_c": 0.0,
    "ndvi_rise": 0.10,
    "ndvi_fall": -0.15,
}

# One event family per callout slot, in order. Severity only ranks within a
# family; it never makes a rain callout outrank the canopy peak.
PANEL_SELECTION = {
    1: ("ndvi_peak", "ndvi_fall"),
    2: ("dry_spell", "heavy_rain"),
    3: ("heat", "frost"),
}

# The single hue that may appear as a bold mark in each panel.
ACCENT_KIND = {1: "ndvi_peak", 2: "heavy_rain", 3: "heat"}

CALLOUTS_PER_PANEL = 2
CALLOUTS_TOTAL = 6

# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------

def label_colour(hex_colour: str) -> str:
    """Readable label colour for a filled swatch: cream on dark, charcoal on light."""
    red, green, blue = _hex_to_rgb(hex_colour)
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return TEXT if luminance > 0.45 else BG


def _hex_to_rgb(hex_colour: str) -> tuple[float, float, float]:
    value = hex_colour.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def fmt_day(value: dt.date) -> str:
    return f"{value.day} {value:%b}"


def fmt_range(start: dt.date, end: dt.date) -> str:
    if start == end:
        return fmt_day(start)
    if start.month == end.month:
        return f"{start.day}\u2013{end.day} {end:%b}"
    return f"{fmt_day(start)} \u2013 {fmt_day(end)}"


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------

TITLE = "Field-season weather and NDVI storyline"
TAGLINE = ("canopy, water, temperature and heat on one timeline \u00b7 "
           "dashed stage seams are inferred dates")
