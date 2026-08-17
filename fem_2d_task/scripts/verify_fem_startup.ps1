<#
    FreeCAD FEM 启动验证脚本

    功能：验证 FreeCAD 构建产物可正常启动，FEM Workbench 可加载，
          CalculiX 求解器可调用

    前置条件：已完成基线构建
#>

param(
    [string]$WorkDir = "C:\Users\16655\Desktop\FreeCAD",
    [string]$FreeCADExe = ""  # 留空则自动查找
)

$ErrorActionPreference = "Stop"
$RepoDir = Join-Path $WorkDir "FreeCAD"
$BuildDir = Join-Path $RepoDir "build"
$LogDir = Join-Path $WorkDir "logs"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

Write-Host "============================================" -ForegroundColor Cyan
Write-Host " FreeCAD FEM 启动验证" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# ============================================================
# Step 1: 查找 FreeCAD 可执行文件
# ============================================================
function Find-FreeCADExe {
    if ($FreeCADExe -and (Test-Path $FreeCADExe)) {
        return $FreeCADExe
    }

    # 搜索构建目录
    $candidates = @(
        (Join-Path $BuildDir "bin\FreeCAD.exe"),
        (Join-Path $BuildDir "bin\FreeCADCmd.exe"),
        (Join-Path $BuildDir "Release\bin\FreeCAD.exe"),
        (Join-Path $BuildDir "Release\bin\FreeCADCmd.exe")
    )

    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }

    # Pixi 构建可能在不同位置
    $pixiBuilds = Get-ChildItem -Path $RepoDir -Recurse -Filter "FreeCADCmd.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($pixiBuilds) { return $pixiBuilds.FullName }

    return $null
}

# ============================================================
# Step 2: FEM 模块加载测试（使用 FreeCADCmd）
# ============================================================
function Test-FEMLoad {
    param([string]$ExePath)

    Write-Host "[Test 1] FEM Workbench 加载测试..." -ForegroundColor Yellow

    $testScript = @"
import sys
try:
    import FreeCAD
    import Fem
    import femmesh.femmesh2mesh
    import feminput.input_ccx
    print("FEM_LOAD_OK")
    print(f"FreeCAD version: {FreeCAD.Version()[0]}.{FreeCAD.Version()[1]}")
    print(f"FEM module path: {Fem.__file__}")
    sys.exit(0)
except Exception as e:
    print(f"FEM_LOAD_FAILED: {e}")
    sys.exit(1)
"@

    $scriptFile = Join-Path $env:TEMP "test_fem_load.py"
    Set-Content -Path $scriptFile -Value $testScript -Encoding UTF8

    $output = & $ExePath --run-python $scriptFile 2>&1
    $exitCode = $LASTEXITCODE

    if ($output -match "FEM_LOAD_OK") {
        Write-Host "  FEM 模块加载: OK" -ForegroundColor Green
        $output | ForEach-Object { Write-Host "    $_" -ForegroundColor White }
        return $true
    } else {
        Write-Host "  FEM 模块加载: FAILED" -ForegroundColor Red
        $output | ForEach-Object { Write-Host "    $_" -ForegroundColor Red }
        return $false
    }
}

# ============================================================
# Step 3: CalculiX 可用性测试
# ============================================================
function Test-CalculiX {
    Write-Host "[Test 2] CalculiX 求解器可用性..." -ForegroundColor Yellow

    # 常见 CalculiX 命令名
    $ccxNames = @("ccx", "ccx_static", "CalculiX", "ccx.exe")

    foreach ($name in $ccxNames) {
        $ccxCmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($ccxCmd) {
            Write-Host "  CalculiX 找到: $($ccxCmd.Source)" -ForegroundColor Green
            $version = & $name --version 2>&1 | Select-Object -First 2
            $version | ForEach-Object { Write-Host "    $_" -ForegroundColor White }
            return $true
        }
    }

    # 在 Pixi 环境中查找
    $pixiCcx = Join-Path $RepoDir ".pixi\envs\default\Library\bin\ccx.exe"
    if (Test-Path $pixiCcx) {
        Write-Host "  CalculiX 找到 (Pixi): $pixiCcx" -ForegroundColor Green
        return $true
    }

    # 在 conda-forge 路径查找
    $condaCcx = Get-ChildItem -Path $RepoDir -Recurse -Filter "ccx.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($condaCcx) {
        Write-Host "  CalculiX 找到: $($condaCcx.FullName)" -ForegroundColor Green
        return $true
    }

    Write-Host "  CalculiX 未找到" -ForegroundColor DarkYellow
    Write-Host "  安装方式: pixi add calculix / conda install -c conda-forge calculix" -ForegroundColor White
    Write-Host "  或下载: https://github.com/niclas-2109/ccx_builds (Windows builds)" -ForegroundColor White
    return $false
}

