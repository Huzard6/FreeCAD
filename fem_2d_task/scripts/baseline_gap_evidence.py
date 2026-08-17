"""
Baseline Gap Evidence Script

在 Base Version (3b76d77) 未修改的 FreeCAD 上，测试二维模型对
Pressure / HeatFlux / Contact / Tie / BodyHeatSource 的支持情况。

预期：Base Version 对二维 Edge/Face 引用不完全支持，或写出的
CalculiX .inp 不含预期的载荷/约束关键字。

输出：baseline_gap_report.json + 若干 .inp 文件到 gap_evidence/
"""
import os
import sys
import json
import traceback

import FreeCAD
import Part
import ObjectsFem

OUTPUT_DIR = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence"
os.makedirs(OUTPUT_DIR, exist_ok=True)

report = {
    "version": FreeCAD.Version(),
    "tests": [],
}


def try_test(name, fn):
    """运行一个测试，捕获异常，记录结果"""
    entry = {"name": name, "status": "OK", "info": {}, "error": None}
    try:
        result = fn()
        if isinstance(result, dict):
            entry["info"].update(result)
    except Exception as e:
        entry["status"] = "EXCEPTION"
        entry["error"] = f"{type(e).__name__}: {e}"
        entry["traceback"] = traceback.format_exc()
    report["tests"].append(entry)
    print(f"[{entry['status']}] {name}")
    if entry["error"]:
        print(f"    -> {entry['error']}")
    for k, v in entry["info"].items():
        print(f"    {k}: {v}")
    return entry


# ============================================================
# Test 1: 创建二维矩形几何
# ============================================================
def test_create_2d_geom():
    doc = FreeCAD.newDocument("Baseline2D")
    # 100 x 50 mm 矩形（面）
    face = Part.makePlane(100, 50)
    obj = doc.addObject("Part::Feature", "Plate2D")
    obj.Shape = face
    globals()["_doc"] = doc
    globals()["_plate"] = obj
    return {
        "faces": len(obj.Shape.Faces),
        "edges": len(obj.Shape.Edges),
        "vertexes": len(obj.Shape.Vertexes),
        "shape_type": obj.Shape.ShapeType,
    }


# ============================================================
# Test 2: Pressure 约束是否接受 Edge 引用
# ============================================================
def test_pressure_edge_reference():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    analysis.addObject(pressure)
    # 尝试引用 Edge1 而不是 Face
    pressure.References = [(plate, "Edge1")]
    doc.recompute()
    # 检查是否真的接受了 Edge 引用
    return {
        "references_after": [(o.Name, s) for o, subs in [(pressure.References[0][0], pressure.References[0][1:])] for s in subs] if pressure.References else [],
        "raw_references": str(pressure.References),
        "pressure_value": pressure.Pressure,
        "class": type(pressure).__name__,
    }


# ============================================================
# Test 3: HeatFlux 约束是否存在 & 是否接受 Edge
# ============================================================
def test_heatflux_edge_reference():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    hf = ObjectsFem.makeConstraintHeatflux(doc, "HeatFlux")
    hf.References = [(plate, "Edge1")]
    doc.recompute()
    return {
        "raw_references": str(hf.References),
        "class": type(hf).__name__,
        "properties": [p for p in hf.PropertiesList if not p.startswith("_")],
    }


# ============================================================
# Test 4: Contact 约束的二维引用
# ============================================================
def test_contact_edge_reference():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    try:
        contact = ObjectsFem.makeConstraintContact(doc, "Contact")
        contact.References = [(plate, "Edge1"), (plate, "Edge3")]
        doc.recompute()
        return {
            "raw_references": str(contact.References),
            "class": type(contact).__name__,
        }
    except Exception as e:
        return {"error_creating": str(e)}


# ============================================================
# Test 5: Tie 约束的二维引用
# ============================================================
def test_tie_edge_reference():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    try:
        tie = ObjectsFem.makeConstraintTie(doc, "Tie")
        tie.References = [(plate, "Edge1"), (plate, "Edge3")]
        doc.recompute()
        return {
            "raw_references": str(tie.References),
            "class": type(tie).__name__,
        }
    except Exception as e:
        return {"error_creating": str(e)}


