# Architecture Notes - FreeCAD FEM 二维载荷支持架构分析

**日期**: 2026-08-14 | **Base Version**: `3b76d77` | **分析方法**: 子代理源码分析 + ccx 实证验证

---

## 1. 总体数据流（单向两段式）

```
CAD 几何 (Part::Feature, Edge/Face 引用)
    │  References: App::PropertyLinkSubList（C++ 基类 Fem::Constraint）
    ▼
Constraint/Load 对象（Pressure/HeatFlux/Contact = 纯 C++；Tie/BodyHeatSource = Python 代理）
    │
    ▼  calculixtools.py:90-96 / ccxtools.py:360-369
MeshSetsGetter.get_mesh_sets()          ← 【映射层】预计算所有集合 → femobj 字典
    │  femobj["PressureFaces"] / ["HeatFluxFaceTable"] / ["ContactSlaveFaces"] ...
    ▼
FemInputWriterCcx.write_solver_input()  ← 【Writer 层】按固定顺序消费 femobj
    │  writer.py:127-232
    ▼
CalculiX .inp 文件 → ccx 求解
```

**关键架构事实**：映射层（`femmesh/meshsetsgetter.py` + `femmesh/meshtools.py`）先把几何引用解析成网格实体集合存入 `femobj` 字典，Writer 层（`femsolver/calculix/write_constraint_*.py`）只是消费者。**2D 改造的主战场在映射层**。

### Writer 写出顺序（writer.py:127-232）

1. `write_mesh`（网格+单元类型）→ 2. 材料/几何 elset → 3. element-set 约束（**bodyheatsource**/centrif）→ 4. node-set 约束（fixed 等）→ 5. surface-set 约束（**contact/tie**）→ 6. 材料+单元几何 → 7. step → 8. step 内载荷（**bodyheatsource**:201、**pressure**:205、**heatflux**:207）

---

## 2. 分层详解

### 2.1 对象层（无需改动）

| 对象 | 实现 | References 来源 |
|------|------|----------------|
| Pressure | C++ `App/FemConstraintPressure.cpp` | C++ 基类 `Fem::Constraint` |
| HeatFlux | C++ `App/FemConstraintHeatflux.cpp`（ConstraintType: DFlux/Convection/Radiation） | 同上 |
| Contact | C++ `App/FemConstraintContact.cpp` | 同上 |
| Tie | Python `femobjects/constraint_tie.py`（ConstraintPython 模板） | 同上（C++ 基类静态属性） |
| BodyHeatSource | Python `femobjects/constraint_bodyheatsource.py` | 同上 |

- `References` 定义于 `App/FemConstraint.h:82`（`App::PropertyLinkSubList`），`FemConstraint.cpp:89-93` 创建
- **PropertyLinkSubList 自带 FCStd 持久化**（`src/App/PropertyLinks.h:1142-1143` Save/Restore）→ **AC-10 保存恢复零代码**
- Python 层不做维度检查——Edge 引用可自由赋给任何约束（基线测试已证实）

### 2.2 GUI 选择层（5 处 Face-only 过滤器）

| 对象 | 位置 | 现状 |
|------|------|------|
| Pressure | `Gui/TaskFemConstraintPressure.cpp:147-152` | `subName.substr(0,4) != "Face"` 拒绝 Edge |
| HeatFlux | `Gui/TaskFemConstraintHeatflux.cpp:282-291` + `:346-355` | 同上（add + remove 两处） |
| Contact | `Gui/TaskFemConstraintContact.cpp:228-233` + `:353-358` | slave/master 各一处 |
| Tie | `femtaskpanels/task_constraint_tie.py:64-67` | 白名单 `["Face"]` |
| BodyHeatSource | `femtaskpanels/task_constraint_bodyheatsource.py:72-76` | 白名单 `["Solid","Face"]`（**已含 Face，2D 无需改**） |

- Python 选择过滤器 `femguiutils/selection_widgets.py:532` 完全数据驱动，**本身无需修改**
- **参考模式**：`Gui/TaskFemConstraintForce.cpp:122-189` 已实现"按首次选择确定类型（Vertex/Edge/Face）并强制后续一致"——C++ 面板改造直接套用此模式

