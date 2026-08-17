# FreeCAD 二维 FEM 实现缺陷清单

**检查日期**：2026-08-17
**检查范围**：Pressure、Heat Flux、Contact、Tie、Body Heat Source、保存恢复、三维回归及其自动化验证。
**总体结论**：Pressure、Heat Flux、Contact、保存恢复和三维回归已成功；Body Heat Source 的已测模式成功但覆盖不完整；Tie 尚未得到有效求解结果。CalculiX 2.22 源码已保存在本地，可以开展求解器级修补，但当前使用的是 Pixi 预编译程序，尚未建立本地 CalculiX C/Fortran 编译链。当前状态不应表述为“全部功能完成并通过”。

## 1. 已确认缺陷

### DEF-01：2D Tie 被误判为求解成功

- **严重程度**：高
- **涉及功能**：2D Tie、CalculiX 求解闭环、测试报告
- **现象**：`test_2d_tie.py` 输出 `PHASE 3a ALL TESTS PASSED`，但最大位移为 `65113343549.9207 mm`，明显不是有效物理解；同时生成了 `Mesh_WarnNodeMissTiedContact.nam`。
- **实际状态**：FreeCAD 已能创建 Tie 对象、映射两侧 Edge 并生成包含 `*SURFACE` 和 `*TIE` 的 `.inp`；CalculiX 2.22 未能形成有效的二维 Tie 约束解。
- **原因判断**：已验证为 CalculiX 2.22 对二维平面单元展开及 Tie MPC 处理的缺陷或限制，不是简单的 FreeCAD 输入文件语法错误。二维 CPS/CPE 单元展开产生的 MPC 与 Tie 新增 MPC 存在自由度冲突。
- **影响**：2D Tie 不能用于可信的工程求解，AC-05 只能判定为“FreeCAD 侧实现完成、求解器侧受限”。
- **临时处理**：测试必须把该场景标记为 `EXPECTED_FAILURE`、`UNSUPPORTED` 或明确失败，禁止继续报告为求解通过；在自定义 CalculiX 修复完成前，界面或求解前检查应提示该限制。
- **正式修复**：基于本地 CalculiX 2.22 源码调试二维单元展开与 `gentiedmpc.f` 等 Tie/MPC 生成路径，构建自定义 `ccx.exe`，并通过最小二维 Tie 算例、FreeCAD 端到端算例和 CalculiX 官方回归测试证明修复有效。

### DEF-02：自动化测试存在假阳性

- **严重程度**：高
- **涉及功能**：全部 `scripts/test_2d_*.py` 和三维回归脚本
- **现象**：脚本只将 Python 异常视为失败。`verify()` 返回的布尔检查结果没有断言，位移、应力、温度等数值也没有合理阈值断言。
- **证据**：Tie 得到 `6.5×10^10 mm` 的失效位移，脚本仍以退出码 0 报告全部通过。
- **影响**：日志中的 `ALL TESTS PASSED` 不能作为独立验收证据；输入关键字缺失、映射集合为空或结果发散时仍可能误报成功。
- **建议**：为每个检查增加硬断言，并至少验证：
  - 必需的 CalculiX 关键字和非空映射集合；
  - 求解器返回状态及警告文件；
  - 结果节点数量；
  - 位移、应力、温度与解析值或基线值的容差；
  - 所有 `verify()` 布尔项必须为 `True`。

### DEF-03：Heat Flux GUI 允许 Face 和 Edge 混选

- **严重程度**：中
- **涉及功能**：`TaskFemConstraintHeatflux.cpp`
- **现象**：界面分别接受 Face 和 Edge，但未确保同一个 Heat Flux 约束内的所有引用类型一致。
- **影响**：用户可创建同时包含三维 Face 与二维 Edge 的约束，下游映射语义不明确，可能生成不完整输入或运行时错误。
- **建议**：参考 Pressure 的实现，在加入新引用前比较已有引用类型；一个约束只能全部为 Face 或全部为 Edge。

### DEF-04：Contact GUI 未校验 master/slave 类型一致

