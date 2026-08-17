import Fem, traceback
try:
    res = Fem.open("C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_pressure/Mesh.frd")
    print("Fem.open OK", len(res))
except Exception as e:
    print("FEM_OPEN_FAILED:", type(e).__name__, e)
    traceback.print_exc()
