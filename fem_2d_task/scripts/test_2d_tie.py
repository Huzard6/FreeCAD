"""
Phase 3a Test: 2D Tie end-to-end (非协调网格版)
两块相邻矩形板分别划网格（不同密度 -> 边界节点不重合），
UNV 文本级合并为单一 FemMesh，接触边用 Tie 绑定。

几何:
  Plate1: (0,0)-(50,50),  Edge3=右边界(x=50) -> Tie slave
  Plate2: (50,0)-(100,50), Edge1=左边界(x=50) -> Tie master
  Plate1 Edge1 (x=0) 固定, Plate2 Edge3 (x=100) 压力
"""
import os, sys, json, traceback, tempfile

import FreeCAD, Part, ObjectsFem
import Fem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_tie"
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

doc = FreeCAD.newDocument("Test2DTie")

def build():
    p1 = doc.addObject("Part::Feature", "Plate1")
    p1.Shape = Part.makePlane(50, 50)
    p2 = doc.addObject("Part::Feature", "Plate2")
    p2.Shape = Part.makePlane(50, 50, FreeCAD.Vector(50, 0, 0))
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
    globals()["_p1"], globals()["_p2"] = p1, p2
    globals()["_analysis"], globals()["_solver"] = analysis, solver
    return {"ok": True}

def mesh_and_merge():
    """分别网格化两块板，UNV 合并"""
    analysis = globals()["_analysis"]
    unv_files = []
    gmsh_objs = []
    for i, p in enumerate([globals()["_p1"], globals()["_p2"]], 1):
        m = ObjectsFem.makeMeshGmsh(doc, f"MeshGmsh{i}")
        m.Shape = p
        # 不同密度 -> 非协调边界
        m.CharacteristicLengthMax = 12.0 if i == 1 else 8.0
        m.CharacteristicLengthMin = 6.0 if i == 1 else 4.0
        m.ElementOrder = "1st"
        analysis.addObject(m)
        gmsh_objs.append(m)
        from femmesh.gmshtools import GmshTools
        err = GmshTools(m, analysis).create_mesh()
        if err:
            return {"error": f"mesh{i}: {err}"}
        unv = os.path.join(tempfile.gettempdir(), f"plate{i}.unv")
        m.FemMesh.write(unv)
        unv_files.append(unv)

    # UNV 合并：提取 2411(节点)/2412(单元)块，重编号后拼接
    def parse_unv(path):
        with open(path) as f:
            text = f.read()
        nodes, elems = [], []
        blocks = text.split("    -1")
        for b in blocks:
            lines = [l for l in b.split("\n") if l.strip()]
            if not lines:
                continue
            if lines[0].strip() == "2411":
                nodes = lines[1:]
            elif lines[0].strip() == "2412":
                elems = lines[1:]
        return nodes, elems

    n1, e1 = parse_unv(unv_files[0])
    n2, e2 = parse_unv(unv_files[1])

    # 节点行格式: "id  export_coord_sys  coord_sys  color" + 坐标行
    node_count1 = len(n1) // 2
    node_count2 = len(n2) // 2

    # 解析单元行: 每单元 2 行: "id fe_descriptor physical_prop mat_prop color n_nodes" + 节点连接行
    def parse_elems(elines):
        # UNV 2412: type 11 (beam) = 3 行, type 41 (tria) / 42 (quad) = 2 行
        parsed = []
        i = 0
        while i < len(elines):
            header = elines[i].split()
            if len(header) != 6:
                i += 1
                continue
            fe_type = header[1]
            if fe_type == "11":
                i += 3
                continue  # 跳过梁单元（边界线单元）
            conn = elines[i + 1].split()
            parsed.append((header, conn))
            i += 2
        return parsed

    elems1 = parse_elems(e1)
    elems2 = parse_elems(e2)

    # 写合并 UNV
    merged = os.path.join(tempfile.gettempdir(), "merged.unv")
    with open(merged, "w") as f:
        f.write("    -1\n  2411\n")
        nid = 0
        for lines in (n1, n2):
            for j in range(0, len(lines), 2):
                nid += 1
                f.write(f"{nid:10d}         1         1        11\n")
                f.write(lines[j + 1] + "\n")
        f.write("    -1\n    -1\n  2412\n")
        eid = 0
        for elems, offset in ((elems1, 0), (elems2, node_count1)):
            for header, conn in elems:
                eid += 1
                n_nodes = header[5]
                f.write(f"{eid:10d}{header[1]:>10s}{header[2]:>10s}{header[3]:>10s}{header[4]:>10s}{n_nodes:>10s}\n")
                new_conn = [str(int(c) + offset) for c in conn]
                for k in range(0, len(new_conn), 8):
                    f.write(" ".join(f"{c:>10s}" for c in new_conn[k:k+8]) + "\n")
        f.write("    -1\n")

    # 读回合并网格
    mesh_obj = doc.addObject("Fem::FemMeshObject", "Mesh")
    mesh_obj.FemMesh = Fem.read(merged)
    analysis.addObject(mesh_obj)
    # 从 analysis 移除 Gmsh 网格对象（get_mesh_to_solve 只允许一个网格）
    for m in gmsh_objs:
        analysis.removeObject(m)
    globals()["_mesh"] = mesh_obj
    fm = mesh_obj.FemMesh
    return {
        "plate1_nodes": node_count1, "plate2_nodes": node_count2,
        "merged_nodes": fm.NodeCount, "merged_tris": fm.TriangleCount,
    }