### 2.3 网格映射层（核心缺口）

调度入口 `meshsetsgetter.py:115-158 get_mesh_sets()`，五类约束的映射现状：

| 约束 | 映射函数 | femobj key | 2D 现状 |
|------|---------|-----------|---------|
| Pressure | `meshtools.get_pressure_obj_faces` (:1583) | `PressureFaces` (:380) | solid 分支 + shell 分支，**无 Edge 引用分支**；shell 分支 `getFacesByFace` 拒绝 Edge → TypeError |
| HeatFlux | **无 meshtools 函数**，内联于 `meshsetsgetter.py:563-566` | `HeatFluxFaceTable` (:559) | 仅 `ho.ShapeType == "Face"` + `getccxVolumesByFace`（纯 3D） |
| Contact | `meshtools.get_contact_obj_faces` (:1645) | `ContactSlave/MasterFaces` (:461-462) | solid 分支 + shell 分支（硬编码面号 2），无 Edge 分支 |
| Tie | `meshtools.get_tie_obj_faces` (:1738) | `TieSlave/MasterFaces` (:493-494) | **完全无维度分支**，二分掩码仅体积单元（:330-337）→ 面网格直接失效 |
| BodyHeatSource | `meshtools.get_femelement_sets` (:457) / group 路径 (:696) | `FEMElements` (:579/591) | 元素级映射结构兼容，但：默认集合写死 `"Evolumes"`（2D 不存在）；二分 `vol_masks`（:358）不认 3/4 节点面单元；group 校验用 `VolumeCount`（:714） |

**网格维度判定**：`is_solid_femmesh`(:2065) / `is_face_femmesh`(:2079) / `is_edge_femmesh`(:2086) / `is_zplane_2D_mesh`(:2093，仅 oofem 用)。
注意：**2D 平面网格也是 `is_face_femmesh` == True**（VolumeCount==0 且 FaceCount>0），区分 2D 平面 vs 3D 壳必须靠**引用形状类型（Edge vs Face）**或 z 坐标检测。

### 2.4 FemMesh C++ API（App/FemMesh.h:127-155）

**已有**：`getNodesByEdge/Face/Solid/Vertex`、`getFacesByFace`、`getEdgesByEdge`、`getVolumesByFace`、`getccxVolumesByFace`、`getNodeElements`、`getElementNodes`
**缺失**：`getFacesByEdge`（边→面单元+ccx边号）——但**纯 Python 二分方案可完全绕开 C++ 改动**（见下）

### 2.5 可复用核心资产 ⭐

`meshtools.get_ccxelement_edges_from_binary_search`（**meshtools.py:294-314**）：
- 已实现 tria3/tria6/quad4/quad8 面单元的 ccx 边号计算（位掩码：`tria3_mask={0b011:1, 0b110:2, 0b101:3}`、`quad4_mask={0b0011:1, 0b0110:2, 0b1100:3, 0b1001:4}`）
- 返回 `[ele_id, edge_no]` 对
- 目前仅被 ElectricChargeDensity 的 Edge 分支使用（`get_charge_density_obj_faces` :1574-1575）
- **这正是 2D 边载荷映射所需的全部算法**，配合 `get_femnodes_by_refshape`（:108，Edge 走 `getNodesByEdge`）+ `get_bit_pattern_dict` 即可

### 2.6 网格写出层（已就绪，无需改）

- `write_mesh.py:49-60`：按 `solver_obj.ModelSpace`（"3D"/"plane stress"/"plane strain"/"axisymmetric"，定义于 `femsolver/calculix/solver.py:398-403`）选择 face_variant
- C++ `App/FemMesh.cpp:1740-1775`：stress→CPS3/4/6/8、strain→CPE3/4/6/8、axisymmetric→CAX3/4/6/8；`:2046-2062` 强制节点 z=0
- `write_femelement_geometry.py:116-127`：非 3D 时 `*SOLID SECTION`（含厚度）
- 2D .inp 中 C++ 写出 `ELSET=Efaces`（面单元集合，`FemMesh.cpp:2110-2129`）；`Evolumes` 仅在有体积单元时存在