# ============================================================
# Step 4: 二维 FEM 基线能力测试（验证当前缺口）
# ============================================================
function Test-2DBaseline {
    param([string]$ExePath)

    Write-Host "[Test 3] 二维 FEM 基线能力测试（验证缺口）..." -ForegroundColor Yellow

    $testScript = @"
import sys
try:
    import FreeCAD
    import Part
    import Fem
    import ObjectsFem

    # 创建测试文档
    doc = FreeCAD.newDocument("Test2D")

    # 创建二维矩形 (平面 Face)
    rect = Part.makePlane(100, 50)  # 100x50 mm 矩形
    obj = doc.addObject("Part::Feature", "Plate2D")
    obj.Shape = rect

    # 创建 FEM Analysis
    analysis = ObjectsFem.makeAnalysis(doc, "Analysis")

    # 尝试创建 Pressure constraint
    pressure = ObjectsFem.makeConstraintPressure(doc, "Pressure")
    analysis.addObject(pressure)

    # 获取 Edge 引用
    edges = obj.Shape.Edges
    print(f"Shape has {len(edges)} edges, {len(obj.Shape.Faces)} faces")
    print(f"Shape type: {obj.Shape.ShapeType}")

    # 尝试设置 Edge 引用到 Pressure
    # 在 Base Version 中，Pressure 可能只接受 Face 引用
    try:
        pressure.References = [(obj, "Edge1")]
        print("PRESSURE_EDGE_REF: Accepted (may already work)")
    except Exception as e:
        print(f"PRESSURE_EDGE_REF: Rejected - {e}")

    print("2D_BASELINE_TEST_COMPLETE")
    sys.exit(0)
except Exception as e:
    print(f"2D_BASELINE_FAILED: {e}")
    sys.exit(1)
"@

    $scriptFile = Join-Path $env:TEMP "test_2d_baseline.py"
    Set-Content -Path $scriptFile -Value $testScript -Encoding UTF8

    $output = & $ExePath --run-python $scriptFile 2>&1

    if ($output -match "2D_BASELINE_TEST_COMPLETE") {
        Write-Host "  基线测试完成" -ForegroundColor Green
    }

    $output | ForEach-Object { Write-Host "    $_" -ForegroundColor White }
}

# ============================================================
# 主流程
# ============================================================

$exe = Find-FreeCADExe
if (-not $exe) {
    Write-Host "  FreeCAD 可执行文件未找到！" -ForegroundColor Red
    Write-Host "  请先完成基线构建: .\setup\build_baseline.ps1" -ForegroundColor Red
    Write-Host ""
    Write-Host "  或指定路径: .\scripts\verify_fem_startup.ps1 -FreeCADExe <path>" -ForegroundColor White
    exit 1
}

Write-Host "  FreeCAD: $exe" -ForegroundColor White
Write-Host ""

$femOk = Test-FEMLoad $exe
$ccxOk = Test-CalculiX

if ($femOk) {
    Test-2DBaseline $exe
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host " 验证总结" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  FEM 模块:    $(if ($femOk) { 'PASS' } else { 'FAIL' })" -ForegroundColor $(if ($femOk) { 'Green' } else { 'Red' })
Write-Host "  CalculiX:    $(if ($ccxOk) { 'PASS' } else { 'WARN - 需安装' })" -ForegroundColor $(if ($ccxOk) { 'Green' } else { 'DarkYellow' })
Write-Host ""
