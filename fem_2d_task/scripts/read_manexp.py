from feminout import importCcxFrdResults
m = importCcxFrdResults.read_frd_result(
    "C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_semantics/test_manual_exp.frd"
)
nodes = m["Nodes"]
disp = m["Results"][0]["disp"]
maxu = max((abs(d[0]) for d in disp.values()), default=0)
print(f"max |ux| = {maxu:.6e}")
# ?? E2 ???24,26,27,29????????
for nid in [24, 26, 27, 29]:
    if nid in disp:
        d = disp[nid]
        print(f"node {nid}: u=({d[0]:+.6e}, {d[1]:+.6e}, {d[2]:+.6e})")
