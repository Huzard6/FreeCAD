"""
Baseline 2D End-to-End Test
在 Base Version 上完成 [几何 -> 网格 -> Constraint -> CCX Writer] 全链路，
检查生成的 .inp 中是否含预期的 2D 载荷/约束关键字。

预期缺口：writer 可能：
  - 忽略 Edge 引用（不写出 *DLOAD/*DFLUX）
  - 使用错误的关键字（比如 *DLOAD P 而不是 EDNOR）
  - 使用错误的元素维度（S 类型 vs B 类型）
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem
import Fem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence"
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
    if e['error']: print(f"  ERROR: {e['error']}")
    for k,v in e["info"].items():
        s = str(v); print(f"  {k}: {s[:200]}")
    return e

# 全局状态
doc = FreeCAD.newDocument("Test2DFullChain")

# =============================================================
# 1. 2D 板 + FEM Analysis + Material + Solver
# =============================================================
def build_2d_analysis():
    face = Part.makePlane(100, 50)  # 100 x 50 mm
    plate = doc.addObject("Part::Feature", "Plate")
    plate.Shape = face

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
    }
    analysis.addObject(mat)

    globals()["_plate"] = plate
    globals()["_analysis"] = analysis
    globals()["_solver"] = solver
    return {"shape_type": plate.Shape.ShapeType, "faces": len(plate.Shape.Faces), "edges": len(plate.Shape.Edges)}

# =============================================================
# 2. 固定 + Pressure Edge
# =============================================================
def add_constraints_2d():
    plate = globals()["_plate"]
    analysis = globals()["_analysis"]

    fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
    fix.References = [(plate, "Edge4")]  # 左边界固定
    analysis.addObject(fix)

    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    pressure.References = [(plate, "Edge2")]  # 右边界压力
    pressure.Pressure = 1.0  # 1 MPa
    pressure.Reversed = False
    analysis.addObject(pressure)

    return {"fix_refs": str(fix.References), "pressure_refs": str(pressure.References)}

# =============================================================
# 3. 二维网格生成（Gmsh）
# =============================================================
def create_mesh_2d():
    plate = globals()["_plate"]
    analysis = globals()["_analysis"]

    mesh = ObjectsFem.makeMeshGmsh(doc, "Mesh")
    # MeshGmsh 属性名可能不同，试探
    props = [p for p in mesh.PropertiesList]
    globals()["_mesh_props"] = props

    # 找出连接几何的属性
    part_prop = None
    for cand in ("Part", "Shape", "Base", "Source"):
        if cand in props:
            part_prop = cand; break

    if part_prop:
        setattr(mesh, part_prop, plate)

    # 尝试 2D 单元阶次
    if "ElementDimension" in props:
        mesh.ElementDimension = "2D"
    if "ElementOrder" in props:
        mesh.ElementOrder = "1st"
    if "CharacteristicLengthMax" in props:
        mesh.CharacteristicLengthMax = 10.0
    if "CharacteristicLengthMin" in props:
        mesh.CharacteristicLengthMin = 5.0

    analysis.addObject(mesh)
    globals()["_mesh"] = mesh

    # 使用 Gmsh 生成网格
    from femmesh.gmshtools import GmshTools
    gm = GmshTools(mesh, analysis)
    error = gm.create_mesh()

    fem_mesh = mesh.FemMesh if hasattr(mesh, "FemMesh") else None

    info = {
        "part_prop_used": part_prop,
        "mesh_props": props[:20],
        "gmsh_error": error,
    }
    if fem_mesh:
        info["node_count"] = fem_mesh.NodeCount
        info["edge_count"] = fem_mesh.EdgeCount
        info["face_count"] = fem_mesh.FaceCount
        info["volume_count"] = fem_mesh.VolumeCount
        info["triangle_count"] = fem_mesh.TriangleCount
        info["tetra_count"] = fem_mesh.TetraCount
        info["quadrangle_count"] = fem_mesh.QuadrangleCount
    return info

# =============================================================
# 4. 运行 CCX Writer 生成 .inp
# =============================================================
def write_ccx_inp():
    solver = globals()["_solver"]
    analysis = globals()["_analysis"]

    # 使用 CalculiX ccxtools
    from femtools import ccxtools
    fea = ccxtools.FemToolsCcx(analysis, solver)
    fea.setup_working_dir(OUT + r"\ccx_2d_pressure")
    fea.setup_ccx()  # 找到 ccx exe
    fea.update_objects()
    fea.check_prerequisites()
    fea.write_inp_file()

    inp_path = None
    for f in os.listdir(fea.working_dir):
        if f.endswith(".inp"):
            inp_path = os.path.join(fea.working_dir, f)
            break
    return {"working_dir": fea.working_dir, "inp_file": inp_path}

# =============================================================
# 5. 分析 .inp 内容 —— 关键：这里能看到缺口
# =============================================================
def analyze_inp():
    inp_path = None
    for e in report["tests"]:
        if e["name"] == "write_ccx_inp" and e["status"] == "OK":
            inp_path = e["info"].get("inp_file")
    if not inp_path or not os.path.exists(inp_path):
        return {"error": "no inp file"}

    with open(inp_path) as f:
        content = f.read()

    # 检查关键字
    keywords = {
        "*ELEMENT_TYPE": None,
        "*DLOAD": "*DLOAD" in content,
        "*CLOAD": "*CLOAD" in content,
        "*DFLUX": "*DFLUX" in content,
        "*FILM": "*FILM" in content,
        "*BOUNDARY": "*BOUNDARY" in content,
        "*STATIC": "*STATIC" in content,
        "*CONTACT": "*CONTACT" in content or "CONTACT PAIR" in content,
        "*TIE": "*TIE" in content,
    }
    # 提取所有 *ELEMENT 行
    element_lines = [l.strip() for l in content.split("\n") if l.strip().upper().startswith("*ELEMENT")]
    # 提取所有 *SURFACE / *ELSET 定义
    surfaces = [l.strip() for l in content.split("\n") if l.strip().upper().startswith("*SURFACE")]
    elsets = [l.strip() for l in content.split("\n") if l.strip().upper().startswith("*ELSET")]

    return {
        "inp_size_bytes": len(content),
        "keywords_found": keywords,
        "element_type_lines": element_lines,
        "surface_defs": surfaces[:10],
        "elset_defs": elsets[:10],
        "has_S3_or_S4_shell": "S3" in content or "S4" in content or "CPS" in content or "CPE" in content,
        "has_C3D_solid": "C3D" in content,
        "first_500_chars": content[:500],
    }

# =============================================================
# 运行
# =============================================================
print("="*60)
print("Baseline 2D FEM End-to-End Test")
print("="*60)

run("build_2d_analysis", build_2d_analysis)
run("add_constraints_2d", add_constraints_2d)
run("create_mesh_2d", create_mesh_2d)
run("write_ccx_inp", write_ccx_inp)
run("analyze_inp", analyze_inp)

# 保存报告
with open(os.path.join(OUT, "baseline_e2e_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

print()
print("=" * 60)
print(f"Report: {os.path.join(OUT, 'baseline_e2e_report.json')}")
print("=" * 60)
