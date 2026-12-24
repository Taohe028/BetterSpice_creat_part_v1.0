#!/usr/bin/env python3
"""v1.2 fast-path helper for BetterSPICE part creation and placement.

Commands:
  units     convert eeworld/datasheet strings to SI values
  assess    sanity-check a .bspart, run parts validate, classify risk
  build     build a .bspart from a compact JSON spec + BetterSPICE template
  install   create-part in the live app and copy the canonical file
  place     place an already available MPN, focus/select, screenshot, verify

This script never uses a shell for bspice arguments (so MPNs with spaces and
non-ASCII values are safe).  It does not download PDFs or access the network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from units import parse_interval, parse_quantity

TOOL_VERSION = "1.2.0"
SKILL_DIR = Path(__file__).resolve().parent.parent
BSPICE = Path(os.environ.get("BSPICE_EXE", r"D:\BetterSPICE\bspice.exe"))
DEFAULT_LIBRARY = Path(os.environ.get("BSPICE_PARTS_LIBRARY", r"D:\BetterSPICE\parts\library"))


def _utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _run(args: list[str], timeout: float = 90) -> tuple[int, str, str]:
    proc = subprocess.run(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    return proc.returncode, _decode(proc.stdout), _decode(proc.stderr)


def _bspice(*args: str, timeout: float = 90) -> tuple[int, str, str]:
    if not BSPICE.exists():
        raise RuntimeError(f"bspice not found: {BSPICE}")
    return _run([str(BSPICE), *args], timeout=timeout)


def _app_json(args: list[str], timeout: float = 90) -> dict[str, Any]:
    code, out, err = _bspice("app", *args, timeout=timeout)
    text = out.strip()
    try:
        obj = json.loads(text) if text else {}
    except json.JSONDecodeError as e:
        raise RuntimeError(
            f"bspice app {' '.join(args[:2])} returned non-JSON (exit {code}): "
            f"{text[:500]!r} / {err[:500]!r}"
        ) from e
    if code != 0:
        detail = obj.get("message") or obj.get("error", {}).get("message") or text[:800] or err[:800]
        raise RuntimeError(f"bspice app {' '.join(args[:2])} failed (exit {code}): {detail}")
    return obj


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Timer:
    def __init__(self, budget_s: float):
        self.budget_s = float(budget_s)
        self.t0 = time.perf_counter()
        self.phases: list[dict[str, Any]] = []

    @contextmanager
    def phase(self, name: str):
        start = time.perf_counter()
        rec: dict[str, Any] = {"name": name, "seconds": 0.0}
        self.phases.append(rec)
        try:
            yield rec
        finally:
            rec["seconds"] = round(time.perf_counter() - start, 3)

    def attach(self, **extra: Any) -> dict[str, Any]:
        total = round(time.perf_counter() - self.t0, 3)
        return {
            "schema": "bspice-fastpath-timing/1.2",
            "tool_version": TOOL_VERSION,
            "timestamp": _now(),
            "total_s": total,
            "budget_s": self.budget_s,
            "within_budget": total <= self.budget_s,
            "phases": self.phases,
            **extra,
        }


def _print_json(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def _write_report(path: str | Path | None, report: dict[str, Any]) -> None:
    if path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Sanity checks
# ---------------------------------------------------------------------------

EXPECTED_UNITS: dict[str, dict[str, str]] = {
    "passives.cmc": {
        "l": "H", "dcr": "Ohm", "irated": "A", "l_leak": "H", "z100": "Ohm",
        "t_op": "C", "pin_count": "",
    },
    "protection.fuse": {
        "i_rated": "A", "v_rated": "V", "r_cold": "Ohm", "i2t": "A2s",
        "i_break": "A", "t_op": "C", "pin_count": "",
    },
    "protection.mov": {
        "v1ma": "V", "vac_max": "V", "vc": "V", "ip": "A", "energy": "J",
        "c": "F", "t_op": "C", "pin_count": "",
    },
    "electromech.relay": {
        "v_coil": "V", "r_coil": "Ohm", "v_pickup": "V", "v_dropout": "V",
        "t_operate": "s", "t_release": "s", "r_contact": "Ohm", "i_contact": "A",
        "v_contact": "V", "bounce": "s", "coil_diode": "0/1", "p_coil": "W",
        "v_contact_max": "A", "life_mech": "", "life_elec": "", "t_op": "C",
    },
}

RELAY_PIN_FUNCTIONS: dict[str, set[str]] = {
    "spdt": {"coil+", "coil−", "com", "no", "nc"},
    "spst_no": {"coil+", "coil−", "com", "no"},
    "spst_nc": {"coil+", "coil−", "com", "nc"},
    "dpst_no": {"coil+", "coil−", "com1", "no1", "com2", "no2"},
    "dpdt": {"coil+", "coil−", "com1", "no1", "nc1", "com2", "no2", "nc2"},
    "4pdt": {
        "coil+", "coil−", "com1", "no1", "nc1", "com2", "no2", "nc2",
        "com3", "no3", "nc3", "com4", "no4", "nc4",
    },
    "reed": {"coil+", "coil−", "com", "no"},
}

HIGH_RISK_KINDS = {
    "protection.fuse", "protection.mov", "protection.tvs", "protection.gdt",
    "protection.pptc", "protection.esd",
    "electromech.relay", "electromech.relay_latch", "electromech.ssr",
    "power.offline", "power.psu_module", "power.charger",
}

DEFAULT_REQUIRED: dict[str, list[str]] = {
    "electromech.relay": ["v_coil", "r_coil"],
    "protection.fuse": ["i_rated"],
    "protection.mov": ["v1ma"],
    "passives.cmc": ["l"],
}

# electromech.relay template mapping (verified against BetterSPICE 1.2.0)
RELAY_P_TO_ELECTRICAL: dict[str, str] = {
    "vcoil": "v_coil",
    "rcoil": "r_coil",
    "vpick": "v_pickup",
    "vdrop": "v_dropout",
    "t_op": "t_operate",
    "t_rel": "t_release",
    "ron": "r_contact",
    "imax": "i_contact",
    "vmax": "v_contact",
    "bounce": "bounce",
    "diode": "coil_diode",
}


def _num(cell: Any, col: str) -> float | None:
    if not isinstance(cell, dict):
        return None
    v = cell.get(col)
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return float(v)
    return None


def _primary(cell: Any) -> float | None:
    for col in ("typ", "max", "min"):
        v = _num(cell, col)
        if v is not None:
            return v
    return None


def _engine_value(cell: Any) -> float | None:
    """Value selection used by BetterSPICE when it derives a live p."""
    if not isinstance(cell, dict):
        return None
    typ = _num(cell, "typ")
    if typ is not None:
        return typ
    mn, mx = _num(cell, "min"), _num(cell, "max")
    if mn is not None and mx is not None:
        return (mn + mx) / 2
    if mx is not None:
        return mx
    return mn


def expected_model_p(bspart: dict[str, Any]) -> dict[str, float]:
    """Expected live p keys for kinds with a verified electrical -> p mapping."""
    if bspart.get("kind") != "electromech.relay":
        return {}
    electrical = bspart.get("electrical") or {}
    out: dict[str, float] = {}
    for pk, ek in RELAY_P_TO_ELECTRICAL.items():
        v = _engine_value(electrical.get(ek))
        if v is not None:
            out[pk] = float(v)
    return out


def sanity_check(bspart: dict[str, Any]) -> dict[str, Any]:
    """Return deterministic structural/value checks independent of bspice."""
    errors: list[str] = []
    warnings: list[str] = []
    info: dict[str, Any] = {}
    kind = str(bspart.get("kind", ""))
    electrical = bspart.get("electrical") or {}
    pkg = bspart.get("package") or {}
    pins = pkg.get("pins") or []
    identity = bspart.get("identity") or {}

    if not isinstance(identity.get("mpn"), str) or not identity["mpn"].strip():
        errors.append("identity.mpn missing")
    if not isinstance(pins, list) or not pins:
        errors.append("package.pins empty or missing")

    # pin numbers and functions
    numbers: list[str] = []
    functions: list[str] = []
    for i, p in enumerate(pins):
        if not isinstance(p, dict):
            errors.append(f"package.pins[{i}] not an object")
            continue
        n = str(p.get("number", "")).strip()
        f = str(p.get("function", "")).strip()
        if not n:
            errors.append(f"package.pins[{i}].number missing")
        if n in numbers:
            errors.append(f"duplicate package pin number {n!r}")
        numbers.append(n)
        functions.append(f)
        if not f:
            warnings.append(f"package.pins[{i}] function missing")
    if "coil-" in functions:
        errors.append("relay coil− must use Unicode minus U+2212, not ASCII '-'")

    exp_for_kind = EXPECTED_UNITS.get(kind, {})
    for key, cell in electrical.items():
        if not isinstance(cell, dict):
            errors.append(f"electrical.{key} is not an object")
            continue
        mn, ty, mx = _num(cell, "min"), _num(cell, "typ"), _num(cell, "max")
        if not any(v is not None for v in (mn, ty, mx)):
            errors.append(f"electrical.{key} has no numeric min/typ/max")
            continue
        if mn is not None and mx is not None and mn > mx:
            errors.append(f"electrical.{key}: min {mn} > max {mx}")
        if ty is not None and mn is not None and ty < mn:
            errors.append(f"electrical.{key}: typ {ty} < min {mn}")
        if ty is not None and mx is not None and ty > mx:
            errors.append(f"electrical.{key}: typ {ty} > max {mx}")
        unit = cell.get("unit")
        if key in exp_for_kind and unit != exp_for_kind[key]:
            errors.append(
                f"electrical.{key}: unit {unit!r} should be {exp_for_kind[key]!r} "
                f"({kind})"
            )
        if unit is None:
            warnings.append(f"electrical.{key}: unit missing")
        # obvious prefix/range errors: non-temperature fields should not be
        # negative unless explicitly allowed.
        vals = [v for v in (mn, ty, mx) if v is not None]
        if key != "t_op" and any(v < 0 for v in vals):
            errors.append(f"electrical.{key}: negative value {vals}; check unit/column")
        if key not in ("t_op", "v_dropout", "bounce", "coil_diode") and unit != "0/1" and any(v == 0 for v in vals):
            warnings.append(f"electrical.{key}: zero value {vals}; check whether intended")

    # required fields for the kinds this skill has field tables for
    for req in DEFAULT_REQUIRED.get(kind, []):
        if not isinstance(electrical.get(req), dict) or _primary(electrical.get(req)) is None:
            errors.append(f"electrical.{req}: required for {kind}")

    # pin_count if present
    if isinstance(pkg.get("fields"), dict) and isinstance(pkg["fields"].get("pin_count"), dict):
        pc = _primary(pkg["fields"]["pin_count"])
        if pc is not None:
            try:
                if int(pc) != len(pins):
                    errors.append(f"pin_count {pc:g} != package.pins length {len(pins)}")
            except ValueError:
                errors.append(f"pin_count is not an integer: {pc!r}")
    elif kind in EXPECTED_UNITS:
        warnings.append("package.fields.pin_count missing; can be derived from pins")

    # ---- relay-specific checks (verified in BetterSPICE 1.2.0) ----
    if kind == "electromech.relay":
        model = bspart.get("model") or {}
        live = model.get("live") if isinstance(model, dict) else {}
        live = live if isinstance(live, dict) else {}
        variant = identity.get("variant") or live.get("variant")
        info["relay_variant"] = variant
        if not variant:
            errors.append("relay identity.variant missing (e.g. spst_no)")
        elif variant not in RELAY_PIN_FUNCTIONS:
            errors.append(f"relay unknown variant {variant!r}")
        elif set(functions) != RELAY_PIN_FUNCTIONS[variant]:
            errors.append(
                f"relay pins {sorted(functions)} do not match variant {variant}: "
                f"expected {sorted(RELAY_PIN_FUNCTIONS[variant])}"
            )
        vcoil = _primary(electrical.get("v_coil"))
        rcoil = _primary(electrical.get("r_coil"))
        pcoil = _primary(electrical.get("p_coil"))
        vpick = _primary(electrical.get("v_pickup"))
        vdrop = _primary(electrical.get("v_dropout"))
        if vcoil is not None and vcoil <= 0:
            errors.append(f"relay v_coil must be >0, got {vcoil}")
        if rcoil is not None and rcoil <= 0:
            errors.append(f"relay r_coil must be >0, got {rcoil}")
        if vcoil and rcoil and pcoil is not None:
            expect = vcoil * vcoil / rcoil
            rel = abs(pcoil - expect) / expect if expect else 0
            info["relay_p_coil_check"] = {"p_coil": pcoil, "v2_over_r": round(expect, 6)}
            if rel > 0.5:
                errors.append(
                    f"relay p_coil {pcoil:g} W inconsistent with V²/R={expect:g} W"
                )
            elif rel > 0.2:
                warnings.append(
                    f"relay p_coil {pcoil:g} W differs from V²/R={expect:g} W by {rel:.0%}"
                )
        if vcoil and vpick is not None and vpick > vcoil * 1.05:
            warnings.append(f"relay pickup {vpick:g} V is above nominal coil {vcoil:g} V")
        if vpick is not None and vdrop is not None and vdrop >= vpick:
            errors.append(f"relay v_dropout {vdrop:g} V must be < v_pickup {vpick:g} V")
        for k in ("t_operate", "t_release"):
            v = _primary(electrical.get(k))
            if v is not None and not (0 < v <= 1):
                errors.append(f"relay {k}={v} s outside 0..1 s; check ms->s")

    elif kind == "protection.fuse":
        for k in ("i_rated", "v_rated", "r_cold", "i2t"):
            v = _primary(electrical.get(k))
            if k not in electrical:
                warnings.append(f"fuse {k} missing; common required field for a complete model")
            elif v is not None and v <= 0:
                errors.append(f"fuse {k} must be >0, got {v}")
        r = _primary(electrical.get("r_cold"))
        if r is not None and r > 10:
            warnings.append(f"fuse r_cold={r} Ω looks large; check mΩ→Ω conversion")

    elif kind == "protection.mov":
        for k in ("v1ma", "vc", "ip", "energy", "c"):
            v = _primary(electrical.get(k))
            if k in electrical and v is not None and v <= 0:
                errors.append(f"mov {k} must be >0, got {v}")
        v1ma = _primary(electrical.get("v1ma"))
        vc = _primary(electrical.get("vc"))
        if v1ma and vc and vc <= v1ma:
            errors.append(f"mov vc {vc:g} V should exceed v1ma {v1ma:g} V")
        c = _primary(electrical.get("c"))
        if c is not None and c > 1e-6:
            warnings.append(f"mov c={c} F looks large; check pF→F conversion")

    elif kind == "passives.cmc":
        for k in ("l", "dcr", "irated"):
            v = _primary(electrical.get(k))
            if k in electrical and v is not None and v <= 0:
                errors.append(f"cmc {k} must be >0, got {v}")
        l = _primary(electrical.get("l"))
        ll = _primary(electrical.get("l_leak"))
        if l is not None and ll is not None and ll >= l:
            errors.append(f"cmc l_leak {ll:g} should be < l {l:g}")

    return {"ok": not errors, "errors": errors, "warnings": warnings, **info}


def validate_bspart(path: Path) -> dict[str, Any]:
    code, out, err = _bspice("parts", "validate", str(path), timeout=60)
    msg = "\n".join(s for s in (out.strip(), err.strip()) if s)
    m = re.search(r"(\d+)\s+error\(s\),\s*(\d+)\s+warning\(s\)", msg)
    errors = int(m.group(1)) if m else None
    warnings = int(m.group(2)) if m else None
    tail = msg.splitlines()[-1] if msg.splitlines() else ""
    ok = code == 0 and errors == 0 and warnings == 0
    return {
        "ok": ok,
        "exit": code,
        "errors": errors,
        "warnings": warnings,
        "message": tail or msg[-1000:],
    }


def _source_info(bspart: dict[str, Any], override: str | None = None) -> dict[str, Any]:
    prov = bspart.get("provenance") or {}
    src = prov.get("source") or {}
    level = (
        override
        or src.get("level")
        or prov.get("source_level")
        or prov.get("source_confidence")
        or "unknown"
    )
    url = src.get("url") or (prov.get("datasheet") or {}).get("url")
    return {"level": level, "url": url, "accessed": src.get("accessed")}


def _collect_derived(bspart: dict[str, Any]) -> list[str]:
    out = []
    for k, cell in (bspart.get("electrical") or {}).items():
        if isinstance(cell, dict):
            note = str(cell.get("note", ""))
            if re.search(r"\bDERIVED\b|推导|派生|derived", note, re.I):
                out.append(k)
    return out


def classify_risk(bspart: dict[str, Any], source_level: str, sanity: dict[str, Any]) -> dict[str, Any]:
    kind = str(bspart.get("kind", ""))
    prov = bspart.get("provenance") or {}
    notes = str(prov.get("notes", ""))
    flags: list[str] = []
    if kind in HIGH_RISK_KINDS:
        flags.append("high_risk_kind")
    if source_level in ("search_snippet", "unknown"):
        flags.append(f"source_{source_level}")
    if not (prov.get("source") or {}).get("url") and not (prov.get("datasheet") or {}).get("url"):
        flags.append("missing_source_url")
    derived = _collect_derived(bspart)
    if derived:
        flags.append("derived_values_present")
    if sanity.get("warnings"):
        flags.append("sanity_warnings")
    if kind.startswith("electromech.relay") and re.search(r"EasyEDA|LCSC|引脚.*外部|external.*pin", notes, re.I):
        flags.append("pin_numbers_external_evidence")
    # High-risk devices, snippet-only sources, unknown sources, or warnings
    # trigger a narrow second check.  Derived values alone do not block.
    critical = {"high_risk_kind", "source_search_snippet", "source_unknown", "sanity_warnings"}
    requires = bool(set(flags) & critical)
    if requires:
        level = "high"
    elif flags:
        level = "medium"
    else:
        level = "low"
    return {
        "level": level,
        "flags": flags,
        "requires_quick_review": requires,
        "derived_fields": derived,
    }


def assess_bspart(path: Path, source_level: str | None = None, do_validate: bool = True) -> dict[str, Any]:
    bspart = json.loads(path.read_text(encoding="utf-8-sig"))
    sanity = sanity_check(bspart)
    val = validate_bspart(path) if do_validate else None
    src = _source_info(bspart, source_level)
    risk = classify_risk(bspart, src["level"], sanity)
    ok = sanity["ok"] and (val is None or val["ok"])
    return {
        "ok": ok,
        "mpn": (bspart.get("identity") or {}).get("mpn"),
        "kind": bspart.get("kind"),
        "source": src,
        "sanity": sanity,
        "validate": val,
        "risk": risk,
    }


# ---------------------------------------------------------------------------
# build from a compact spec
# ---------------------------------------------------------------------------

# kinds whose template is not simply the last segment after the dot
KIND_TO_TEMPLATE: dict[str, str] = {
    "passives.cmc": "cmc",
    "protection.fuse": "fuse",
    "protection.mov": "mov",
    "electromech.relay": "relay",
    "electromech.relay_latch": "relay_latch",
    "electromech.ssr": "ssr",
    "diode.rectifier": "diode",
    "diode.schottky": "schottky",
    "diode.zener": "zener",
    "diode.tvs": "tvs",
    "transistor.npn": "npn",
    "transistor.pnp": "pnp",
    "transistor.nmos": "nmos",
    "transistor.pmos": "pmos",
    "passive.resistor": "resistor",
    "passive.inductor": "inductor",
    "passive.capacitor": "capacitor",
    "analog.opamp": "opamp",
    "analog.comparator": "comparator",
    "regulator.ldo": "ldo",
    "sensors.ntc": "ntc",
    "sensors.ptc": "ptc",
}


def _template_for(kind: str, spec: dict[str, Any]) -> str:
    t = spec.get("template")
    if t:
        return str(t)
    if kind in KIND_TO_TEMPLATE:
        return KIND_TO_TEMPLATE[kind]
    if "." in kind:
        cand = kind.split(".", 1)[1]
        # common template names this works for: relay_latch, ssr, etc.
        return cand
    raise ValueError(f"cannot infer template for kind {kind!r}; add 'template' to spec")


def _provenance_from_spec(spec: dict[str, Any], source: dict[str, Any]) -> dict[str, Any]:
    prov: dict[str, Any] = {
        "author": "BetterSPICE Part Wizard",
        "tool": f"BetterSPICE fastpath v{TOOL_VERSION}",
        "created": _now(),
    }
    if source:
        prov["source"] = source
        url = source.get("url")
        if url:
            prov["datasheet"] = {"url": url}
    if spec.get("provenance_notes"):
        prov["notes"] = spec["provenance_notes"]
    return prov


def build_bspart_from_spec(spec_path: Path, out_path: Path, source_level: str | None = None,
                            report_path: str | None = None, budget_s: float = 60) -> dict[str, Any]:
    timer = Timer(budget_s)
    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    mpn = spec.get("mpn") or (spec.get("identity") or {}).get("mpn")
    kind = spec.get("kind")
    if not mpn:
        raise ValueError("spec.mpn is required")
    if not kind:
        raise ValueError("spec.kind is required")
    template = _template_for(kind, spec)
    with timer.phase("get_template"):
        with tempfile.TemporaryDirectory(prefix="bspice_fastpath_") as td:
            tfile = Path(td) / "template.bspart"
            code, out, err = _bspice("parts", "new", "--template", template, "-o", str(tfile), timeout=60)
            if code != 0 or not tfile.exists():
                raise RuntimeError(f"template {template!r} failed: {out} {err}")
            base = json.loads(tfile.read_text(encoding="utf-8-sig"))

    with timer.phase("compose"):
        result = dict(base)
        result["bspart"] = "1.0"
        result["kind"] = kind
        # merge identity/package so a spec can override just some fields
        ident = dict(base.get("identity") or {})
        ident.update(spec.get("identity") or {})
        if spec.get("mpn"):
            ident["mpn"] = spec["mpn"]
        if spec.get("manufacturer"):
            ident["manufacturer"] = spec["manufacturer"]
        if spec.get("family"):
            ident["family"] = spec["family"]
        if spec.get("description"):
            ident["description"] = spec["description"]
        if spec.get("variant"):
            ident["variant"] = spec["variant"]
        result["identity"] = ident

        pkg = dict(base.get("package") or {})
        pkg_in = spec.get("package") or {}
        pkg.update(pkg_in)
        pins = pkg.get("pins") or []
        fields = dict(pkg.get("fields") or {})
        if pins and "pin_count" not in fields:
            fields["pin_count"] = {"typ": len(pins), "unit": ""}
        pkg["fields"] = fields
        result["package"] = pkg

        # electrical is supplied in full; do not keep template TODOs
        result["electrical"] = spec.get("electrical") or {}
        for section in ("model", "thermal", "noise", "curves", "symbol"):
            if section in spec:
                result[section] = spec[section]

        source: dict[str, Any] = {}
        src = spec.get("source") or {}
        if src:
            source.update(src)
        if source_level:
            source["level"] = source_level
        if not source.get("level"):
            source["level"] = "unknown"
        if not source.get("accessed"):
            source["accessed"] = _now()[:10]
        result["provenance"] = _provenance_from_spec(spec, source)

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with timer.phase("validate_and_sanity"):
        val = validate_bspart(out_path)
        sanity = sanity_check(result)
        src_info = _source_info(result)
        risk = classify_risk(result, src_info["level"], sanity)
        ok = val["ok"] and sanity["ok"]

    report = timer.attach(
        command="build",
        ok=ok,
        mpn=mpn,
        kind=kind,
        out=str(out_path),
        source=src_info,
        validate=val,
        sanity=sanity,
        risk=risk,
    )
    _write_report(report_path, report)
    return report


# ---------------------------------------------------------------------------
# install
# ---------------------------------------------------------------------------

def _copy_checked(src: Path, dst: Path, allow_replace: bool) -> dict[str, Any]:
    if dst.exists():
        if _sha256(src) == _sha256(dst):
            return {"path": str(dst), "action": "already_same", "sha256": _sha256(src)}
        if not allow_replace:
            raise RuntimeError(f"destination exists with different content: {dst} (use --replace)")
        shutil.copyfile(src, dst)
        return {"path": str(dst), "action": "overwritten", "sha256": _sha256(dst)}
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return {"path": str(dst), "action": "copied", "sha256": _sha256(dst)}


def install_bspart(bspart_path: Path, workspace_copy: str | None = None,
                   allow_replace: bool = False, library_dir: Path = DEFAULT_LIBRARY,
                   source_level: str | None = None, report_path: str | None = None,
                   budget_s: float = 60) -> dict[str, Any]:
    timer = Timer(budget_s)
    bspart_path = bspart_path.resolve()
    bspart = json.loads(bspart_path.read_text(encoding="utf-8-sig"))
    mpn = (bspart.get("identity") or {}).get("mpn")
    if not mpn:
        raise ValueError("identity.mpn missing")

    with timer.phase("assess_validate"):
        assessment = assess_bspart(bspart_path, source_level=source_level, do_validate=True)
        if not assessment["ok"]:
            report = timer.attach(command="install", ok=False, mpn=mpn, assessment=assessment)
            _write_report(report_path, report)
            return report

    with timer.phase("create_part"):
        args = ["create-part", "--bspart", f"@{bspart_path}"]
        if allow_replace:
            args.append("--replace")
        created = _app_json(args)
        if not created.get("applied"):
            raise RuntimeError(f"create-part not applied: {created}")

    with timer.phase("locate_and_copy"):
        pl = _app_json(["parts-list", "--query", mpn])
        candidates = [
            x for x in pl.get("parts", [])
            if x.get("name") == mpn and x.get("source") == "user"
        ]
        if not candidates:
            # fall back to the documented slug and direct AppData scan
            appdata_parts = Path.home() / "AppData" / "Roaming" / "BetterSPICE" / "parts"
            slug = re.sub(r"[^a-z0-9._-]+", "-", mpn.lower()).strip("-")
            adf = appdata_parts / f"{slug}.bspart"
        else:
            entry = candidates[0]
            adf = Path(pl.get("location", "")) / entry.get("file", "")
        if not adf.exists():
            raise RuntimeError(f"cannot locate AppData .bspart after create-part: {adf}")
        app_sha = _sha256(adf)
        copied = []
        if workspace_copy:
            copied.append(_copy_checked(adf, Path(workspace_copy).resolve(), allow_replace))
        # library copy uses the AppData slug
        copied.append(_copy_checked(adf, (library_dir / adf.name), allow_replace))

    with timer.phase("readback"):
        circ = _app_json(["get-circuit"])
        partdefs = circ.get("doc", {}).get("partDefs", {})
        ad_json = json.loads(adf.read_text(encoding="utf-8-sig"))
        same = partdefs.get(mpn) == ad_json
        ok = created.get("applied") is True and same
        if not ok:
            raise RuntimeError(
                f"partDefs readback mismatch for {mpn!r}: present={mpn in partdefs}, equal={same}"
            )

    report = timer.attach(
        command="install",
        ok=True,
        mpn=mpn,
        bspart=str(bspart_path),
        appdata_part=str(adf),
        appdata_sha256=app_sha,
        apply_result=created,
        copies=copied,
        partdefs_match_appdata=True,
        assessment=assessment,
    )
    _write_report(report_path, report)
    return report


# ---------------------------------------------------------------------------
# place an already available part
# ---------------------------------------------------------------------------

def _parse_at(text: str) -> tuple[int, int]:
    parts = [p.strip() for p in str(text).replace(" ", "").split(",")]
    if len(parts) != 2:
        raise ValueError(f"--at expects x,y, got {text!r}")
    return int(parts[0]), int(parts[1])


def _doc_snapshot(circ: dict[str, Any]) -> dict[str, Any]:
    return circ.get("doc", {})


def place_existing(mpn: str, at: str, id_: str, rot: int, screenshot: str | None,
                   report_path: str | None = None, budget_s: float = 30) -> dict[str, Any]:
    timer = Timer(budget_s)
    x, y = _parse_at(at)
    with timer.phase("status"):
        status = _app_json(["status"])
        if not status.get("reachable"):
            raise RuntimeError(f"BetterSPICE app not reachable: {status}")
    with timer.phase("get_circuit_before"):
        before = _app_json(["get-circuit"])
    before_doc = _doc_snapshot(before)
    before_parts = {p.get("id"): p for p in before_doc.get("parts", [])}
    if id_ in before_parts:
        raise RuntimeError(f"part id {id_!r} already exists; choose an empty id")
    before_ids = set(before_parts)

    with timer.phase("place_part"):
        placed = _app_json([
            "place-part", "--part-ref", mpn, "--at", f"{x},{y}",
            "--rot", str(rot), "--id", id_,
        ])
        if placed.get("added") != [id_] or not placed.get("applied"):
            raise RuntimeError(f"place-part unexpected result: {placed}")

    with timer.phase("focus_select_screenshot"):
        _app_json(["view-focus", "--ids", id_])
        sel = _app_json(["select", "--ids", id_])
        shot = None
        if screenshot:
            shot_path = Path(screenshot).resolve()
            shot_path.parent.mkdir(parents=True, exist_ok=True)
            shot = _app_json(["screenshot", "-o", str(shot_path)])

    with timer.phase("get_circuit_and_verify"):
        after = _app_json(["get-circuit"])
        after_doc = _doc_snapshot(after)
        after_parts = {p.get("id"): p for p in after_doc.get("parts", [])}
        failures: list[str] = []
        added = sorted(set(after_parts) - before_ids)
        if added != [id_]:
            failures.append(f"added ids {added} != [{id_!r}]")
        if id_ not in after_parts:
            failures.append(f"new instance {id_!r} missing")
        # every pre-existing part must be byte-for-byte equal as a JSON object
        for pid, old in before_parts.items():
            if after_parts.get(pid) != old:
                failures.append(f"existing part changed: {pid}")
        for k in ("wires", "labels", "buses", "probes", "sim"):
            if before_doc.get(k) != after_doc.get(k):
                failures.append(f"doc.{k} changed")
        if before_doc.get("name") != after_doc.get("name"):
            failures.append("circuit name changed")
        inst = after_parts.get(id_, {})
        p = inst.get("p", {})
        if p.get("model") != mpn:
            failures.append(f"instance p.model={p.get('model')!r} != {mpn!r}")
        partdef = (before_doc.get("partDefs") or {}).get(mpn)
        expected_p = expected_model_p(partdef) if isinstance(partdef, dict) else {}
        for pk, exp in expected_p.items():
            got = p.get(pk)
            if not isinstance(got, (int, float)) or isinstance(got, bool):
                failures.append(f"instance p.{pk} missing (expected {exp:g})")
            elif abs(float(got) - exp) > 1e-9 * max(1.0, abs(exp)):
                failures.append(f"instance p.{pk}={got!r} != expected {exp:g}")
        if sel.get("selection") != [id_]:
            failures.append(f"selection {sel.get('selection')} != [{id_!r}]")
        if shot is not None and not Path(shot.get("written", "")).exists():
            failures.append("screenshot not written")
        ok = not failures
        verification = {
            "ok": ok,
            "failures": failures,
            "instance": inst,
            "pins": inst.get("pins"),
            "variant": inst.get("variant"),
            "type": inst.get("type"),
            "selection": after.get("selection"),
            "view": after.get("view"),
            "existing_parts_unchanged": all(after_parts.get(pid) == old for pid, old in before_parts.items()),
            "wires_unchanged": before_doc.get("wires") == after_doc.get("wires"),
            "screenshot": shot,
            "expected_p": expected_p,
        }

    report = timer.attach(
        command="place",
        ok=ok,
        mpn=mpn,
        id=id_,
        at=[x, y],
        rot=rot,
        drawing_todo=placed.get("drawingTodo", []),
        verification=verification,
    )
    _write_report(report_path, report)
    return report


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("assess", help="sanity check + parts validate + risk classification")
    sp.add_argument("--bspart", required=True)
    sp.add_argument("--source-level", choices=["page", "search_snippet", "pdf", "manual", "unknown"])
    sp.add_argument("--report")
    sp.add_argument("--budget", type=float, default=15)

    sp = sub.add_parser("build", help="build .bspart from spec JSON and validate")
    sp.add_argument("--spec", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--source-level", choices=["page", "search_snippet", "pdf", "manual", "unknown"])
    sp.add_argument("--report")
    sp.add_argument("--budget", type=float, default=60)

    sp = sub.add_parser("install", help="create-part in app + copy canonical AppData file")
    sp.add_argument("--bspart", required=True)
    sp.add_argument("--workspace-copy")
    sp.add_argument("--library-dir", default=str(DEFAULT_LIBRARY))
    sp.add_argument("--replace", action="store_true")
    sp.add_argument("--source-level", choices=["page", "search_snippet", "pdf", "manual", "unknown"])
    sp.add_argument("--report")
    sp.add_argument("--budget", type=float, default=60)

    sp = sub.add_parser("place", help="place an existing MPN; focus/select/screenshot/verify")
    sp.add_argument("--mpn", required=True)
    sp.add_argument("--at", required=True, help="grid x,y (e.g. 28,1)")
    sp.add_argument("--id", required=True, help="new instance id (e.g. K2)")
    sp.add_argument("--rot", type=int, default=0, choices=[0, 90, 180, 270])
    sp.add_argument("--screenshot")
    sp.add_argument("--report")
    sp.add_argument("--budget", type=float, default=30)

    args = ap.parse_args(argv)
    try:
        if args.cmd == "assess":
            timer = Timer(args.budget)
            with timer.phase("assess"):
                result = assess_bspart(Path(args.bspart), source_level=args.source_level)
            report = timer.attach(command="assess", **result)
            _write_report(args.report, report)
            _print_json(report)
            return 0 if result["ok"] else 1
        if args.cmd == "build":
            report = build_bspart_from_spec(
                Path(args.spec), Path(args.out), source_level=args.source_level,
                report_path=args.report, budget_s=args.budget,
            )
            _print_json(report)
            return 0 if report["ok"] else 1
        if args.cmd == "install":
            report = install_bspart(
                Path(args.bspart), workspace_copy=args.workspace_copy,
                allow_replace=args.replace, library_dir=Path(args.library_dir),
                source_level=args.source_level, report_path=args.report, budget_s=args.budget,
            )
            _print_json(report)
            return 0 if report["ok"] else 1
        if args.cmd == "place":
            report = place_existing(
                args.mpn, args.at, args.id, args.rot, args.screenshot,
                report_path=args.report, budget_s=args.budget,
            )
            _print_json(report)
            return 0 if report["ok"] else 1
    except Exception as e:  # noqa: BLE001 - CLI should return a JSON error
        _print_json({"ok": False, "command": args.cmd, "error": str(e)})
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
