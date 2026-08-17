# Implementation Plan - FreeCAD 二维 FEM 载荷支持实施方案

**日期**: 2026-08-14 | 依据: `docs/architecture_notes.md` + ccx 实证结果

## 设计原则

1. **纯 Python 优先**：映射层全部用 Python 二分方案（复用 `get_ccxelement_edges_from_binary_search`），**零 C++ 核心改动**；仅 GUI 选择过滤器改 C++（3 个文件，逻辑简单）
2. **引用类型驱动**：2D 分支以"引用子形状为 Edge"触发，而非依赖用户设置 ModelSpace——更鲁棒，且 3D 行为完全不受影响（3D 引用仍是 Face/Solid）
3. **数据结构复用**：2D 边载荷产出 `[ele, edge_no]`（edge_no>0），复用现有 `PressureFaces`/`ContactSlaveFaces` 等数据结构和 writer 的 `fno > 0` 分支 → Pressure/Contact/Tie writer 零改动
4. **每阶段可验证**：每 Phase 结束跑对应 FreeCADCmd 测试脚本 + 三维回归脚本

## 2D 判定策略（统一约定）

```python
# 映射层：引用类型 + 网格类型双重判断
ref_is_edge = (引用子形状 ShapeType == "Edge")
mesh_is_2d  = meshtools.is_face_femmesh(femmesh)  # 面网格（2D 平面或壳）
# Edge 引用 + 面网格 → 2D 边载荷路径
# Writer 层：ccxwriter.solver_obj.ModelSpace != "3D" → 2D 语义（heatflux facetype）
```

---

## Phase 1: Pressure 2D 贯通（结构闭环最小路径）⭐ 优先

**目标**：AC-02 + AC-07(pressure) + AC-08/09(结构案例)

| 步骤 | 文件 | 改动 |
|------|------|------|
| 1.1 | `femmesh/meshtools.py` `get_pressure_obj_faces`(:1583) | 在函数开头检查引用类型：若引用为 Edge 且 `is_face_femmesh`，走新分支：`get_femnodes_by_refshape`（getNodesByEdge）→ `get_bit_pattern_dict` → `get_ccxelement_edges_from_binary_search` → 返回 `[[ele, edge_no], ...]`。参考 `get_charge_density_obj_faces`(:1562-1577) 的 Edge 分支写法 |
| 1.2 | writer | **预期零改动**（`fno > 0` 分支自动写 `{ele},P{edge_no}`）——验证确认 |
| 1.3 | `scripts/test_2d_pressure.py` | 新建：矩形板 + Edge 固定 + Edge 压力 + ModelSpace="plane stress" + 网格 + 写 inp + ccx 求解 + 断言非零位移 |

**验收**：.inp 含 `*DLOAD` + `{ele},P{n}` 行；ccx 求解成功；位移/应力非零且量级合理（对照材料力学简支/悬臂梁解析解）。

## Phase 2: HeatFlux 2D + 热闭环

**目标**：AC-03 + AC-09(热案例)

| 步骤 | 文件 | 改动 |
|------|------|------|
| 2.1 | `femmesh/meshsetsgetter.py` `get_constraints_heatflux_faces`(:545) | Edge 引用分支：`getNodesByEdge` + 二分 → `[ele, edge_no]` 存入 `HeatFluxFaceTable`（与 Face 路径同结构） |
| 2.2 | `femsolver/calculix/write_constraint_heatflux.py`(:85-91) | facetype 选择：`ModelSpace != "3D"` 时用 `S` 否则 `F`（DFlux 模式）；Convection/Radiation 的 FILM/RADIATE label 同步处理（先实证 2D FILM 语义） |
| 2.3 | `scripts/test_2d_heatflux.py` | 导热板 + 一边固定温度 + 对边 HeatFlux(DFlux) + ModelSpace="plane stress"（热分析单元自动）+ 求解 + 断言温度梯度 |

**验收**：.inp 含 `*DFLUX` + `{ele},S{n}`；温度场有梯度；与一维解析解 q·L/k 对比。

## Phase 3: Contact + Tie 2D

**目标**：AC-04 + AC-05

| 步骤 | 文件 | 改动 |
|------|------|------|
| 3.1 | `meshtools.get_contact_obj_faces`(:1645) | 加 Edge 引用分支（slave/master 分别映射，复用 Phase 1 的边映射辅助函数——抽成公共函数 `get_ccxelement_edges_by_refshape`） |
| 3.2 | `meshtools.get_tie_obj_faces`(:1738) | 同上（当前无任何维度分支） |
| 3.3 | writer | **预期零改动**（`{ele},S{n}` 格式通用）——验证确认 |
| 3.4 | `scripts/test_2d_tie.py` / `test_2d_contact.py` | 双板模型：两块相邻矩形板，Edge-Edge Tie / Contact；写 inp + ccx 求解（Tie 必须收敛；Contact 用最小可收敛设置） |

