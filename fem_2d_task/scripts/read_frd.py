import Fem
res = Fem.open("C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_pressure/Mesh.frd")
r = res[0]
dls = list(r.DisplacementLengths)
vm = list(r.vonMises)
print(f"nodes_with_disp: {len(dls)}")
print(f"disp_max_mm: {max(dls):.6e}")
print(f"disp_min_mm: {min(dls):.6e}")
print(f"vonMises_max_MPa: {max(vm):.4f}")
print(f"vonMises_min_MPa: {min(vm):.4f}")
