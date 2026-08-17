# 基线构建报告 (Baseline Build Report)

**日期**: 2026-08-10
**Base Version**: `3b76d77ed8ab31ffeca69064e2925f17774f087c`
**状态**: **PASS** — Base Version 可完整构建、启动、执行 FEM 分析

---

## 1. 执行摘要

已完成 FreeCAD Base Version `3b76d77` 在 Windows MSVC 环境下的**完整基线构建**，含：

1. Git submodules 初始化
2. CMake configure
3. 首次全量编译（**6611 个 target**）
4. FreeCAD.exe / FreeCADCmd.exe 可运行验证
5. FEM 模块 (Fem.pyd, FemGui.pyd) 加载验证
6. 二维能力缺口证据采集
7. 三维回归基线数据采集

三维 Pressure + CalculiX 求解闭环**完全正常工作**，可作为后续修改的回归基准。二维载荷/约束在 Base Version 中**存在明确的能力缺口**（详见第 5 节）。

---

## 2. 构建流程与耗时

| 步骤 | 命令 | 耗时 | 结果 |
|------|------|------|------|
| Submodules | `pixi run initialize` (含手动重试) | ~5 min | OK (4 个) |
| Configure | `pixi run configure` | ~2 min | OK (97.8s configure + 19.3s generate) |
| Build | `pixi run build` | **~50 min** | OK (6611/6611 targets) |
| FreeCADCmd 验证 | `--version` | <1s | `FreeCAD 1.1.0 Revision: 43133 (Git)` |
| FEM 模块加载 | Python import | <1s | Fem/ObjectsFem/CCX writer 全部 OK |

### 编译并行度
- CPU: 8 核，Ninja 并发调度
- 峰值 22-25 个 cl.exe 并行进程
- 构建目录大小: **17.99 GB**（Debug 模式含调试符号）

### 关键产物

| 文件 | 大小 | 路径 |
|------|------|------|
| FreeCAD.exe | 0.6 MB | `build/debug/bin/FreeCAD.exe` |
| FreeCADCmd.exe | 0.5 MB | `build/debug/bin/FreeCADCmd.exe` |
| Fem.pyd | 3.04 MB | `build/debug/Mod/Fem/Fem.pyd` |
| FemGui.pyd | 6.12 MB | `build/debug/Mod/Fem/FemGui.pyd` |
| CMakeCache.txt | 112 KB | `build/debug/CMakeCache.txt` |
| build.ninja | 15.6 MB | `build/debug/build.ninja` |

---

## 3. 环境验证

### 3.1 依赖工具就位（Pixi 环境）

| 工具 | 版本 | 位置 |
|------|------|------|
| CalculiX | 2.22 | `.pixi/envs/default/Library/bin/ccx.exe` |
| Gmsh | 4.13.1 | `.pixi/envs/default/Library/bin/gmsh.exe` (额外 `pixi add`) |
| Python | 3.11.13 | `.pixi/envs/default/python.exe` |
| CMake | 4.0.3 | Pixi env |
| Ninja | 1.13.1 | Pixi env |
| OpenCASCADE | 7.8.1 | Pixi env |
| Qt6 | 6.8.3 | Pixi env |

### 3.2 FreeCAD FEM 首选项已配置

已通过 `scripts/configure_fem_prefs.py` 将 Gmsh 和 CCX 路径写入 FreeCAD 用户参数：
- `BaseApp/Preferences/Mod/Fem/Gmsh/gmshBinaryPath`
- `BaseApp/Preferences/Mod/Fem/Ccx/ccxBinaryPath`

---

## 4. 三维回归基线（Baseline for AC-12）

**测试场景**：100×50×10 mm 立方体，一面固定，对面施加 1 MPa 压力。

### 4.1 网格
- 单元类型: **C3D4** (线性四面体)
- 节点数: **182**
- 体元素数: 464

### 4.2 生成的 CalculiX 输入 (`Mesh.inp`)
关键字统计：
- `*BOUNDARY`: 1 处（固定约束）
- `*DLOAD`: 1 处（压力载荷）
- `*STATIC`: 1 处（静力学分析）
- `*STEP`: 1 处
- `*Element, TYPE=C3D4, ELSET=Evolumes`

DLOAD 行示例：
```
*DLOAD
** Pressure: face load
458,P4,1.0
```

### 4.3 求解结果（AC-09 基线）