- **严重程度**：中
- **涉及功能**：`TaskFemConstraintContact.cpp`
- **现象**：slave 和 master 各自允许选择 Face 或 Edge，但未阻止一侧为 Face、另一侧为 Edge。
- **影响**：混合引用会落入不兼容的后端分支，可能把 Edge 传给只接受 Face 的网格 API，并在写入 `.inp` 前后失败。
- **建议**：第二侧加入时必须与第一侧的子元素类型一致；错误提示应明确说明 3D 使用 Face/Face，2D 使用 Edge/Edge。

### DEF-05：Heat Flux Edge 映射未应用全局 Placement

- **严重程度**：中
- **涉及功能**：`meshsetsgetter.py` 的二维 Heat Flux Edge 映射
- **现象**：新增分支使用 `o.Shape.getElement(elem)` 得到局部坐标中的 Edge，再直接调用 `getNodesByEdge()`；没有像 Pressure 和通用引用映射那样转换至对象的全局 Placement。
- **影响**：当前零 Placement 测试可以通过，但对象位于 Part 容器、App::Link 或具有平移/旋转 Placement 时，可能找不到正确节点或映射到空集合。
- **建议**：统一使用 `meshtools.sub_shape_at_global_placement()` 或 `get_femnodes_by_refshape()`，并增加带平移、旋转和嵌套容器的回归测试。

### DEF-06：自动化脚本硬编码本机绝对路径

- **严重程度**：中
- **涉及功能**：`scripts/test_2d_*.py`、证据输出目录
- **现象**：多份脚本将输出目录写死为 `C:\Users\16655\Desktop\FreeCAD\gap_evidence\...`。
- **影响**：脚本换用户、换机器或移动工作区后不能直接运行，不满足可移植、可集成的测试要求。
- **建议**：基于脚本位置或仓库根目录计算路径，并允许通过命令行参数或环境变量覆盖输出目录。

## 2. 验证覆盖不足

### GAP-01：Body Heat Source 的 Total Power 分支未测试，且厚度语义未确定

- **严重程度**：中
- **现状**：端到端用例只使用 `Dissipation Rate` 模式；本次修改的二维 `Total Power / Area` 换算分支没有被执行。当前代码隐含采用“单位厚度”的二维模型，但需求尚未明确应使用单位厚度还是用户指定的实际厚度。
- **风险**：若产品语义要求实际厚度，当前 `TotalPower / Area` 会产生错误的体积热源；即使采用单位厚度，单位换算或 Face 面积读取错误也不会被现有测试发现。
- **建议**：先形成厚度语义决策：单位厚度时明确记录该约定；实际厚度时从二维模型参数取得厚度并按 `TotalPower / (Area × Thickness)` 换算。决策后新增可解析的 Total Power 稳态导热用例，校验 `.inp` 中的 `BF` 数值和最终温度。

### GAP-02：缺少非零 Placement 的二维载荷测试

- **严重程度**：中
- **现状**：Pressure、Heat Flux、Contact 和 Tie 用例均主要使用全局原点附近、无容器变换的几何。
- **风险**：全局/局部坐标转换问题无法暴露，尤其是 Heat Flux Edge 映射。
- **建议**：至少增加平移、旋转及 Part 容器内对象三类测试。

### GAP-03：GUI 仅完成编译验证，缺少人工交互验收记录

- **严重程度**：低
- **现状**：`FemGui.pyd` 已成功重新链接，但尚无完整记录证明 Pressure、Heat Flux、Contact 和 Tie 的 Edge 选择、删除、重开任务面板及错误提示均符合预期。
- **建议**：按功能逐项执行 GUI 演示，并保存截图或操作记录。

### GAP-04：测试尚未纳入 FreeCAD femtest/CTest 运行器

- **严重程度**：低
- **现状**：二维测试位于顶层 `scripts/`，依赖人工逐个通过 `FreeCADCmd` 执行。
- **影响**：常规 CI 或 FreeCAD 测试运行器不会自动发现回归。
- **建议**：将稳定用例迁入 `src/Mod/Fem/femtest/`，并保留求解器存在性检测及明确的跳过条件。

