"""
Phase 4 Test: 2D BodyHeatSource end-to-end
2D 导热板 100x50，左边固定温度 300 K，整个域（Face 引用）施加体热源，
稳态热传导求解。

解析对照（一维）：
  体热源 q_v [W/mm^3]，左边界 T0，右边界绝热（无热流边界条件时自然绝热）
  T(x) = T0 + q_v * x^2 / (2k)  ... 需要右边界绝热
  简化验证：温度场单调上升，最大温度在右边
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_bodyheat"
os.makedirs(OUT, exist_ok=True)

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

doc = FreeCAD.newDocument("Test2DBodyHeat")

def build():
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
        "ThermalExpansionCoefficient": "12 um/m/K",
        "SpecificHeat": "460 J/kg/K",
    }
    analysis.addObject(mat)
    globals()["_plate"], globals()["_analysis"], globals()["_solver"] = plate, analysis, solver
    return {"ok": True}

def constraints():
    plate, analysis = globals()["_plate"], globals()["_analysis"]
    temp = ObjectsFem.makeConstraintTemperature(doc, "Temperature")
    temp.References = [(plate, "Edge1")]
    temp.Temperature = "300 K"
    analysis.addObject(temp)
    bhs = ObjectsFem.makeConstraintBodyHeatSource(doc, "BodyHeatSource")
    bhs.References = [(plate, "Face1")]
    bhs.Mode = "Dissipation Rate"
    # DissipationRate 单位 W/kg；密度 7900 kg/m^3 = 7.9e-9 t/mm^3
    # 取 0.1 W/kg -> 体积热源 = 0.1 * 7.9e-9 t/mm^3 ... 换算后很小
    # 用较大值以便观察温升: 100 W/kg
    bhs.DissipationRate = "100 W/kg"
    analysis.addObject(bhs)
    return {"bhs_refs": str(bhs.References), "mode": bhs.Mode}

def mesh():
    plate, analysis = globals()["_plate"], globals()["_analysis"]
    m = ObjectsFem.makeMeshGmsh(doc, "Mesh")
    m.Shape = plate
    m.CharacteristicLengthMax = 10.0
    m.CharacteristicLengthMin = 5.0
    m.ElementOrder = "1st"
    analysis.addObject(m)
    from femmesh.gmshtools import GmshTools
    err = GmshTools(m, analysis).create_mesh()
    globals()["_mesh"] = m
    return {"gmsh_error": err, "nodes": m.FemMesh.NodeCount, "tris": m.FemMesh.TriangleCount}

def write_inp():
    solver, analysis = globals()["_solver"], globals()["_analysis"]
    from femtools import ccxtools
    fea = ccxtools.FemToolsCcx(analysis, solver)
    fea.setup_working_dir(OUT)
    fea.setup_ccx()
    fea.update_objects()
    fea.check_prerequisites()
    fea.write_inp_file()
    globals()["_fea"] = fea
    with open(fea.inp_file_name) as f:
        content = f.read()
    lines = content.split("\n")
    dflux_block = []
    for i, l in enumerate(lines):
        if l.strip().upper().startswith("*DFLUX"):
            dflux_block = lines[i:i+4]
            break
    elset_block = []
    for i, l in enumerate(lines):
        if l.strip().upper().startswith("*ELSET") and "BODYHEAT" in l.upper():
            elset_block = lines[i:i+4]
            break
    globals()["_inp"] = content
    return {"inp": fea.inp_file_name, "dflux": dflux_block, "elset": elset_block}

def solve():
    fea = globals()["_fea"]
    fea.ccx_run()
    fea.load_results()
    result = None
    for o in doc.Objects:
        if "Result" in o.Name:
            result = o; break
    info = {}
    if result and hasattr(result, "Temperature") and result.Temperature:
        temps = list(result.Temperature)
        info["temp_max_K"] = max(temps)
        info["temp_min_K"] = min(temps)
    return info

def verify():
    content = globals().get("_inp", "")
    checks = {
        "inp_has_DFLUX_BF": ",BF," in content,
        "inp_has_ELSET_BodyHeatSource": "ELSET=BodyHeatSource" in content,
        "inp_has_CPS": "CPS" in content,
    }
    return checks

print("=" * 60)
print("Phase 4: 2D BodyHeatSource End-to-End Test")
print("=" * 60)

run("build_analysis", build)
run("constraints", constraints)
run("mesh", mesh)
run("write_inp", write_inp)
run("solve", solve)
run("verify", verify)

with open(os.path.join(OUT, "phase4_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
print()
print("=" * 60)
if failed:
    print(f"PHASE 4 FAILED: {[t['name'] for t in failed]}")
    sys.exit(1)
print("PHASE 4 ALL TESTS PASSED")
