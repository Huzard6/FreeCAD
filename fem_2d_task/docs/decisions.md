# Decisions - FreeCAD 二维 FEM 任务技术决策记录

**最后更新**: 2026-08-14

记录任务执行过程中的关键技术决策及其理由，供后续会话参考，避免重复探索。

---

## D-01: 构建系统选择 Pixi + CMake

- **决策**: 使用 FreeCAD 官方 Pixi 工作流（`pixi.toml` + `CMakePresets.json`），而非手动 conda/CMake。
- **理由**: Base Version `3b76d77` 自带完整 `pixi.toml`（含 win-64 target），依赖一键安装，环境可复现。
- **影响**: 所有构建/运行命令通过 `pixi run <task>` 执行；依赖位于 `.pixi/envs/default`。

## D-02: Git 克隆采用 partial clone

- **决策**: `git clone --filter=blob:none`，子模块单独带重试克隆。
- **理由**: FreeCAD 仓库巨大，完整克隆超时；partial clone 延迟下载 blob，速度快。
- **影响**: 后续如需某历史 blob 会自动按需拉取；网络不稳定时子模块需重试（见 `setup/clone_submodules.ps1`）。

## D-03: Gmsh 通过 `pixi add` 补充

- **决策**: Base Version 的 `pixi.toml` 未含 Gmsh，执行 `pixi add gmsh` 补充（4.13.1）。
- **理由**: FEM 网格生成依赖 Gmsh；不修改 Base Version 源码，仅扩展环境。
- **影响**: `pixi.toml`/`pixi.lock` 有环境层改动（非源码改动），属可接受的环境配置。

## D-04: FEM 工具路径写入用户首选项

- **决策**: 用 `scripts/configure_fem_prefs.py` 将 Gmsh/CCX 路径写入 FreeCAD 用户参数。
- **理由**: FreeCAD 默认在标准位置找 ccx/gmsh，找不到会报错；Pixi 环境路径非标准。
- **影响**: 一次性配置，后续会话无需重做（除非清空用户配置）。

## D-05: 二维缺口定位为"三层缺失"

- **决策**: 确认二维载荷支持需同时修改三层：Python 数据层（维度检查）、网格映射层（`meshtools.py`）、CCX Writer 层（`write_constraint_*.py`）。
- **理由**: 端到端测试证明 Python 层不拦 Edge 引用，但网格映射 `getFacesByFace` 要求 Face，Writer 硬编码三维 surface 关键字。
- **影响**: 实现方案必须贯穿三层，不能只改单点。详见 `docs/baseline_build_report.md` 第 5 节。

## D-06: 三维回归基线已固化

- **决策**: 以"100×50×10 立方体 + 固定 + 1MPa Pressure"作为三维回归金标准。
- **理由**: 该案例求解闭环完整，结果可量化（von Mises 1.013 vs 理论 1.0）。
- **影响**: 后续任何修改后需重跑 `scripts/baseline_3d_regression.py` 对比，确保 AC-12 不回归。数据在 `gap_evidence/ccx_3d_baseline/`。

## D-07: 求解器 API 名称

- **决策**: 使用 `ObjectsFem.makeSolverCalculiXCcxTools`（注意大写 X）。
- **理由**: 曾误用 `makeSolverCalculixCcxTools` 导致 AttributeError；实际可用函数为 `makeSolverCalculiX` / `makeSolverCalculiXCcxTools` / `makeSolverElmer` / `makeSolverMystran` / `makeSolverZ88`。
- **影响**: 编写自动化脚本时用对名称。

## D-08: 验证优先用 FreeCADCmd 而非 GUI

- **决策**: 核心验证用 `FreeCADCmd <script.py>`（无 GUI 命令行），GUI 仅最终演示。
- **理由**: 命令行可脚本化、可重复、省 token；GUI 自动化不稳定（任务文档第 15 节风险控制也如此建议）。
- **影响**: 所有验收脚本走 `build/debug/bin/FreeCADCmd`。

## D-09: CalculiX 2D 语义已实证（关键）

- **决策**: 2D 边载荷 label 以本地 ccx 2.22 实测为准：`*DLOAD` 用 `P{n}`（与 3D 同格式）；`*DFLUX` 边热流必须用 **`S{n}`**（`F{n}` 被拒绝！）；`*SURFACE`/`*TIE`/`*CONTACT PAIR` 用 `S{n}` 边表面均可求解。
- **理由**: 官方文档不便抓取，实证更可靠。测试算例在 `gap_evidence/ccx_2d_semantics/`（test_p_edge / test_thermal / test_contact 全部 Job finished）。
- **影响**: HeatFlux 是唯一需要改 writer 的载荷（F→S）；Pressure/Contact/Tie writer 预期零改动。