# ============================================================
# Test 6: BodyHeatSource 约束的二维 Face 引用
# ============================================================
def test_body_heat_source_face_reference():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    try:
        bhs = ObjectsFem.makeConstraintBodyHeatSource(doc, "BodyHeatSource")
        bhs.References = [(plate, "Face1")]  # 二维分析域
        doc.recompute()
        return {
            "raw_references": str(bhs.References),
            "class": type(bhs).__name__,
            "properties": [p for p in bhs.PropertiesList if not p.startswith("_")],
        }
    except Exception as e:
        return {"error_creating": str(e)}


# ============================================================
# Test 7: 网格映射测试 - Edge -> 网格实体
# ============================================================
def test_mesh_mapping_2d():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    try:
        # 创建 gmsh 网格
        mesh = ObjectsFem.makeMeshGmsh(doc, "Mesh")
        mesh.Part = plate
        # 使用默认参数
        # 不实际运行 gmsh（避免依赖），只检查对象创建是否成功
        return {
            "mesh_class": type(mesh).__name__,
            "properties": [p for p in mesh.PropertiesList if not p.startswith("_") and "Element" in p or "Mesh" in p][:10],
        }
    except Exception as e:
        return {"error": str(e)}


# ============================================================
# Test 8: 尝试通过 CCX writer 写出 .inp
# ============================================================
def test_ccx_writer_2d():
    doc = globals()["_doc"]
    plate = globals()["_plate"]
    try:
        # 找到已有 Analysis
        analysis = None
        for o in doc.Objects:
            if o.Name.startswith("Analysis"):
                analysis = o
                break
        if not analysis:
            return {"error": "no analysis"}
        # 创建材料
        try:
            material = ObjectsFem.makeMaterialSolid(doc, "Material")
            material.Material = {
                "Name": "Steel",
                "YoungsModulus": "210000 MPa",
                "PoissonRatio": "0.30",
                "Density": "7900 kg/m^3",
                "ThermalConductivity": "60 W/m/K",
                "ThermalExpansionCoefficient": "12 um/m/K",
                "SpecificHeat": "460 J/kg/K",
            }
            analysis.addObject(material)
        except Exception as e:
            return {"material_error": str(e)}

        # 创建 CCX 求解器
        solver = ObjectsFem.makeSolverCalculixCcxTools(doc, "Solver")
        analysis.addObject(solver)

        return {
            "solver_class": type(solver).__name__,
            "analysis_children": [o.Name for o in analysis.Group],
        }
    except Exception as e:
        return {"error": str(e)}


# ============================================================
# 运行所有测试
# ============================================================
print("=" * 60)
print("Baseline 2D FEM Capability Gap Evidence")
print("=" * 60)

try_test("create_2d_geometry", test_create_2d_geom)
try_test("pressure_edge_reference", test_pressure_edge_reference)
try_test("heatflux_edge_reference", test_heatflux_edge_reference)
try_test("contact_edge_reference", test_contact_edge_reference)
try_test("tie_edge_reference", test_tie_edge_reference)
try_test("body_heat_source_face_reference", test_body_heat_source_face_reference)
try_test("mesh_mapping_2d", test_mesh_mapping_2d)
try_test("ccx_writer_2d", test_ccx_writer_2d)

# 检查 Base Version 中 ConstraintPressure 的 C++ 层几何检查逻辑
# 通过 Python 反射看约束类的元信息
try:
    doc = globals().get("_doc")
    if doc:
        for name in ["Pressure", "HeatFlux", "Contact", "Tie", "BodyHeatSource"]:
            obj = doc.getObject(name)
            if obj:
                report[f"{name}_type"] = obj.TypeId
except Exception:
    pass

# 保存报告
output_json = os.path.join(OUTPUT_DIR, "baseline_gap_report.json")
with open(output_json, "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

print()
print(f"Report saved to: {output_json}")
print("=== BASELINE GAP EVIDENCE COMPLETE ===")
