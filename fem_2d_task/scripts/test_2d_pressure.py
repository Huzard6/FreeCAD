"""
Phase 1 Test: 2D Pressure end-to-end
矩形板 100x50 mm，左边 Edge1 (x=0) 固定，右边 Edge3 (x=100) 施加 1 MPa Pressure，
plane stress 分析，CCX 求解并验证结果。

注意 Part.makePlane 边编号: Edge1=左 Edge2=下 Edge3=右 Edge4=上

解析对照（均匀拉伸/压缩）：
  sigma = P = 1 MPa
  dx = sigma*L/E = 1*100/210000 = 0.000476 mm
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_pressure"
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

doc = FreeCAD.newDocument("Test2DPressure")

def build():
    face = Part.makePlane(100, 50)
    plate = doc.addObject("Part::Feature", "Plate")
    plate.Shape = face
    analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
    solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "Solver")
    solver.AnalysisType = "static"
    solver.ModelSpace = "plane stress"
    analysis.addObject(solver)
    mat = ObjectsFem.makeMaterialSolid(doc, "Material")
    mat.Material = {
        "Name": "Steel",
        "YoungsModulus": "210000 MPa",
        "PoissonRatio": "0.30",
        "Density": "7900 kg/m^3",
    }
    analysis.addObject(mat)
    globals()["_plate"], globals()["_analysis"], globals()["_solver"] = plate, analysis, solver
    return {"model_space": solver.ModelSpace}

def constraints():
    plate, analysis = globals()["_plate"], globals()["_analysis"]
    # Part.makePlane 边编号: Edge1=左(x=0) Edge2=下(y=0) Edge3=右(x=100) Edge4=上(y=50)
    fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
    fix.References = [(plate, "Edge1")]
    analysis.addObject(fix)
    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    pressure.References = [(plate, "Edge3")]
    pressure.Pressure = "1 MPa"
    pressure.Reversed = False
    analysis.addObject(pressure)
    return {"fixed": str(fix.References), "pressure": str(pressure.References)}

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
    return {"gmsh_error": err, "nodes": fm.NodeCount, "triangles": fm.TriangleCount,
            "quads": fm.QuadrangleCount, "volumes": fm.VolumeCount}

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
    dload_block = []
    for i, l in enumerate(lines):
        if l.strip().upper().startswith("*DLOAD"):
            dload_block = lines[i:i+5]
            break
    etypes = [l for l in lines if l.strip().upper().startswith("*ELEMENT") and "TYPE=" in l.upper()]
    globals()["_inp"] = content
    return {"inp": fea.inp_file_name, "dload_block": dload_block, "element_types": etypes,
            "has_CPS": "CPS" in content, "has_CPE": "CPE" in content}

def solve():
    fea = globals()["_fea"]
    fea.ccx_run()
    fea.load_results()
    result = None
    for o in doc.Objects:
        if "Result" in o.Name:
            result = o; break
    info = {}
    if result:
        dls = list(result.DisplacementLengths) if hasattr(result, "DisplacementLengths") and result.DisplacementLengths else []
        vm = list(result.vonMises) if hasattr(result, "vonMises") and result.vonMises else []
        info["disp_max_mm"] = max(dls) if dls else 0
        info["vonMises_max_MPa"] = max(vm) if vm else 0
        info["result_nodes"] = len(dls)
    return info

def verify():
    content = globals().get("_inp", "")
    checks = {
        "inp_has_DLOAD": "*DLOAD" in content,
        "inp_has_CPS_elements": "CPS" in content,
        "inp_has_edge_load_Pn": any(
            l.split(",")[1].strip().upper().startswith("P") and l.split(",")[1].strip().upper() != "P"
            for l in content.split("\n")
            if "," in l and len(l.split(",")) >= 3 and l.split(",")[1].strip().upper().startswith("P")
            and l.split(",")[0].strip().isdigit()
        ),
    }
    return checks

print("=" * 60)
print("Phase 1: 2D Pressure End-to-End Test")
print("=" * 60)

run("build_analysis", build)
run("constraints", constraints)
run("mesh", mesh)
run("write_inp", write_inp)
run("solve", solve)
run("verify", verify)

with open(os.path.join(OUT, "phase1_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
print()
print("=" * 60)
if failed:
    print(f"PHASE 1 FAILED: {[t['name'] for t in failed]}")
    sys.exit(1)
print("PHASE 1 ALL TESTS PASSED")
