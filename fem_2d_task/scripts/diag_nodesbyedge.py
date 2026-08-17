"""诊断 getNodesByEdge 在 2D 网格上的行为"""
import FreeCAD, Part, ObjectsFem

doc = FreeCAD.newDocument("Diag")
face = Part.makePlane(100, 50)
plate = doc.addObject("Part::Feature", "Plate")
plate.Shape = face

mesh = ObjectsFem.makeMeshGmsh(doc, "Mesh")
mesh.Shape = plate
mesh.CharacteristicLengthMax = 10.0
mesh.CharacteristicLengthMin = 5.0
mesh.ElementOrder = "1st"

from femmesh.gmshtools import GmshTools
err = GmshTools(mesh, doc.addObject("Fem::FemAnalysis", "Analysis") if False else None).create_mesh() if False else None

# 简化：直接用 analysis 走正常流程
analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
analysis.addObject(mesh)
err = GmshTools(mesh, analysis).create_mesh()
print(f"gmsh error: '{err}'")

fm = mesh.FemMesh
print(f"nodes: {fm.NodeCount}, faces: {fm.FaceCount}")

# 打印所有 Edge 名字与几何
for ename in ["Edge1", "Edge2", "Edge3", "Edge4"]:
    e = plate.Shape.getElement(ename)
    p1, p2 = e.Vertexes[0].Point, e.Vertexes[-1].Point
    print(f"{ename}: ({p1.x:.0f},{p1.y:.0f}) -> ({p2.x:.0f},{p2.y:.0f})")

# 对每条 Edge 调 getNodesByEdge
for ename in ["Edge1", "Edge2", "Edge3", "Edge4"]:
    e = plate.Shape.getElement(ename)
    nodes = fm.getNodesByEdge(e)
    coords = sorted([(nid, fm.Nodes[nid]) for nid in nodes], key=lambda t: (t[1].y, t[1].x))
    cstr = ", ".join(f"{nid}:({c.x:.0f},{c.y:.0f})" for nid, c in coords[:8])
    print(f"getNodesByEdge({ename}) -> {len(nodes)} nodes: {cstr}")