| 量 | 值 |
|-----|-----|
| 最大位移 (mm) | **0.000471** |
| 最大 von Mises 应力 (MPa) | **1.013** |
| 位移点数 | 182 |
| 理论应力 σ = P | 1.0 MPa（结果 1.013，误差 1.3%，合理） |

**基线数据保存位置**: `gap_evidence/ccx_3d_baseline/`
- `Mesh.inp` - 输入文件（回归对比金标准）
- `Mesh.frd` - 求解结果
- `baseline_3d_report.json` - 结构化统计

---

## 5. 二维能力缺口证据（Baseline Gap Evidence）

### 5.1 Python 层观察 — 允许赋值但不检查

Base Version 的 Python 层 `ObjectsFem.makeConstraint*()` 及 `Constraint.References` **不做维度检查**：可以把 Edge 引用赋给 Pressure/HeatFlux/Contact/Tie，把 Face 引用赋给 BodyHeatSource。

但这些引用**不会被下游正确处理**——问题出在 femmesh 和 CalculiX writer。

### 5.2 端到端测试 — 具体缺口证据

在二维平面上（100×50 mm face）建立完整分析并尝试写出 CCX 输入：

```
Mesh: nodes=86, triangles=140, tetras=0 (纯二维面网格)

CCX Writer 异常:
  TypeError: argument 1 must be Part.Face, not Part.Edge
```

### 5.3 源码缺口点定位（后续修改重点）

#### 缺口 A: `femmesh/meshtools.py::get_pressure_obj_faces`（第 1583 行）

```python
def get_pressure_obj_faces(femmesh, femelement_table, femnodes_ele_table, femobj):
    if is_solid_femmesh(femmesh):      # 三维体网格分支
        ...
    elif is_face_femmesh(femmesh):     # 三维壳网格分支
        ...
        for obj, elems in femobj["Object"].References:
            for e in elems:
                ref_face = sub_shape_at_global_placement(obj, e)
                meshfaces = femmesh.getFacesByFace(ref_face)  # ← 只接受 Face
```

- **无 else 分支处理 2D 平面**
- `getFacesByFace(ref_face)` 要求 `ref_face` 是 `Part.Face`；若传 Edge 直接 TypeError
- 没有 `getEdgesByEdge` 或类似的 edge-load 处理

#### 缺口 B: `femmesh/meshtools.py::is_zplane_2D_mesh`（第 2093 行）

```python
def is_zplane_2D_mesh(femmesh):
    # used in oofem writer to distinguish between 3D and 2D plane stress
    if is_face_femmesh(femmesh) is True:
        ...
```

**注释直接说了**：只被 oofem writer 使用，**CalculiX writer 完全不识别此二维模式**。

#### 缺口 C: `femsolver/calculix/write_constraint_pressure.py`（第 47-74 行）

```python
def write_meshdata_constraint(f, femobj, prs_obj, ccxwriter):
    ...
    for ref_shape in femobj["PressureFaces"]:  # ← 硬编码 face 数据结构
        for face, fno in ref_shape[1]:
            if fno > 0:   # solid mesh face
                f.write(f"{face},P{fno},{press_rev}\n")
            elif fno == 0:  # shell face, normal aligned
                f.write(f"{face},P,{press_rev}\n")
            elif fno == -1:  # shell face, normal opposite
                f.write(f"{face},P,{-1 * press_rev}\n")
```

**只处理三种情况**（solid P{n}、shell P、reversed shell P），**没有对应二维平面单元 CPS/CPE 边载荷** 的 label 输出（如 `E1`/`E2`/`E3` 对应 CalculiX 平面单元的边索引）。

#### 缺口 D: 其他 writer 同样问题

| Writer | 硬编码假设 |
|--------|-----------|
| `write_constraint_heatflux.py:91` | `f.write(f"{i[0]},{heatflux_facetype}{i[1]}{heatflux_facesubtype},...")` - 面导向 |
| `write_constraint_contact.py:61` | `f.write(f"{i[0]},S{i[1]}\n")` - `S{n}` 是三维 surface 定义 |
| `write_constraint_tie.py:64` | `f.write(f"{i[0]},S{i[1]}\n")` - 同上 |
| `write_constraint_bodyheatsource.py:100-103` | `*DFLUX` 输出 body-flux，未按 2D 元素类型（CPS/CPE）区分 |

