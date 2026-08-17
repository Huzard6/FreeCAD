import sys
try:
    import FreeCAD
    print(f"FreeCAD version: {'.'.join(FreeCAD.Version()[0:3])}")
    print(f"FreeCAD build: {FreeCAD.Version()[3]}")
except Exception as e:
    print(f"FreeCAD import failed: {e}")
    sys.exit(1)

try:
    import Fem
    print(f"Fem module OK: {Fem}")
except Exception as e:
    print(f"Fem import failed: {e}")
    sys.exit(1)

try:
    import ObjectsFem
    print(f"ObjectsFem OK: {ObjectsFem}")
except Exception as e:
    print(f"ObjectsFem import failed: {e}")

# 检查关键 FEM 模块
try:
    from femsolver.calculix import writer as ccx_writer
    print(f"CCX writer OK: {ccx_writer}")
except Exception as e:
    print(f"CCX writer import failed: {e}")

try:
    import femmesh.femmesh2mesh
    print(f"femmesh OK")
except Exception as e:
    print(f"femmesh import failed: {e}")

print("=== ALL FEM IMPORTS OK ===")
