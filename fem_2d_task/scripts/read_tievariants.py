from feminout import importCcxFrdResults
for name in ["tie_v1", "tie_v2"]:
    m = importCcxFrdResults.read_frd_result(
        f"C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_semantics/{name}.frd"
    )
    disp = m["Results"][0]["disp"]
    maxu = max((abs(d[0]) for d in disp.values()), default=0)
    print(f"{name}: max|ux| = {maxu:.6e}")
