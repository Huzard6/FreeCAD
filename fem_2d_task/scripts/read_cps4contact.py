from feminout import importCcxFrdResults
m = importCcxFrdResults.read_frd_result(
    "C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_semantics/test_cps4_contact.frd"
)
nodes = m["Nodes"]
disp = m["Results"][0]["disp"]
print("nodes:", len(nodes))
for nid in sorted(disp):
    d = disp[nid]
    p = nodes[nid]
    print(f"node {nid} at ({p[0]:.1f},{p[1]:+.1f}): u=({d[0]:+.4e}, {d[1]:+.4e})")