### 5.4 结论

**Base Version 对二维载荷/约束的支持缺口涵盖三层**：

1. **Python 数据层** — 不做维度检查（可能是无意漏检，也可能有意宽松）
2. **网格映射层** (`meshtools.py`, `meshsetsgetter.py`) — 缺 2D 平面元素的 edge/face 处理路径
3. **CalculiX writer 层** — 硬编码三维 surface/face 关键字，无二维平面单元的 edge/element load 分支

这三层都必须修改，才能实现真正端到端的二维载荷支持。

---

## 6. 验收标准对照（此时状态）

| AC | 描述 | 状态 |
|----|------|------|
| AC-01 | 项目可构建可启动 | **PASS** |
| AC-02 | 二维 Pressure | **PENDING**（缺口已确认） |
| AC-03 | 二维 Heat Flux | **PENDING**（缺口已确认） |
| AC-04 | 二维 Contact | **PENDING**（缺口已确认） |
| AC-05 | 二维 Tie | **PENDING**（缺口已确认） |
| AC-06 | Body Heat Source | **PENDING**（缺口已确认） |
| AC-07 | 网格映射 | **PENDING** |
| AC-08 | CalculiX 输出 | **PENDING** |
| AC-09 | 求解闭环（结构+热） | 三维已通过；二维待实现 |
| AC-10 | 保存恢复 | 待验证 |
| AC-11 | Python 自动化 | 已跑通脚本，可扩展 |
| AC-12 | 三维回归 | 基线数据已采集，等待后续对比 |

---

## 7. 磁盘使用总结

| 项目 | 大小 |
|------|------|
| FreeCAD 源码（含 .git） | ~2 GB |
| Pixi 环境 (`.pixi/envs/default`) | ~9 GB |
| 编译产物 (`build/debug`) | ~18 GB |
| Rattler cache (下载缓存) | ~4 GB |
| **合计占用** | **~33 GB** |
| C: 盘剩余空间 | ~85 GB |

充足空间可容纳后续 Release 构建（增量约 5-10 GB）。

---

## 8. 已生成的关键文件

### 8.1 脚本
- `scripts/test_fem_import.py` — FEM 模块加载测试
- `scripts/baseline_gap_evidence.py` — 二维缺口 Python 层证据
- `scripts/baseline_e2e_2d.py` — 二维端到端测试（含 mesh + writer）
- `scripts/baseline_3d_regression.py` — 三维回归基线
- `scripts/configure_fem_prefs.py` — 配置 FreeCAD FEM 首选项
- `scripts/list_solvers.py` — 列出可用 CCX 求解器函数
- `setup/clone_submodules.ps1` — 带重试的子模块克隆

### 8.2 证据数据
- `gap_evidence/baseline_gap_report.json` — 二维 Python 层测试报告
- `gap_evidence/baseline_e2e_report.json` — 二维端到端失败证据
- `gap_evidence/ccx_3d_baseline/` — 三维回归基线（Mesh.inp, Mesh.frd, 报告 JSON）

### 8.3 日志
- `logs/pixi_install.log` — Pixi 环境安装
- `logs/pixi_initialize.log` — Submodule 初始化
- `logs/pixi_configure.log` — CMake 配置
- `logs/pixi_build.log` — 首次编译（6611 target 完整记录）
- `logs/submodules.log` — 手动子模块克隆重试

---

## 9. 后续下一步

基线构建圆满完成，接下来的实施计划：

1. **架构分析（Analysis 阶段）**
   - 输出 `docs/architecture_notes.md` — 详解 FEM 模块 → 网格 → CCX writer 的调用链
   - 输出 `docs/implementation_plan.md` — 分阶段实施方案

2. **分阶段实现（Implementation 阶段）**
   - **Phase 1**: 网格层增强 — 在 `meshtools.py` 添加 2D 平面单元的 edge-load 处理
   - **Phase 2**: CalculiX writer 层增强 — 5 类载荷/约束的二维分支
   - **Phase 3**: 保存恢复 + Python 自动化验证
   - **Phase 4**: 二维求解闭环（结构 + 热）
   - **Phase 5**: 三维回归对比（用本报告的基线数据）

每阶段结束运行**增量编译**（约 30 秒 - 5 分钟）并跑对应测试。

---

**结论**：基线构建全部完成，环境和证据齐备，可正式进入任务实施阶段。
