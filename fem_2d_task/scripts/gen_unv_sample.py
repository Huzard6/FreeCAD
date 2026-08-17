import FreeCAD, Part, ObjectsFem
doc = FreeCAD.newDocument("T")
feat = doc.addObject("Part::Feature", "P")
feat.Shape = Part.makePlane(20, 20)
analysis = ObjectsFem.makeAnalysis(doc, "Analysis")
m = ObjectsFem.makeMeshGmsh(doc, "Mesh")
m.Shape = feat
m.CharacteristicLengthMax = 10.0
m.ElementOrder = "1st"
analysis.addObject(m)
from femmesh.gmshtools import GmshTools
GmshTools(m, analysis).create_mesh()
import glob, shutil, os
# ??? unv
print("FemMesh node count:", m.FemMesh.NodeCount)
m.FemMesh.write("C:/Users/16655/Desktop/FreeCAD/gap_evidence/sample.unv")
print("written sample.unv")
