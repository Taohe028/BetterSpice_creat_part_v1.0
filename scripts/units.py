#!/usr/bin/env python3
"""Small, dependency-free quantity parser for eeworld / datasheet values.

Examples:
    python units.py "14mΩ" "110mV" "-55°C ~ 125°C" "1.2 A²s"

It converts common engineering notation to SI values.  It is intentionally
strict: unknown units are an error rather than silently dropped.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

_NUM = r"[+\-−]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-]?\d+)?"
_QTY_RE = re.compile(rf"^\s*({_NUM})\s*(.*?)\s*$")
_RANGE_SEPS = ("~", "～", " to ", " TO ", "..", "至")

# Normalised suffix (after _norm_unit) -> (SI multiplier, canonical unit).
_ALIASES: dict[str, tuple[float, str]] = {}


def _add(unit: str, factor: float, canonical: str) -> None:
    _ALIASES[unit] = (factor, canonical)


for _u in ("V", "v", "VAC", "VDC"):
    _add(_u, 1.0, "V")
for _u in ("mV", "mv"):
    _add(_u, 1e-3, "V")
for _u in ("kV", "kv"):
    _add(_u, 1e3, "V")
for _u in ("A", "a", "AAC", "ADC"):
    _add(_u, 1.0, "A")
for _u in ("mA", "ma"):
    _add(_u, 1e-3, "A")
for _u in ("uA", "µA", "μA"):
    _add(_u, 1e-6, "A")
for _u in ("Ohm", "ohm", "Ω"):
    _add(_u, 1.0, "Ohm")
for _u in ("mOhm", "mohm", "mΩ"):
    _add(_u, 1e-3, "Ohm")
for _u in ("kOhm", "kohm", "kΩ"):
    _add(_u, 1e3, "Ohm")
for _u in ("MOhm", "Mohm", "MΩ"):
    _add(_u, 1e6, "Ohm")
for _u in ("W", "w"):
    _add(_u, 1.0, "W")
for _u in ("mW", "mw"):
    _add(_u, 1e-3, "W")
for _u in ("kW", "kw"):
    _add(_u, 1e3, "W")
for _u in ("J", "j"):
    _add(_u, 1.0, "J")
for _u in ("mJ", "mj"):
    _add(_u, 1e-3, "J")
for _u in ("F", "f"):
    _add(_u, 1.0, "F")
for _u in ("mF", "mF", "mf"):
    _add(_u, 1e-3, "F")
for _u in ("uF", "µF", "μF", "uf"):
    _add(_u, 1e-6, "F")
for _u in ("nF", "nf"):
    _add(_u, 1e-9, "F")
for _u in ("pF", "pf"):
    _add(_u, 1e-12, "F")
for _u in ("H", "h"):
    _add(_u, 1.0, "H")
for _u in ("mH", "mh"):
    _add(_u, 1e-3, "H")
for _u in ("uH", "µH", "μH", "uh"):
    _add(_u, 1e-6, "H")
for _u in ("nH", "nh"):
    _add(_u, 1e-9, "H")
for _u in ("s", "S"):  # S only here as seconds; siemens is not used by the templates
    _add(_u, 1.0, "s")
for _u in ("ms", "mS"):
    _add(_u, 1e-3, "s")
for _u in ("us", "µs", "μs", "uS"):
    _add(_u, 1e-6, "s")
for _u in ("ns", "nS"):
    _add(_u, 1e-9, "s")
for _u in ("Hz", "hz"):
    _add(_u, 1.0, "Hz")
for _u in ("kHz", "khz"):
    _add(_u, 1e3, "Hz")
for _u in ("MHz", "mhz"):
    _add(_u, 1e6, "Hz")
for _u in ("GHz", "ghz"):
    _add(_u, 1e9, "Hz")
for _u in ("C", "°C", "℃", "degC"):
    _add(_u, 1.0, "C")
for _u in ("A2s", "A²s", "A^2s", "A2S"):
    _add(_u, 1.0, "A2s")
for _u in ("%", "percent", "pct"):
    _add(_u, 1.0, "%")
for _u in ("0/1", "bit", "bool", "boolean", "-"):
    _add(_u, 1.0, "0/1")
for _u in ("", "1"):
    _add(_u, 1.0, "")


def _norm_number(raw: str) -> str:
    return raw.strip().replace("−", "-")


def _norm_unit(raw: str) -> str:
    s = raw.strip().replace("µ", "u").replace("μ", "u")
    s = s.replace("°C", "C").replace("℃", "C")
    s = s.replace("²", "2").replace("^", "")
    return s


def _split_qty(text: str) -> tuple[float, str, str]:
    """Return (number, raw unit, normalized unit)."""
    m = _QTY_RE.match(str(text))
    if not m:
        raise ValueError(f"not a quantity: {text!r}")
    num = float(_norm_number(m.group(1)))
    raw_unit = m.group(2).strip()
    unit = _norm_unit(raw_unit)
    return num, raw_unit, unit


def parse_quantity(text: str) -> tuple[float, str]:
    """Parse e.g. ``14mΩ`` -> ``(0.014, 'Ohm')`` and ``-55°C`` -> ``(-55.0, 'C')``."""
    num, raw_unit, unit = _split_qty(text)
    key = unit
    # Prefer exact spelling, then case-preserving variant, then lowercase for
    # common units (not needed for m vs M ohm, which are distinct aliases).
    if key in _ALIASES:
        factor, canonical = _ALIASES[key]
    elif raw_unit in _ALIASES:
        factor, canonical = _ALIASES[raw_unit]
    elif key.lower() in _ALIASES:
        factor, canonical = _ALIASES[key.lower()]
    else:
        raise ValueError(f"unknown unit {raw_unit!r} in {text!r}")
    return num * factor, canonical


def parse_interval(text: str) -> tuple[float, float, str] | None:
    """Parse ``-55°C ~ 125°C`` / ``-40 to +85 C`` -> (min, max, 'C').

    Returns ``None`` when the text is not an interval.  A unit may be present
    on only one side: ``-55 ~ 125°C`` and ``-55°C ~ 125`` both work.
    """
    s = str(text).strip()
    for sep in _RANGE_SEPS:
        if sep in s:
            left, right = s.split(sep, 1)
            break
    else:
        return None
    if not left.strip() or not right.strip():
        raise ValueError(f"incomplete interval: {text!r}")
    l_num, l_raw_unit, l_unit = _split_qty(left)
    r_num, r_raw_unit, r_unit = _split_qty(right)
    try:
        l_val, l_can = parse_quantity(left) if l_raw_unit else (l_num, None)
    except ValueError:
        l_val, l_can = l_num, None
    try:
        r_val, r_can = parse_quantity(right) if r_raw_unit else (r_num, None)
    except ValueError:
        r_val, r_can = r_num, None
    if l_can and r_can and l_can != r_can:
        raise ValueError(f"inconsistent units in interval: {text!r}")
    can = l_can or r_can
    if not can:
        raise ValueError(f"interval has no unit: {text!r}")
    if not l_raw_unit and r_raw_unit:
        # The bare left endpoint is expressed in the same display unit as the
        # right endpoint, so apply the right endpoint's SI prefix.
        l_val = l_num * _ALIASES[r_unit][0]
    if not r_raw_unit and l_raw_unit:
        r_val = r_num * _ALIASES[l_unit][0]
    lo, hi = sorted((l_val, r_val))
    return lo, hi, can


def normalize_value(text: str) -> dict:
    """Convenience wrapper used by the CLI and tests."""
    s = str(text).strip()
    interval = parse_interval(s)
    if interval is not None:
        lo, hi, unit = interval
        return {"input": s, "kind": "interval", "min": lo, "max": hi, "unit": unit}
    val, unit = parse_quantity(s)
    return {"input": s, "kind": "quantity", "value": val, "unit": unit}


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often default to GBK; scripts must still print the
    # source values (Ω, °C, A²s) without crashing.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("values", nargs="+", help="e.g. '14mΩ' '110mV' '-55°C ~ 125°C'")
    ap.add_argument("--json", action="store_true", help="print one JSON per line")
    args = ap.parse_args(argv)
    failed = False
    for v in args.values:
        try:
            out = normalize_value(v)
            if args.json:
                print(json.dumps(out, ensure_ascii=False))
            elif out["kind"] == "interval":
                print(f"{v!r} -> {out['min']} .. {out['max']} {out['unit']}")
            else:
                print(f"{v!r} -> {out['value']} {out['unit']}")
        except Exception as e:  # noqa: BLE001 - CLI should report all inputs
            failed = True
            print(f"{v!r} -> ERROR: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
