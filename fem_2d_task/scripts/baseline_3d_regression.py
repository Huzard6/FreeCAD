"""
3D FEM Regression Baseline
在 Base Version 上运行三维 Pressure + CalculiX 求解案例，
保存 .inp 文件和结果作为回归基准，防止后续修改破坏三维行为。
"""
import os, sys, json, traceback, subprocess

import FreeCAD, Part, ObjectsFem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_3d_baseline"
os.makedirs(OUT, exist_ok=True)

print("=" * 60)
print("3D FEM Regression Baseline")
print("=" * 60)

doc = FreeCAD.newDocument("Test3D")

# 3D 立方体 100 x 50 x 10 mm
box = Part.makeBox(100, 50, 10)
block = doc.addObject("Part::Feature", "Block")
block.Shape = box

analysis = ObjectsFem.makeAnalysis(doc, "Analysis")

solver = ObjectsFem.makeSolverCalculiXCcxTools(doc, "Solver")
solver.AnalysisType = "static"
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

# 固定 Face1（x=0 一侧）
fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
fix.References = [(block, "Face1")]  # x=0 一侧
analysis.addObject(fix)

# 对 Face2（x=100 一侧）施加压力
pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
pressure.References = [(block, "Face2")]  # x=100
pressure.Pressure = "1 MPa"
pressure.Reversed = False
analysis.addObject(pressure)

# 网格
mesh = ObjectsFem.makeMeshGmsh(doc, "Mesh")
mesh.Shape = block
mesh.CharacteristicLengthMax = 15.0
mesh.CharacteristicLengthMin = 5.0
mesh.ElementOrder = "1st"
analysis.addObject(mesh)

from femmesh.gmshtools import GmshTools
gm = GmshTools(mesh, analysis)
err = gm.create_mesh()
print(f"[Mesh] nodes={mesh.FemMesh.NodeCount}, tetras={mesh.FemMesh.TetraCount}, faces={mesh.FemMesh.FaceCount}")

# 运行 CCX
from femtools import ccxtools
fea = ccxtools.FemToolsCcx(analysis, solver)
fea.setup_working_dir(OUT)
fea.setup_ccx()
fea.update_objects()
fea.check_prerequisites()

fea.write_inp_file()
print(f"[Inp] written to: {fea.inp_file_name}")

# 分析 .inp 内容
with open(fea.inp_file_name) as f:
    inp_content = f.read()

# 找到关键关键字位置
report = {
    "inp_file": fea.inp_file_name,
    "inp_size_bytes": len(inp_content),
    "mesh": {
        "nodes": mesh.FemMesh.NodeCount,
        "tetras": mesh.FemMesh.TetraCount,
        "triangles": mesh.FemMesh.TriangleCount,
        "volumes": mesh.FemMesh.VolumeCount,
        "faces": mesh.FemMesh.FaceCount,
    },
    "keywords_found": {
        "*BOUNDARY": inp_content.count("*BOUNDARY"),
        "*DLOAD": inp_content.count("*DLOAD"),
        "*STATIC": inp_content.count("*STATIC"),
        "*STEP": inp_content.count("*STEP"),
        "*ELEMENT_C3D": "C3D" in inp_content,
        "*ELEMENT_CPS": "CPS" in inp_content,
        "*ELEMENT_CPE": "CPE" in inp_content,
    },
    # 找出 DLOAD 后面的 3 行
    "dload_lines": [],
    "element_type_lines": [],
}

lines = inp_content.split("\n")
for i, l in enumerate(lines):
    if l.strip().upper().startswith("*DLOAD"):
        report["dload_lines"].extend(lines[i:i+3])
    if l.strip().upper().startswith("*ELEMENT") and "TYPE=" in l.upper():
        report["element_type_lines"].append(l)

# 尝试求解（可选）
try:
    fea.ccx_run()
    fea.load_results()
    # 读取 result
    result = None
    for o in doc.Objects:
        if o.TypeId.startswith("Fem::FemResultObject") or "Result" in o.Name:
            result = o
            break
    if result:
        stats = {}
        if hasattr(result, "Stats") and result.Stats:
            stats["Stats"] = list(result.Stats)
        if hasattr(result, "DisplacementLengths") and result.DisplacementLengths:
            dls = list(result.DisplacementLengths)
            stats["disp_max"] = max(dls) if dls else 0
            stats["disp_count"] = len(dls)
        if hasattr(result, "vonMises") and result.vonMises:
            vm = list(result.vonMises)
            stats["vonMises_max"] = max(vm) if vm else 0
        report["results"] = stats
        report["result_class"] = result.TypeId
except Exception as e:
    report["solve_error"] = f"{type(e).__name__}: {e}"

# 保存
with open(os.path.join(OUT, "baseline_3d_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

print()
print(f"Report saved: {os.path.join(OUT, 'baseline_3d_report.json')}")
for k, v in report.items():
    if not isinstance(v, (list, dict)):
        print(f"  {k}: {v}")
print()
print("Keywords:")
for k, v in report["keywords_found"].items():
    print(f"  {k}: {v}")
print()
print("DLOAD lines:")
for l in report["dload_lines"][:6]:
    print(f"  {l}")
print()
print("Element type lines:")
for l in report["element_type_lines"]:
    print(f"  {l}")
if "results" in report:
    print()
    print("Solve results:")
    for k, v in report["results"].items():
        print(f"  {k}: {v}")
