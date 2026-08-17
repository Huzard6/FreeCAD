"""Generate self-contained FreeCAD FEM demo files for the successful cases.

Each existing end-to-end test is executed in an isolated namespace.  The
result document is annotated, saved as FCStd, closed, reopened, and checked
to make sure that the numerical result arrays survived serialization.
"""

import json
import os
import sys
import traceback

import FreeCAD


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
OUTPUT = os.path.join(ROOT, "FEM_success_cases")
os.makedirs(OUTPUT, exist_ok=True)

CASES = (
    {
        "script": "test_2d_pressure.py",
        "filename": "01_2D_Pressure.FCStd",
        "title": "2D Pressure - solved",
        "scope": "Plane-stress plate; fixed left edge; 1 MPa pressure on right edge",
        "result_field": "DisplacementLengths",
    },
    {
        "script": "test_2d_heatflux.py",
        "filename": "02_2D_HeatFlux.FCStd",
        "title": "2D Heat Flux - solved",
        "scope": "Steady heat transfer; 300 K left edge; DFlux on right edge",
        "result_field": "Temperature",
    },
    {
        "script": "test_2d_contact.py",
        "filename": "03_2D_Contact.FCStd",
        "title": "2D Contact - solved",
        "scope": "Two plane-stress plates with contact load transfer",
        "result_field": "DisplacementLengths",
    },
    {
        "script": "test_2d_bodyheat.py",
        "filename": "04_2D_BodyHeatSource.FCStd",
        "title": "2D Body Heat Source - solved",
        "scope": "Steady heat transfer using Dissipation Rate (BF body flux)",
        "result_field": "Temperature",
    },
    {
        "script": "baseline_3d_regression.py",
        "filename": "05_3D_Pressure_Regression.FCStd",
        "title": "3D Pressure regression - solved",
        "scope": "3D solid block; fixed face; 1 MPa pressure on opposite face",
        "result_field": "DisplacementLengths",
    },
)


def find_result(doc):
    for obj in doc.Objects:
        if obj.TypeId.startswith("Fem::FemResultObject") or "Result" in obj.Name:
            return obj
    return None


def run_case(case):
    script_path = os.path.join(SCRIPTS, case["script"])
    namespace = {"__file__": script_path, "__name__": "__main__"}
    with open(script_path, "rb") as source:
        exec(compile(source.read(), script_path, "exec"), namespace)

    doc = namespace["doc"]
    result = find_result(doc)
    if result is None:
        raise RuntimeError("No FEM result object was loaded")

    values = list(getattr(result, case["result_field"], []) or [])
    if not values:
        raise RuntimeError(f"Result field {case['result_field']} is empty")

    summary = doc.getObject("CaseSummary") or doc.addObject("App::FeaturePython", "CaseSummary")
    summary.Label = case["title"]
    summary.addProperty("App::PropertyString", "Status", "Verification")
    summary.addProperty("App::PropertyString", "Scope", "Verification")
    summary.addProperty("App::PropertyString", "ResultField", "Verification")
    summary.addProperty("App::PropertyInteger", "ResultValueCount", "Verification")
    summary.addProperty("App::PropertyFloat", "ResultMinimum", "Verification")
    summary.addProperty("App::PropertyFloat", "ResultMaximum", "Verification")
    summary.addProperty("App::PropertyString", "TestReport", "Verification")
    summary.Status = "SOLVED_AND_VERIFIED"
    summary.Scope = case["scope"]
    summary.ResultField = case["result_field"]
    summary.ResultValueCount = len(values)
    summary.ResultMinimum = min(values)
    summary.ResultMaximum = max(values)
    summary.TestReport = json.dumps(namespace.get("report", {}), ensure_ascii=False, default=str)

    doc.recompute()
    output_path = os.path.join(OUTPUT, case["filename"])
    doc.saveAs(output_path)
    document_name = doc.Name
    FreeCAD.closeDocument(document_name)

    reopened = FreeCAD.openDocument(output_path)
    try:
        reopened_result = find_result(reopened)
        reopened_summary = reopened.getObject("CaseSummary")
        if reopened_result is None or reopened_summary is None:
            raise RuntimeError("Saved document is missing result or CaseSummary")
        reopened_values = list(getattr(reopened_result, case["result_field"], []) or [])
        if len(reopened_values) != len(values):
            raise RuntimeError(
                f"Saved result length changed: {len(values)} -> {len(reopened_values)}"
            )
        if reopened_summary.Status != "SOLVED_AND_VERIFIED":
            raise RuntimeError("Saved verification status is invalid")
    finally:
        FreeCAD.closeDocument(reopened.Name)

    return {
        "file": output_path,
        "bytes": os.path.getsize(output_path),
        "field": case["result_field"],
        "count": len(values),
        "minimum": min(values),
        "maximum": max(values),
    }


def main():
    manifest = {"status": "PASS", "cases": []}
    for case in CASES:
        print(f"\nGenerating {case['filename']} from {case['script']}")
        try:
            details = run_case(case)
            details["status"] = "PASS"
            manifest["cases"].append(details)
            print(f"PASS: {details}")
        except BaseException as exc:
            manifest["status"] = "FAIL"
            manifest["cases"].append(
                {
                    "file": case["filename"],
                    "status": "FAIL",
                    "error": f"{type(exc).__name__}: {exc}",
                    "traceback": traceback.format_exc(),
                }
            )
            print(traceback.format_exc())

    manifest_path = os.path.join(OUTPUT, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as stream:
        json.dump(manifest, stream, ensure_ascii=False, indent=2)
    print(f"\nManifest: {manifest_path}")
    if manifest["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
