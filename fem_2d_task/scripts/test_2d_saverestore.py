"""
Phase 6a Test: Save/Restore (AC-10)
建立含全部五类 2D 条件的文档，保存 FCStd，关闭，重新打开，
验证对象类型、参数和几何引用完全保持。
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_saverestore"
os.makedirs(OUT, exist_ok=True)
FCSTD = os.path.join(OUT, "test_2d_saverestore.FCStd")

report = {"tests": []}

def run(name, fn):
    e = {"name": name, "status": "OK", "info": {}, "error": None}
    try:
        r = fn()
        if isinstance(r, dict): e["info"] = r
    except Exception as ex:
        e["status"] = "EXCEPTION"; e["error"] = f"{type(ex).__name__}: {ex}"
        e["tb"] = traceback.format_exc()
    report["tests"].append(e)
    print(f"[{e['status']}] {name}")
    if e['error']: print(f"  ERROR: {e['error']}"); print(e.get("tb",""))
    for k,v in e["info"].items():
        print(f"  {k}: {str(v)[:300]}")
    return e

def build_and_save():
    doc = FreeCAD.newDocument("SaveRestore2D")
    face = Part.makePlane(100, 50)
    plate = doc.addObject("Part::Feature", "Plate")
    plate.Shape = face
    analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
    solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "Solver")
    solver.AnalysisType = "thermomech"
    solver.ModelSpace = "plane stress"
    analysis.addObject(solver)
    mat = ObjectsFem.makeMaterialSolid(doc, "Material")
    mat.Material = {
        "Name": "Steel",
        "YoungsModulus": "210000 MPa",
        "PoissonRatio": "0.30",
        "Density": "7900 kg/m^3",
        "ThermalConductivity": "60 W/m/K",
        "SpecificHeat": "460 J/kg/K",
    }
    analysis.addObject(mat)

    fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
    fix.References = [(plate, "Edge1")]
    analysis.addObject(fix)

    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    pressure.References = [(plate, "Edge3")]
    pressure.Pressure = "2.5 MPa"
    analysis.addObject(pressure)

    hf = ObjectsFem.makeConstraintHeatflux(doc, "HeatFlux")
    hf.References = [(plate, "Edge2")]
    hf.ConstraintType = "DFlux"
    hf.DFlux = "0.5 mW/mm^2"
    analysis.addObject(hf)

    contact = ObjectsFem.makeConstraintContact(doc, "Contact")
    contact.References = [(plate, "Edge2"), (plate, "Edge4")]
    contact.FrictionCoefficient = 0.2
    analysis.addObject(contact)

    tie = ObjectsFem.makeConstraintTie(doc, "Tie")
    tie.References = [(plate, "Edge2"), (plate, "Edge4")]
    tie.Tolerance = "0.05 mm"
    analysis.addObject(tie)

    bhs = ObjectsFem.makeConstraintBodyHeatSource(doc, "BodyHeatSource")
    bhs.References = [(plate, "Face1")]
    bhs.Mode = "Dissipation Rate"
    bhs.DissipationRate = "42 W/kg"
    analysis.addObject(bhs)

    doc.recompute()
    doc.saveAs(FCSTD)

    # 记录保存前的状态
    before = {}
    for name in ["Pressure", "HeatFlux", "Contact", "Tie", "BodyHeatSource", "Fixed"]:
        o = doc.getObject(name)
        before[name] = {
            "type": o.TypeId,
            "refs": [(obj.Name, tuple(subs)) for obj, subs in o.References],
        }
    before["Pressure"]["value"] = str(pressure.Pressure)
    before["HeatFlux"]["dflux"] = str(hf.DFlux)
    before["Contact"]["friction"] = contact.FrictionCoefficient
    before["Tie"]["tolerance"] = str(tie.Tolerance)
    before["BodyHeatSource"]["rate"] = str(bhs.DissipationRate)
    globals()["_before"] = before
    FreeCAD.closeDocument("SaveRestore2D")
    return {"saved": FCSTD, "objects": list(before.keys())}

def restore_and_verify():
    FreeCAD.openDocument(FCSTD)
    doc = FreeCAD.ActiveDocument
    before = globals()["_before"]
    mismatches = []
    for name, bdata in before.items():
        o = doc.getObject(name)
        if o is None:
            mismatches.append(f"{name}: MISSING after restore")
            continue
        if o.TypeId != bdata["type"]:
            mismatches.append(f"{name}: type {o.TypeId} != {bdata['type']}")
        arefs = [(obj.Name, tuple(subs)) for obj, subs in o.References]
        if arefs != bdata["refs"]:
            mismatches.append(f"{name}: refs {arefs} != {bdata['refs']}")
    # 参数检查
    p = doc.getObject("Pressure")
    if str(p.Pressure) != before["Pressure"]["value"]:
        mismatches.append(f"Pressure value: {p.Pressure} != {before['Pressure']['value']}")
    hf = doc.getObject("HeatFlux")
    if str(hf.DFlux) != before["HeatFlux"]["dflux"]:
        mismatches.append(f"HeatFlux dflux: {hf.DFlux} != {before['HeatFlux']['dflux']}")
    c = doc.getObject("Contact")
    if abs(c.FrictionCoefficient - before["Contact"]["friction"]) > 1e-9:
        mismatches.append(f"Contact friction: {c.FrictionCoefficient}")
    t = doc.getObject("Tie")
    if str(t.Tolerance) != before["Tie"]["tolerance"]:
        mismatches.append(f"Tie tolerance: {t.Tolerance} != {before['Tie']['tolerance']}")
    b = doc.getObject("BodyHeatSource")
    if str(b.DissipationRate) != before["BodyHeatSource"]["rate"]:
        mismatches.append(f"BodyHeatSource rate: {b.DissipationRate}")
    return {"mismatches": mismatches, "restored_objects": len(before), "pass": len(mismatches) == 0}

print("=" * 60)
print("Phase 6a: Save/Restore Test (AC-10)")
print("=" * 60)

run("build_and_save", build_and_save)
run("restore_and_verify", restore_and_verify)

with open(os.path.join(OUT, "phase6a_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
restore = next((t for t in report["tests"] if t["name"] == "restore_and_verify"), None)
print()
print("=" * 60)
if failed or (restore and not restore["info"].get("pass", False)):
    print("PHASE 6a FAILED")
    sys.exit(1)
print("PHASE 6a ALL TESTS PASSED")
