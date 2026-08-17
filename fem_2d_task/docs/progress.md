# Progress - FreeCAD 二维 FEM 任务进度

**最后更新**: 2026-08-14（实现与验证全部完成）
**Base Version**: `3b76d77ed8ab31ffeca69064e2925f17774f087c` (branch: `base-version`)

---

## 当前阶段：✅ 核心实现与验证全部完成

## 最终修改清单（7 文件，+227/-45 行）

| 文件 | 改动 |
|------|------|
| `src/Mod/Fem/femmesh/meshtools.py` | Pressure/Contact/Tie 的 2D Edge 分支 + `filter_element_edges_by_shape_side` 质心过滤 + 元素二分掩码支持面单元 |
| `src/Mod/Fem/femmesh/meshsetsgetter.py` | HeatFlux Edge 分支 + 2D 材料集（Efaces）+ BodyHeatSource 默认集 2D 适配 |
| `src/Mod/Fem/femsolver/calculix/write_constraint_bodyheatsource.py` | Total Power 模式 2D 面积换算 |
| `src/Mod/Fem/Gui/TaskFemConstraintPressure.cpp` | 允许 Edge 选择 + 类型一致性检查 |
| `src/Mod/Fem/Gui/TaskFemConstraintHeatflux.cpp` | 同上（add/remove 两处） |
| `src/Mod/Fem/Gui/TaskFemConstraintContact.cpp` | 同上（slave/master） |
| `src/Mod/Fem/femtaskpanels/task_constraint_tie.py` | 选择白名单 `["Face","Edge"]` + 文案 |

**Writer 零改动确认**：Pressure/Contact/Tie/HeatFlux 的 writer 无需修改（`{ele},P{n}` / `{ele},S{n}` 格式 2D/3D 通用，ccx 按单元类型解释）。

## 验证结果汇总

| Phase | 内容 | 结果 |
|-------|------|------|
| 1 | Pressure 2D（100×50 板，Edge 固定+Edge 压力） | ✅ 位移 0.000474 vs 解析 0.000476 mm（误差 0.5%）；von Mises 1.016 vs 1.0 MPa |
| 2 | HeatFlux 2D（DFlux 边热流） | ✅ 右边界 301.667 K = 解析解 qL/k 完美匹配 |
| 3a | Tie 2D | ⚠️ 映射代码完成、.inp 结构正确；**ccx 2.22 求解器限制**：2D 单元展开 MPC 与 tie MPC 冲突（"DOF not active"），官方测试套件亦无 CPS/CPE+TIE 案例 |
| 3b | Contact 2D（双板接触传力） | ✅ 求解成功，dep/ind 边表面分离，位移/应力物理正确 |
| 4 | BodyHeatSource 2D（Face 域热源） | ✅ 温度 365.88 K vs 解析 365.83 K（误差 0.01%） |
| 5 | GUI 选择适配 | ✅ C++ 编译通过（FemGui.pyd 重链接） |
| 6a | 保存恢复（AC-10） | ✅ 6 对象类型/引用/参数零差异 |
| 6b | 三维回归（AC-12） | ✅ 位移/应力与金标准逐位一致，零回归 |

## CalculiX 2D 语义实证结论（ccx 2.22）

- `*DLOAD` 边压力：`{ele},P{n}`，n=1..3(tria)/1..4(quad)，与 FreeCAD 掩码约定一致 ✅
- `*DFLUX` 边热流：**`S{n}`**（`F{n}` 被拒绝）；体热源 `BF` ✅
- `*FILM`/`*RADIATE`：2D 也用 `F{n}`/`R{n}`（ccx 内部重映射），writer 无需区分 ✅
- `*SURFACE`：`S{n}` 边表面，2D contact 可用（建议 SMALL SLIDING）✅
- **2D Tie 限制**：ccx 展开 2D 单元为 C3D 时生成的 MPC 占用从面节点 DOF，tie 无法生成（求解器层面限制，非 FreeCAD 问题）

## 验收标准达成状态

| AC | 描述 | 状态 |
|----|------|------|
| AC-01 | 可构建可启动 | ✅ |
| AC-02 | 二维 Pressure | ✅ 求解闭环 |
| AC-03 | 二维 Heat Flux | ✅ 求解闭环 |
| AC-04 | 二维 Contact | ✅ 求解闭环 |
| AC-05 | 二维 Tie | ⚠️ FreeCAD 侧完整（对象/映射/.inp 正确）；ccx 2.22 求解器限制已实证记录 |
| AC-06 | Body Heat Source | ✅ 求解闭环 |
| AC-07 | 网格映射 | ✅ Edge→[ele,edge_no] 二分映射 + 质心过滤 |
| AC-08 | CalculiX .inp 合法 | ✅ 全部案例 ccx 接受 |
| AC-09 | 求解闭环（结构+热） | ✅ 结构(pressure/contact) + 热(heatflux/bodyheat) |
| AC-10 | 保存恢复 | ✅ |
| AC-11 | Python 自动化 | ✅ 全部验证走 FreeCADCmd 脚本 |
| AC-12 | 三维回归 | ✅ 逐位一致 |

## 测试脚本清单（scripts/）

- `test_2d_pressure.py` / `test_2d_heatflux.py` / `test_2d_tie.py` / `test_2d_contact.py` / `test_2d_bodyheat.py` — 五类载荷端到端
- `test_2d_saverestore.py` — 保存恢复
- `baseline_3d_regression.py` — 三维回归
- `check_2d_disp.py` / `diag_nodesbyedge.py` — 诊断工具

## 证据数据（gap_evidence/）

- `ccx_2d_pressure/` `ccx_2d_heatflux/` `ccx_2d_tie/` `ccx_2d_contact/` `ccx_2d_bodyheat/` `ccx_2d_saverestore/` — 各 Phase 的 .inp/.frd/报告
- `ccx_3d_baseline/` — 三维金标准
- `ccx_2d_semantics/` — ccx 语义实证算例
- `CalculiX/ccx_2.22/` — ccx 官方源码+测试套件（分析依据）

## 常用命令

```powershell
cd C:\Users\16655\Desktop\FreeCAD\FreeCAD
$env:Path = "C:\Users\16655\AppData\Local\pixi\bin;$env:Path"
pixi run bash -c "build/debug/bin/FreeCADCmd <script.py>"   # 运行脚本
pixi run build                                              # 增量编译
```