## 3. 尚未解决的阻塞项

### BLOCK-01：2D Tie 的 CalculiX 源码修复尚未实施

- **优先级**：高
- **本地源码**：`gap_evidence/CalculiX/ccx_2.22/`，包含 `src/` 与官方 `test/`。
- **当前运行程序**：FreeCAD 实际调用 `FreeCAD/.pixi/envs/default/Library/bin/ccx.exe`，这是 Pixi 提供的预编译 CalculiX 2.22，并非由本地源码构建。
- **当前环境缺口**：Pixi 环境中没有 `gcc`、`gfortran` 和 `make`；CalculiX 构建还需要 SPOOLES、ARPACK 等依赖。FreeCAD 使用的 MSVC 本身不能编译 CalculiX 的 Fortran 源码。
- **必须完成的工作**：
  1. 建立独立且可复现的 CalculiX C/Fortran 构建环境及依赖；
  2. 固化最小 CPS/CPE Tie 失败算例；
  3. 调试二维单元展开、已有 MPC 与 Tie MPC 的生成顺序和自由度占用；
  4. 修复求解器源码并构建自定义 `ccx.exe`；
  5. 验证约束传力、位移和应力，而不仅是进程退出码；
  6. 执行 CalculiX 官方测试集及 FreeCAD 的全部二维、热分析和三维回归；
  7. 将 FreeCAD 配置为使用验证后的自定义程序。
- **完成标准**：二维 Tie 结果满足解析解或可信参考解容差，不产生缺失 Tie 节点警告，且其他 CalculiX/FreeCAD 回归无退化。

### BLOCK-02：2D Body Heat Source Total Power 厚度语义尚未决策

- **优先级**：高
- **待决策内容**：二维 Total Power 代表单位厚度模型的总功率，还是具有实际厚度的模型总功率。
- **影响**：在该决策完成前，无法最终确认当前 `TotalPower / Area` 换算的物理正确性，也无法定义可靠的验收预期值。
- **完成标准**：形成明确技术决策，完成相应 writer 实现、单位测试和端到端解析验证。

> 只有将 BLOCK-01 实际修复，才能宣称五类载荷/约束均完成 CalculiX 有效求解闭环。若项目决定不维护自定义 CalculiX，则必须把二维 Tie 明确列为不支持能力，而不能列为通过。

## 4. 状态说明

以下项目已经复跑确认成功，不属于当前缺陷：

- **2D Pressure**：边压力映射、`.inp` 写入和求解结果正确；最大位移约 `0.000473837 mm`。
- **2D Heat Flux（DFlux）**：边热流映射和温度结果正确；最高温度 `301.667 K`。
- **2D Contact**：两侧表面集合正确分离，CalculiX 求解结果合理。
- **2D Body Heat Source（Dissipation Rate）**：求解成功；最高温度 `365.881 K`。
- **保存恢复**：6 类 FEM 对象、引用和参数恢复无差异。
- **三维回归**：最大位移约 `0.000471280 mm`、von Mises 约 `1.013327 MPa`，与基线一致。
- **构建**：Debug 增量构建成功，C++ GUI 和 Python 部署文件已更新。

## 5. 建议修复优先级

1. 修正自动化测试的假阳性判定；在求解器修复完成前，将 Tie 明确标记为预期失败或暂不支持。
2. 确定 2D Body Heat Source Total Power 的厚度语义，随后实现正确换算并增加解析端到端验证。
3. 建立 CalculiX C/Fortran 构建环境，修补二维 Tie/MPC 冲突，构建自定义 `ccx.exe` 并执行完整求解器回归。
4. 补齐 Heat Flux、Contact 的 Face/Edge 类型一致性检查。
5. 修复 Heat Flux Edge 的全局 Placement 映射并增加变换几何测试。
6. 消除测试脚本的绝对路径，随后集成到 femtest/CTest。
7. 完成 GUI 人工交互验收并留存证据。