## D-10: 纯 Python 映射方案，零 C++ 核心改动

- **决策**: 2D 边映射复用 `meshtools.get_ccxelement_edges_from_binary_search`(:294) + `get_femnodes_by_refshape` + `get_bit_pattern_dict`，不新增 C++ FemMesh API（如 getFacesByEdge）。
- **理由**: 该算法已支持 tria3/6、quad4/8 的 ccx 边号计算（现仅 ElectricChargeDensity 在用），纯 Python 免编译、迭代快。
- **影响**: Phase 1-4 全部只改 Python，改完即测；仅 Phase 5 的 GUI 过滤器改 C++。

## D-11: 2D 分支以"引用为 Edge"触发

- **决策**: 映射层 2D 路径由"引用子形状 ShapeType == Edge"触发，不依赖 solver 的 ModelSpace 设置。
- **理由**: 2D 平面网格与 3D 壳网格同为 is_face_femmesh，无法仅靠网格区分；引用类型是用户意图的直接信号，且不影响 3D（Face 引用走原路径）。
- **影响**: 3D 壳分析行为零变化；Writer 层需要 2D 判断时（heatflux facetype）用 `solver_obj.ModelSpace != "3D"`。

---

## D-12: HeatFlux writer 最终零改动（修正 D-09）

- **决策**: HeatFlux writer 无需修改。实证发现 DFlux 模式原本就用 `S` facetype；Convection/Radiation 的 `F`/`R` label 在 2D 下 ccx 内部自动重映射（films.f/radiates.f 源码确认）。
- **理由**: ccx 对 CP 单元做 F1→F3→... 重映射，用户层 label 约定 2D/3D 一致。
- **影响**: 最终只有 BodyHeatSource writer 需要改动（Total Power 面积换算）；五类载荷中四类 writer 零改动。

## D-13: 2D 材料集用 Efaces（单材料无引用场景之外）

- **决策**: `meshsetsgetter.get_element_sets_material_and_femelement_geometry` 增加分支：单材料 + 纯面网格 + 无 shell/beam/fluid 几何时，材料 elset 用 `Efaces`（C++ 网格写出器已生成该集合）。
- **理由**: 2D 网格无 `Evolumes`，ccx 报 "no material was assigned"；`Efaces` 是 C++ writeABAQUS 对面网格自动写出的集合。
- **影响**: 2D 分析无需 ShellThickness 对象即可赋予材料。

## D-14: 非协调网格的边映射歧义用质心过滤解决

- **决策**: 新增 `meshtools.filter_element_edges_by_shape_side`：二分边搜索命中共享边界两侧单元时，按单元质心是否在引用对象形状内过滤。
- **理由**: 双体接触/绑定场景中边界节点重复，`getNodesByEdge` 返回的节点集合同时命中两侧单元；质心在引用几何内是侧别的可靠判据。
- **影响**: Contact/Tie 的 dep/ind 表面正确分离（实证：13+13 元素互不相交）。

## D-15: 2D Tie 的 ccx 求解器限制（已知限制，非 FreeCAD 缺陷）

- **决策**: Tie 2D 在 FreeCAD 侧完整实现（对象/映射/.inp 结构正确），但 ccx 2.22 无法求解平面应力/应变的 tie。记录为已知限制。
- **理由**: 实证链完整：(1) gentiedmpc.f 对展开后的从面节点报 "DOF not active"（2D→3D 展开 MPC 占用 DOF）；(2) 手动 C3D8 展开 + 3D 面 tie 同样失败；(3) ccx 官方测试套件 36 个 tie 案例中无 CPS/CPE 平面单元案例（仅 CAX 轴对称）。
- **影响**: AC-05 的 FreeCAD 能力链完整；求解验证受限于上游求解器。2D Contact 可正常求解（作为绑定类需求的替代方案）。

## D-16: 测试网格策略——单体用 gmsh 直接网格，双体用 UNV 合并

- **决策**: 单板案例直接 gmsh 网格；双板接触/绑定案例分别网格化后 UNV 文本级合并（跳过 type 11 梁单元，重编号节点/单元）。
- **理由**: gmsh 对 compound 的重复边界会合并节点（无法产生非协调界面）；`get_mesh_to_solve` 只允许 analysis 中一个网格对象。
- **影响**: 接触/绑定测试可产生真实的非协调界面。

---

## 已决事项归档

- **HeatFlux Convection/Radiation 的 2D label**: 已实证——ccx 内部重映射，writer 零改动（D-12）。
- **网格映射策略**: 复用二分边搜索（D-10）+ 质心过滤（D-14）。
- **2D 单元类型**: ModelSpace 已支持（plane stress→CPS / plane strain→CPE / axisymmetric→CAX），无需额外工作。
