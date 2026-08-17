"""
Phase 3b Test: 2D Contact end-to-end
上下两块矩形板，上板底边 Edge1(y=0) 为 slave，下板顶边 Edge4(y=0) 为 master，
上板施加向下集中力 -> 接触传力到下板支座。

几何:
  PlateTop: (0,0)-(100,4),  Edge1=底边(y=0)
  PlateBot: (0,-4)-(100,0), Edge4=顶边(y=0)
  注意 Part.makePlane 边编号: Edge1=左 Edge2=下 Edge3=右 Edge4=上
  PlateTop 由 makePlane(100,4) 得到: Edge1 是左边界... 需要实际验证
"""
import os, sys, json, traceback

import FreeCAD, Part, ObjectsFem
import Fem

OUT = r"C:\Users\16655\Desktop\FreeCAD\gap_evidence\ccx_2d_contact"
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

doc = FreeCAD.newDocument("Test2DContact")

def build():
    top = doc.addObject("Part::Feature", "PlateTop")
    top.Shape = Part.makePlane(100, 4)
    bot = doc.addObject("Part::Feature", "PlateBot")
    bot.Shape = Part.makePlane(100, 4, FreeCAD.Vector(0, -4, 0))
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
    globals()["_top"], globals()["_bot"] = top, bot
    globals()["_analysis"], globals()["_solver"] = analysis, solver
    # 验证边位置
    info = {}
    for ename in ["Edge1", "Edge2", "Edge3", "Edge4"]:
        e = top.Shape.getElement(ename)
        info[f"top_{ename}"] = [(v.Point.x, v.Point.y) for v in e.Vertexes]
    return info

def mesh_and_merge():
    analysis = globals()["_analysis"]
    import tempfile
    unv_files = []
    gmsh_objs = []
    for i, p in enumerate([globals()["_top"], globals()["_bot"]], 1):
        m = ObjectsFem.makeMeshGmsh(doc, f"MeshGmsh{i}")
        m.Shape = p
        m.CharacteristicLengthMax = 8.0
        m.CharacteristicLengthMin = 4.0
        m.ElementOrder = "1st"
        analysis.addObject(m)
        gmsh_objs.append(m)
        from femmesh.gmshtools import GmshTools
        err = GmshTools(m, analysis).create_mesh()
        if err:
            return {"error": f"mesh{i}: {err}"}
        unv = os.path.join(tempfile.gettempdir(), f"cplate{i}.unv")
        m.FemMesh.write(unv)
        unv_files.append(unv)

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
    node_count1 = len(n1) // 2

    def parse_elems(elines):
        parsed = []
        i = 0
        while i < len(elines):
            header = elines[i].split()
            if len(header) != 6:
                i += 1
                continue
            if header[1] == "11":
                i += 3
                continue
            conn = elines[i + 1].split()
            parsed.append((header, conn))
            i += 2
        return parsed

    elems1 = parse_elems(e1)
    elems2 = parse_elems(e2)

    merged = os.path.join(tempfile.gettempdir(), "cmerged.unv")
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

    mesh_obj = doc.addObject("Fem::FemMeshObject", "Mesh")
    mesh_obj.FemMesh = Fem.read(merged)
    analysis.addObject(mesh_obj)
    for m in gmsh_objs:
        analysis.removeObject(m)
    globals()["_mesh"] = mesh_obj
    fm = mesh_obj.FemMesh
    return {"merged_nodes": fm.NodeCount, "merged_tris": fm.TriangleCount}

def constraints():
    top, bot = globals()["_top"], globals()["_bot"]
    analysis = globals()["_analysis"]
    # 下板底边固定 (PlateBot Edge2 = 底边 y=-4)
    fix = ObjectsFem.makeConstraintFixed(doc, "Fixed")
    fix.References = [(bot, "Edge2")]
    analysis.addObject(fix)
    # 接触: slave=上板底边(Edge2), master=下板顶边(Edge4)
    contact = ObjectsFem.makeConstraintContact(doc, "Contact")
    contact.References = [(top, "Edge2"), (bot, "Edge4")]
    contact.FrictionCoefficient = 0.0
    analysis.addObject(contact)
    # 上板顶边施加向下压力
    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    pressure.References = [(top, "Edge4")]
    pressure.Pressure = "1 MPa"
    analysis.addObject(pressure)
    return {"contact_refs": str(contact.References)}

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
    cp_lines = [l for l in lines if l.strip().upper().startswith("*CONTACT PAIR")]
    si_lines = [l for l in lines if l.strip().upper().startswith("*SURFACE INTERACTION") or l.strip().upper().startswith("*SURFACE BEHAVIOR")]
    globals()["_inp"] = content
    return {"inp": fea.inp_file_name, "surfaces": surf_blocks, "contact_pair": cp_lines, "interaction": si_lines}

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
    lines = content.split("\n")
    dep_eles, ind_eles = set(), set()
    cur = None
    for l in lines:
        s = l.strip().upper()
        if s.startswith("*SURFACE") and "DEP" in s:
            cur = dep_eles
        elif s.startswith("*SURFACE") and "IND" in s:
            cur = ind_eles
        elif s.startswith("*"):
            cur = None
        elif cur is not None and "," in l:
            cur.add(l.split(",")[0].strip())
    checks = {
        "inp_has_SURFACE": "*SURFACE" in content,
        "inp_has_CONTACT_PAIR": "*CONTACT PAIR" in content,
        "inp_has_SURFACE_INTERACTION": "*SURFACE INTERACTION" in content,
        "dep_count": len(dep_eles),
        "ind_count": len(ind_eles),
        "dep_ind_disjoint": len(dep_eles & ind_eles) == 0 and len(dep_eles) > 0 and len(ind_eles) > 0,
    }
    return checks

print("=" * 60)
print("Phase 3b: 2D Contact End-to-End Test")
print("=" * 60)

run("build_analysis", build)
run("mesh_and_merge", mesh_and_merge)
run("constraints", constraints)
run("write_inp", write_inp)
run("solve", solve)
run("verify", verify)

with open(os.path.join(OUT, "phase3b_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False, default=str)

failed = [t for t in report["tests"] if t["status"] != "OK"]
print()
print("=" * 60)
if failed:
    print(f"PHASE 3b FAILED: {[t['name'] for t in failed]}")
    sys.exit(1)
print("PHASE 3b ALL TESTS PASSED")
