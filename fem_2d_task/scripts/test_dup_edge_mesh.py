"""测试 compound 重复边界的 gmsh 网格行为"""
import FreeCAD, Part, ObjectsFem

doc = FreeCAD.newDocument("DupEdgeTest")
p1 = Part.makePlane(50, 50)
p2 = Part.makePlane(50, 50, FreeCAD.Vector(50, 0, 0))
compound = Part.makeCompound([p1, p2])
print(f"compound: {len(compound.Faces)} faces, {len(compound.Edges)} edges")

feat = doc.addObject("Part::Feature", "Plates")
feat.Shape = compound

analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
m = ObjectsFem.makeMeshGmsh(doc, "Mesh")
m.Shape = feat
m.CharacteristicLengthMax = 10.0
m.CharacteristicLengthMin = 5.0
m.ElementOrder = "1st"
analysis.addObject(m)

from femmesh.gmshtools import GmshTools
err = GmshTools(m, analysis).create_mesh()
print(f"gmsh error: '{err}'")
fm = m.FemMesh
print(f"nodes: {fm.NodeCount}, tris: {fm.TriangleCount}")

# 检查 x=50 边界上的节点是否重复
nodes = fm.Nodes
b_nodes = sorted([nid for nid in nodes if abs(nodes[nid].x - 50.0) < 0.01],
                 key=lambda n: (nodes[n].y, n))
coords = {}
for nid in b_nodes:
    key = round(nodes[nid].y, 4)
    coords.setdefault(key, []).append(nid)
dups = {k: v for k, v in coords.items() if len(v) > 1}
print(f"boundary nodes: {len(b_nodes)}, duplicated coords: {len(dups)}")
for k, v in list(dups.items())[:6]:
    print(f"  y={k}: nodes {v}")

# 测试 getNodesByEdge 对 p1.Edge3 / p2.Edge1 的区分
e1r = p1.Edges[2]  # Edge3 of plate1
e2l = p2.Edges[0]  # Edge1 of plate2
n1 = fm.getNodesByEdge(e1r)
n2 = fm.getNodesByEdge(e2l)
print(f"plate1.Edge3 nodes: {sorted(n1)}")
print(f"plate2.Edge1 nodes: {sorted(n2)}")
print(f"overlap: {sorted(set(n1) & set(n2))}")
