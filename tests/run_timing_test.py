#!/usr/bin/env python3
"""One-round live timing test for the v1.2 fast path.

WHAT IT DOES (non-destructive with cleanup):
  1. Takes a pre-test get-circuit snapshot of the *current* BetterSPICE tab.
  2. Calls fastpath.place_existing() for a **temporary id** (default K2) at
     --at (default 28,1), measuring the full scripted path: status, before
     snapshot, place-part, view-focus, select, screenshot, after snapshot,
     semantic checks (including electrical -> p mapping for the relay).
  3. Deletes only that temporary id, restores the pre-test view, verifies the
     document is byte-for-byte identical to the pre-test snapshot, and writes
     a JSON result under tests/results/.

The temporary part is never saved; the user's original circuit/state is
restored.  Run only when you are allowed to briefly touch the open circuit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import fastpath  # noqa: E402


def _state() -> dict:
    return {
        "status": fastpath._app_json(["status"]),
        "circuit": fastpath._app_json(["get-circuit"]),
    }


def _sha(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def main() -> int:
    fastpath._utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mpn", default="JZC-11FH 012-1H1L")
    ap.add_argument("--at", default="28,1")
    ap.add_argument("--id", default="K2")
    ap.add_argument("--budget", type=float, default=30.0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--screenshot", default=None)
    args = ap.parse_args()

    out = Path(args.out) if args.out else ROOT / "tests" / "results" / (
        "place_existing_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = tempfile.TemporaryDirectory(prefix="bspice_timing_")
    screenshot = Path(args.screenshot) if args.screenshot else Path(tmpdir.name) / f"{args.id}_placement.png"

    pre = _state()
    pre_doc = pre["circuit"]["doc"]
    pre_view = pre["circuit"].get("view")
    pre_selection = pre["circuit"].get("selection", [])
    if any(p.get("id") == args.id for p in pre_doc.get("parts", [])):
        raise SystemExit(f"temporary id {args.id!r} already exists; pass another --id")

    report = None
    error = None
    cleanup: dict = {}
    try:
        report = fastpath.place_existing(
            args.mpn, args.at, args.id, 0, str(screenshot),
            report_path=None, budget_s=args.budget,
        )
    except Exception as e:  # noqa: BLE001 - report failure, then clean up
        error = str(e)
    finally:
        # Only delete the temporary id (never a pre-existing user part).
        try:
            now = fastpath._app_json(["get-circuit"])
            if any(p.get("id") == args.id for p in now["doc"].get("parts", [])):
                fastpath._app_json(["delete", "--ids", args.id])
            if pre_view:
                # The CLI's --center only accepts integer grid points; the MCP
                # call accepts fractional centers, so it can restore the
                # user's exact pre-test pan/zoom.
                vf = Path(tmpdir.name) / "restore_view.json"
                vf.write_text(json.dumps({
                    "center": pre_view["center"], "zoom": pre_view["zoom"],
                }), encoding="utf-8")
                try:
                    fastpath._app_json(["call", "view_set", "--json", f"@{vf}"])
                except Exception:
                    # last-resort rounded restore; recorded below if it differs
                    center = pre_view["center"]
                    fastpath._app_json([
                        "view-set", "--center", f"{round(center[0])},{round(center[1])}",
                        "--zoom", f"{pre_view['zoom']:.12f}",
                    ])
            # If the original selection was non-empty, the benchmark should not
            # have been run; we only need the usual empty-selection restore.
            cleaned = fastpath._app_json(["get-circuit"])
            cleanup = {
                "removed_id": args.id,
                "pre_view": pre_view,
                "post_cleanup_view": cleaned.get("view"),
                "post_cleanup_selection": cleaned.get("selection"),
                "doc_equal_before": cleaned["doc"] == pre_doc,
                "selection_matches_before": cleaned.get("selection") == pre_selection,
                "view_matches_before": cleaned.get("view") == pre_view,
                "circuit_name_after": cleaned["doc"].get("name"),
                "dirty_after": cleaned.get("dirty"),
            }
        except Exception as ce:  # noqa: BLE001
            cleanup = {"error": str(ce)}

    # Offline build fixture: validates the template->spec->validate path but
    # excludes the human/agent eeworld lookup (reported separately).
    fixture_out = Path(tmpdir.name) / "JFC0603-1500FS.build-test.bspart"
    build_report = fastpath.build_bspart_from_spec(
        ROOT / "tests" / "fixtures" / "jfc0603-1500fs.spec.json",
        fixture_out, budget_s=60,
    )
    screenshot_bytes = screenshot.stat().st_size if screenshot.exists() else None
    result = {
        "schema": "bspice-fastpath-benchmark/1.2",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "app_version": pre["status"].get("appVersion"),
        "pre_circuit": {"name": pre_doc.get("name"), "parts": len(pre_doc.get("parts", [])),
                        "wires": len(pre_doc.get("wires", [])), "dirty": pre["circuit"].get("dirty")},
        "live_place_existing": report,
        "error": error,
        "cleanup": cleanup,
        "offline_build_fixture": {
            "spec": "tests/fixtures/jfc0603-1500fs.spec.json",
            "ok": build_report.get("ok"),
            "total_s": build_report.get("total_s"),
            "within_budget": build_report.get("within_budget"),
            "validate": build_report.get("validate"),
            "risk": build_report.get("risk"),
            "note": "Template+spec+validate+sanity only; no eeworld lookup time, no app install/place.",
        },
        "screenshot": {"path": str(screenshot), "bytes": screenshot_bytes,
                       "sha256": hashlib.sha256(screenshot.read_bytes()).hexdigest() if screenshot.exists() else None},
    }
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Concise console summary.
    if report:
        print(json.dumps({
            "out": str(out),
            "ok": report.get("ok"),
            "total_s": report.get("total_s"),
            "budget_s": report.get("budget_s"),
            "within_budget": report.get("within_budget"),
            "phases": report.get("phases"),
            "verification_ok": report.get("verification", {}).get("ok"),
            "failure": report.get("verification", {}).get("failures"),
            "cleanup": cleanup,
            "offline_build_ok": build_report.get("ok"),
            "offline_build_s": build_report.get("total_s"),
        }, ensure_ascii=False, indent=2))
    else:
        print(json.dumps({"out": str(out), "error": error, "cleanup": cleanup}, ensure_ascii=False, indent=2))
    tmpdir.cleanup()
    return 0 if (report and report.get("ok") and build_report.get("ok") and cleanup.get("doc_equal_before")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
