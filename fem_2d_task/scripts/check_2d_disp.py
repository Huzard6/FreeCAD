"""检查 2D pressure 结果的位移场分布（直接用 read_frd_result 解析，绕开 pipeline）"""
from feminout import importCcxFrdResults

m = importCcxFrdResults.read_frd_result(
    "C:/Users/16655/Desktop/FreeCAD/gap_evidence/ccx_2d_pressure/Mesh.frd"
)

nodes = m["Nodes"]
print(f"nodes: {len(nodes)}")

rs = m["Results"]
print(f"result sets: {len(rs)}")
r = rs[0]
print(f"result keys: {sorted(r.keys())}")

disp = r.get("disp", {})
stress = r.get("stress", {})

def vec_len(v):
    return (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5

# 位移幅值最大点
imax = max(disp, key=lambda n: vec_len(disp[n]))
dmax = vec_len(disp[imax])
print(f"\ndisp_max = {dmax:.6e} mm at node {imax}")
print(f"  location: {nodes[imax]}")
print(f"  vector: {disp[imax]}")

# 右边界节点 (x≈100)
right = [n for n in nodes if abs(nodes[n][0] - 100.0) < 0.01]
uxs = [disp[n][0] for n in right if n in disp]
print(f"\nright edge nodes: {len(right)}, ux range: [{min(uxs):.4e}, {max(uxs):.4e}]")

# 中线剖面 (y≈25)
mid = sorted([n for n in nodes if abs(nodes[n][1] - 25.0) < 3.0], key=lambda n: nodes[n][0])
print("\nmidline profile (x, ux):")
for n in mid[:12]:
    if n in disp:
        print(f"  x={nodes[n][0]:7.2f}  ux={disp[n][0]:+.4e}")

# von Mises 应力
if stress:
    def vm(s):
        s11, s22, s33, s12 = s[0], s[1], s[2], s[3]
        return ((s11**2 + s22**2 + s33**2 - s11*s22 - s22*s33 - s33*s11 + 3*s12**2)) ** 0.5
    vms = [vm(stress[n]) for n in stress]
    print(f"\nvonMises: max={max(vms):.4f} MPa, min={min(vms):.4f} MPa")
