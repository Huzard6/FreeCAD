# FreeCAD FEM 成功测试案例说明

本目录包含五个已经完成 CalculiX 求解、并将结果保存到 FreeCAD 文档中的测试案例。每个 `.FCStd` 文件均包含几何模型、材料、约束、网格、求解器设置和已导入的结果，无需重新求解即可查看。

## 使用的 FreeCAD

建议使用本项目构建的 FreeCAD 打开文件：

`C:\Users\16655\Desktop\FreeCAD\FreeCAD\build\debug\bin\FreeCAD.exe`

也可以先启动该 FreeCAD，再通过“文件 → 打开”选择本目录中的 `.FCStd` 文件。

## 通用结果查看方法

1. 打开一个 `.FCStd` 文件并切换到 **FEM** 工作台。
2. 在模型树中展开 `Analysis`。
3. `CCX_Results` 是保存数值数组的结果数据对象；选中它后可以在属性面板中检查 `Stats`、`DisplacementLengths`、`vonMises` 或 `Temperature` 等数据。
4. 双击 `Pipeline_CCX_Results` 打开结果显示任务面板。云图和变形显示应通过 Pipeline 控制，而不是双击 `CCX_Results`。
5. 在 Pipeline 面板中选择 `Surface` 显示模式，再选择需要查看的结果字段。
6. 如果对象前的眼睛图标关闭，可选中对象并按空格键切换可见性。为避免原始网格遮挡结果，可以隐藏 `Mesh`，显示 `Pipeline_CCX_Results`。

如果双击现有 Pipeline 没有反应，可以删除 `Pipeline_CCX_Results`，选中 `CCX_Results`，再执行“结果 → 从结果创建后处理管线（Post pipeline from result）”。结果数据仍然保存在文档中。

机械分析建议查看：

- `Displacement magnitude`：总位移大小。
- `X/Y/Z displacement`：各方向位移。
- `von Mises stress`：范式等效应力。
- `Displacement Scaling`：放大变形外观。位移很小时需要提高缩放系数才能明显看到变形。

热分析建议查看：

- `Temperature`：温度场。
- 温度范围较小时，可以手动缩小颜色图例的最小值和最大值，以增强色彩对比。

## 01_2D_Pressure.FCStd

### 代表的功能

验证二维平面应力模型能够把几何 Edge 映射为 CalculiX 二维单元边，并正确写入、求解 Pressure 边压力。

### 模型与边界条件

- 尺寸：`100 mm × 50 mm` 矩形板。
- 材料：钢，弹性模量 `210000 MPa`，泊松比 `0.30`。
- 分析类型：二维平面应力静力分析。
- 左边界：固定。
- 右边界：施加 `1 MPa` 压力。

### 已保存结果

- 结果节点：86。
- 最大位移：约 `0.000473837 mm`。
- 最大 von Mises 应力：约 `1.016 MPa`。
- 位移与简化解析参考值约 `0.000476 mm` 一致。

### 推荐查看

双击 `Pipeline_CCX_Results`，选择 `Displacement magnitude` 或 `von Mises stress`。由于最大位移不足 `0.5 μm`，应提高 `Displacement Scaling` 才能明显看到变形。

## 02_2D_HeatFlux.FCStd

### 代表的功能

验证二维边界 Heat Flux（DFlux）能够从 Edge 映射到二维单元边，并完成稳态导热求解。

### 模型与边界条件

- 尺寸：`100 mm × 50 mm` 矩形板。
- 分析类型：二维稳态热传导。
- 左边界温度：`300 K`。
- 右边界：施加热流。
- 材料导热系数：`60 W/(m·K)`。

### 已保存结果

- 结果节点：86。
- 最低温度：`300 K`。
- 最高温度：`301.667 K`。
- 温升与一维稳态导热参考解一致。

### 推荐查看

双击 `Pipeline_CCX_Results`，选择 `Temperature`。温差只有约 `1.667 K`，如果颜色不清楚，应把色标范围调整到接近 `300–301.667 K`。

## 03_2D_Contact.FCStd

### 代表的功能

验证二维 Contact 的 dependent/independent Edge 能够分别映射为不重叠的 CalculiX 表面，并通过接触关系在两块板之间传递载荷。

### 模型与边界条件

- 两块相邻的二维平面应力板。
- 下板设置固定约束。
- 两板交界边定义 Contact。
- 上板加载，通过接触把载荷传递到下板。

### 已保存结果

- 结果节点：82。
- 最大位移：约 `0.000148473 mm`。
- 最大 von Mises 应力：约 `1.005 MPa`。
- dependent 和 independent 表面各包含 13 个单元边，且集合互不重叠。

### 推荐查看

双击 `Pipeline_CCX_Results`，选择 `Displacement magnitude` 或 `von Mises stress`，并适当提高变形缩放系数。可同时观察上下板是否保持接触以及载荷是否传递到下板。

## 04_2D_BodyHeatSource.FCStd

### 代表的功能

验证二维 Face 域能够映射为二维单元集合，并使用 Body Heat Source 的 **Dissipation Rate** 模式完成体热源稳态导热求解。

### 模型与边界条件

- 尺寸：`100 mm × 50 mm` 矩形导热板。
- 左边界温度：`300 K`。
- 整个二维 Face 域施加体热源。
- 模式：`Dissipation Rate`。

### 已保存结果

- 结果节点：86。
- 最低温度：`300 K`。
- 最高温度：`365.881 K`。
- 与解析参考值约 `365.83 K` 一致。

### 推荐查看

双击 `Pipeline_CCX_Results` 并选择 `Temperature`，应看到温度从固定温度边界向另一侧逐渐升高。

### 范围说明

该文件只证明 `Dissipation Rate` 模式成功，不代表 `Total Power` 模式已经验证。二维 Total Power 的厚度及面积换算语义仍需单独确认。

## 05_3D_Pressure_Regression.FCStd

### 代表的功能

这是三维回归案例，用于确认增加二维 FEM 支持后，原有三维实体 Pressure 分析没有发生退化。

### 模型与边界条件

- 尺寸：`100 mm × 50 mm × 10 mm` 三维实体块。
- 一端面固定。
- 相对端面施加 `1 MPa` 压力。
- 使用三维四面体实体单元。

### 已保存结果

- 结果节点：182。
- 最大位移：约 `0.000471280 mm`。
- 最大 von Mises 应力：约 `1.013 MPa`。
- 结果与修改前的三维基准一致。

### 推荐查看

双击 `Pipeline_CCX_Results`，选择 `Displacement magnitude` 或 `von Mises stress`。旋转模型可检查三维实体的应力和位移分布。

## 验证状态汇总

| 文件 | 验证功能 | 结果状态 |
|---|---|---|
| `01_2D_Pressure.FCStd` | 2D Edge Pressure | 已求解并重新打开验证 |
| `02_2D_HeatFlux.FCStd` | 2D Edge DFlux | 已求解并重新打开验证 |
| `03_2D_Contact.FCStd` | 2D Edge Contact | 已求解并重新打开验证 |
| `04_2D_BodyHeatSource.FCStd` | 2D Face Dissipation Rate | 已求解并重新打开验证 |
| `05_3D_Pressure_Regression.FCStd` | 3D Pressure 回归 | 已求解并重新打开验证 |

机器可读的结果范围和节点数量记录在 `manifest.json` 中。

## 未包含的功能

本目录不包含 2D Tie 成功案例。当前 2D Tie 虽然能够生成 `*SURFACE` 和 `*TIE` 输入，但本地非协调网格算例出现缺失 Tie 节点警告和异常大位移，尚不能作为有效求解结果展示。
