from feminout import importCcxFrdResults
m = importCcxFrdResults.read_frd_result(
    "C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_semantics/test_cps4_tie.frd"
)
nodes = m["Nodes"]
disp = m["Results"][0]["disp"]
for nid in sorted(disp):
    d = disp[nid]
    print(f"node {nid} at ({nodes[nid][0]:.1f},{nodes[nid][1]:.1f}): u=({d[0]:+.6e}, {d[1]:+.6e})")