**验收**：.inp 含 `*SURFACE` + `S{n}` 边条目、`*TIE`/`*CONTACT PAIR` 定义；ccx 可读且求解不因维度失败。

## Phase 4: BodyHeatSource 2D

**目标**：AC-06

| 步骤 | 文件 | 改动 |
|------|------|------|
| 4.1 | `meshsetsgetter.py:591` | 无引用默认集合：`is_face_femmesh` 时用 `"Efaces"` 替代 `"Evolumes"` |
| 4.2 | `meshtools.py` 元素集合二分（:358 vol_masks） | 支持 3/4/6/8 节点面单元掩码；group 路径校验（:714）按网格维度选 FaceCount/VolumeCount |
| 4.3 | `write_constraint_bodyheatsource.py:96-97` | Total Power 模式：2D 引用（Face）用 `.Area` 换算 |
| 4.4 | `scripts/test_2d_bodyheat.py` | 2D 域 + Face 引用 BodyHeatSource(DissipationRate) + 求解；另测无引用全域模式 |

**验收**：.inp 含 `*DFLUX` + `{elset},BF`；求解成功。

## Phase 5: GUI 选择适配

**目标**：AC-02~06 的 GUI 可用性 + FC-07（无效选择拒绝）

| 步骤 | 文件 | 改动 |
|------|------|------|
| 5.1 | `Gui/TaskFemConstraintPressure.cpp:147-152` | 套用 `TaskFemConstraintForce.cpp:156-177` 模式：允许 Face 或 Edge，按首次选择强制类型一致 |
| 5.2 | `Gui/TaskFemConstraintHeatflux.cpp:282-291,346-355` | 同上（add + remove 两处） |
| 5.3 | `Gui/TaskFemConstraintContact.cpp:228-233,353-358` | 同上（slave/master） |
| 5.4 | `femtaskpanels/task_constraint_tie.py:66,79-83` | `["Face"]`→`["Face","Edge"]`；文案 "two faces" → "two faces or two edges" |
| 5.5 | C++ 编译 | `pixi run build`（仅 Gui 模块增量） |

**验收**：GUI 双击约束可选 Edge；混选 Face+Edge 被拒绝并提示；三维场景仍只选 Face 的行为不变。

## Phase 6: 保存恢复 + 自动化 + 回归

**目标**：AC-10 + AC-11 + AC-12

| 步骤 | 内容 |
|------|------|
| 6.1 | `scripts/test_save_restore.py`：建 2D 文档（含全部五类条件）→ save FCStd → close → reopen → 断言对象类型/参数/References 完全保持 |
| 6.2 | 将 2D 测试纳入 `femtest/` 框架（仿现有 ccx 测试脚本结构），可被 FreeCAD 测试运行器发现 |
| 6.3 | 重跑 `scripts/baseline_3d_regression.py`，对比 `gap_evidence/ccx_3d_baseline/` 金标准：von Mises 1.013 MPa / 位移 0.000471 mm 不变 |
| 6.4 | 跑现有 FEM 相关单测（ctest 或 FreeCAD -t FemTest 相关）确认无回归 |

---

## 风险与对策

| 风险 | 对策 |
|------|------|
| 二分边映射对 2 阶单元（CPS6/CPS8）行为 | `get_ccxelement_edges_from_binary_search` 已含 tria6/quad8 掩码；Phase 1 测试同时覆盖 1st/2nd 阶 |
| Contact 2D 收敛困难 | 先验证 .inp 结构正确（AC-04 核心），求解用 NODE TO SURFACE + 小滑移线性接触（实证算例已收敛） |
| HeatFlux Convection/Radiation 2D label | Phase 2 开始前先补实证测试（*FILM/*RADIATE + S{n}） |
| 壳网格（真 3D shell）行为被误伤 | Edge 分支仅当"引用为 Edge"触发；壳分析引用 Face，走原分支 |
| Total Power 面积换算单位 | 用 FreeCAD.Units 显式换算，单测验证量纲 |

## 工作量估计

| Phase | 改动文件数 | 预计 |
|-------|-----------|------|
| 1 | 1 + 测试 | 小 |
| 2 | 2 + 测试 | 中 |
| 3 | 1-2 + 测试 | 中 |
| 4 | 2-3 + 测试 | 中 |
| 5 | 4（含 C++ 编译） | 小 |
| 6 | 测试为主 | 小 |

**合计**：约 8-10 个源文件修改（Python 为主，C++ 仅 3 个 GUI 文件），符合历史 PR 规模（18 文件）内的合理范围。
