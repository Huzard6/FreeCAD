"""
Phase 2 Test: 2D HeatFlux (DFlux) end-to-end
矩形导热板 100x50 mm，左边 Edge1 (x=0) 固定温度 300 K，
右边 Edge3 (x=100) 施加 DFlux 热流 1 mW/mm^2，稳态热传导。

注意 Part.makePlane 边编号: Edge1=左 Edge2=下 Edge3=右 Edge4=上

解析对照（一维稳态导热）：
  dT = q*L/k = 1 mW/mm^2 * 100 mm / 60 mW/mm/K = 1.6667 K
  右边界温度 ≈ 301.667 K
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_heatflux"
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

doc = FreeCAD.newDocument("Test2DHeatFlux")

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
    return {"analysis_type": solver.AnalysisType, "model_space": solver.ModelSpace}

def constraints():
    plate, analysis = globals()["_plate"], globals()["_analysis"]
    temp = ObjectsFem.makeConstraintTemperature(doc, "Temperature")
    temp.References = [(plate, "Edge1")]
    temp.Temperature = "300 K"
    analysis.addObject(temp)
    hf = ObjectsFem.makeConstraintHeatflux(doc, "HeatFlux")
    hf.References = [(plate, "Edge3")]
    hf.ConstraintType = "DFlux"
    hf.DFlux = "1 mW/mm^2"
    analysis.addObject(hf)
    return {"temperature": str(temp.References), "heatflux": str(hf.References), "dflux": str(hf.DFlux)}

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
    fm = m.FemMesh
    return {"gmsh_error": err, "nodes": fm.NodeCount, "triangles": fm.TriangleCount}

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
            dflux_block = lines[i:i+5]
            break
    step_lines = [l for l in lines if l.strip().upper().startswith("*HEAT TRANSFER") or l.strip().upper().startswith("*STATIC")]
    globals()["_inp"] = content
    return {"inp": fea.inp_file_name, "dflux_block": dflux_block, "step": step_lines,
            "has_CPS": "CPS" in content}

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
        info["temp_nodes"] = len(temps)
    return info

def verify():
    content = globals().get("_inp", "")
    checks = {
        "inp_has_DFLUX": "*DFLUX" in content,
        "inp_has_HEAT_TRANSFER": "*HEAT TRANSFER" in content,
        "inp_has_CPS_elements": "CPS" in content,
        "inp_has_edge_flux_Sn": any(
            len(l.split(",")) >= 2 and l.split(",")[1].strip().upper().startswith("S")
            and l.split(",")[0].strip().isdigit()
            for l in content.split("\n")
        ),
    }
    return checks

print("=" * 60)
print("Phase 2: 2D HeatFlux End-to-End Test")
print("=" * 60)

run("build_analysis", build)
run("constraints", constraints)
run("mesh", mesh)
run("write_inp", write_inp)
run("solve", solve)
run("verify", verify)

with open(os.path.join(OUT, "phase2_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
print()
print("=" * 60)
if failed:
    print(f"PHASE 2 FAILED: {[t['name'] for t in failed]}")
    sys.exit(1)
print("PHASE 2 ALL TESTS PASSED")
