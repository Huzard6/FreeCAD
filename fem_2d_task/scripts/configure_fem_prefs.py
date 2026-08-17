"""
FreeCAD FEM 首选项配置 - 使得 FEM 能够找到 pixi 环境中的 Gmsh 和 CalculiX

这些路径存储在 FreeCAD 的用户 preferences 中（HKCU 或 ~/.FreeCAD/user.cfg）。
只需要在首次使用时执行一次。
"""
import os, sys
import FreeCAD

# Pixi 环境中的工具路径
PIXI_ENV_BIN = r"C:\Users\16655\Desktop\FreeCAD\FreeCAD\.pixi\envs\default\Library\bin"
GMSH_PATH = os.path.join(PIXI_ENV_BIN, "gmsh.exe")
CCX_PATH  = os.path.join(PIXI_ENV_BIN, "ccx.exe")

# 检查
assert os.path.exists(GMSH_PATH), f"Gmsh missing: {GMSH_PATH}"
assert os.path.exists(CCX_PATH), f"CCX missing: {CCX_PATH}"

# FreeCAD FEM 参数组
params_gmsh = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Fem/Gmsh")
params_gmsh.SetString("gmshBinaryPath", GMSH_PATH)
params_gmsh.SetBool("UseStandardGmshLocation", False)

params_ccx = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/Mod/Fem/Ccx")
params_ccx.SetString("ccxBinaryPath", CCX_PATH)
params_ccx.SetBool("UseStandardCcxLocation", False)

# 保存
FreeCAD.saveParameter()

print(f"Gmsh path configured: {GMSH_PATH}")
print(f"CCX path configured:  {CCX_PATH}")
print("FEM preferences saved.")