---

## 3. CalculiX 2.22 二维语义（实证验证 ✅）

用本地 ccx 2.22 跑最小算例验证（`gap_evidence/ccx_2d_semantics/`）：

| 场景 | 语法 | 结果 |
|------|------|------|
| CPS4 边压力 | `*DLOAD` + `2, P2, 1.0` | ✅ 求解成功（test_p_edge） |
| CPS4 边热流 | `*DFLUX` + `2, S2, 0.01` | ✅ 成功（test_thermal） |
| CPS4 边热流 F-label | `*DFLUX` + `2, F2, ...` | ❌ **被拒绝**（2D 必须用 S{n}） |
| 2D 体热源 | `*DFLUX` + `elset, BF, v` | ✅ 语法接受 |
| 2D 边表面 | `*SURFACE` + `2, S2` | ✅ |
| 2D TIE | `*TIE` + 两个 S{n} 边表面 | ✅ 求解成功 |
| 2D CONTACT | `*CONTACT PAIR, TYPE=NODE TO SURFACE` + S{n} 边表面 | ✅ 求解成功 |

**核心洞察**：`{ele},P{n}` 与 `{ele},S{n}` 行格式在 2D/3D 完全相同，ccx 按单元类型（C3D vs CPS/CPE）自行解释 n 是面号还是边号 → **Pressure/Contact/Tie 的 writer 写出逻辑理论上零改动**，只要映射层产出 `[ele, edge_no]` 且 edge_no > 0。

**HeatFlux 是唯一需要 writer 改动的载荷**：3D 用 `F{n}`，2D 必须用 `S{n}`。

---

## 4. 缺口总表（改造点）

| # | 层 | 文件:行号 | 改造内容 | 难度 |
|---|-----|-----------|---------|------|
| 1 | 映射 | `meshtools.py:1583` get_pressure_obj_faces | 加 Edge 引用分支（复用 get_ccxelement_edges_from_binary_search） | 低 |
| 2 | 映射 | `meshsetsgetter.py:563-566` heatflux 内联 | 抽出为函数 + Edge 分支；2D 产出 [ele, edge_no] | 中 |
| 3 | 映射 | `meshtools.py:1645` get_contact_obj_faces | 加 Edge 引用分支（slave/master 各自） | 中 |
| 4 | 映射 | `meshtools.py:1738` get_tie_obj_faces | 加面网格/Edge 分支（当前纯 solid 路径） | 中 |
| 5 | 映射 | `meshsetsgetter.py:591` bodyheatsource 默认集合 | 2D 时 `"Evolumes"` → `"Efaces"` | 低 |
| 6 | 映射 | `meshtools.py:358` vol_masks / :714 VolumeCount | 元素集合二分支持 3/4/6/8 节点面单元 | 中 |
| 7 | Writer | `write_constraint_heatflux.py:85-91` | 2D 时 facetype `F` → `S`（按 ModelSpace 或网格维度判断） | 低 |
| 8 | Writer | `write_constraint_bodyheatsource.py:96-97` | Total Power 模式 2D 用面积而非 Volume | 低 |
| 9 | GUI | `TaskFemConstraintPressure.cpp:147-152` | 允许 Edge（套用 Force 的类型一致性模式） | 低 |
| 10 | GUI | `TaskFemConstraintHeatflux.cpp:282-291,346-355` | 同上 | 低 |
| 11 | GUI | `TaskFemConstraintContact.cpp:228-233,353-358` | 同上 | 低 |
| 12 | GUI | `task_constraint_tie.py:66` | `["Face"]` → `["Face","Edge"]` + 文案 | 低 |
| 13 | 无需改 | 对象层 / selection_widgets.py / write_mesh / FemMesh.cpp / Pressure、Contact、Tie writer | — | — |

**待验证项**（实现时实证）：`*FILM`（Convection）与 `*RADIATE`（Radiation）在 2D 的 label 语义（预期同为 S{n}）。