def constraints():
    p1, p2 = globals()["_p1"], globals()["_p2"]
    analysis = globals()["_analysis"]
    fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
    fix.References = [(p1, "Edge1")]
    analysis.addObject(fix)
    tie = ObjectsFem.makeConstraintTie(doc, "Tie")
    tie.References = [(p1, "Edge3"), (p2, "Edge1")]
    tie.Tolerance = "2.0 mm"
    analysis.addObject(tie)
    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    pressure.References = [(p2, "Edge3")]
    pressure.Pressure = "1 MPa"
    analysis.addObject(pressure)
    return {"tie_refs": str(tie.References)}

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
    surf_blocks = []
    for i, l in enumerate(lines):
        if l.strip().upper().startswith("*SURFACE"):
            surf_blocks.extend(lines[i:i+6])
    tie_lines = [l for l in lines if l.strip().upper().startswith("*TIE")]
    globals()["_inp"] = content
    return {"inp": fea.inp_file_name, "surfaces": surf_blocks, "tie": tie_lines}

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
    return info

def verify():
    content = globals().get("_inp", "")
    # 提取 SURFACE 块元素集合，检查 slave/master 不同
    lines = content.split("\n")
    dep_eles, ind_eles = set(), set()
    cur = None
    for l in lines:
        s = l.strip().upper()
        if s.startswith("*SURFACE") and "TIE_DEP" in s:
            cur = dep_eles
        elif s.startswith("*SURFACE") and "TIE_IND" in s:
            cur = ind_eles
        elif s.startswith("*"):
            cur = None
        elif cur is not None and "," in l:
            cur.add(l.split(",")[0].strip())
    checks = {
        "inp_has_SURFACE": "*SURFACE" in content,
        "inp_has_TIE": "*TIE" in content,
        "dep_elements": sorted(dep_eles),
        "ind_elements": sorted(ind_eles),
        "dep_ind_disjoint": len(dep_eles & ind_eles) == 0 and len(dep_eles) > 0 and len(ind_eles) > 0,
    }
    return checks

print("=" * 60)
print("Phase 3a: 2D Tie End-to-End Test (nonconforming mesh)")
print("=" * 60)

run("build_analysis", build)
run("mesh_and_merge", mesh_and_merge)
run("constraints", constraints)
run("write_inp", write_inp)
run("solve", solve)
run("verify", verify)

with open(os.path.join(OUT, "phase3a_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
print()
print("=" * 60)
if failed:
    print(f"PHASE 3a FAILED: {[t['name'] for t in failed]}")
    sys.exit(1)
print("PHASE 3a ALL TESTS PASSED")
