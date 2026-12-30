# SPDX-License-Identifier: GPL-3.0-only
<#
.SYNOPSIS
Build ScrapRollMotion.dll with MSVC x64 and an existing CommonLibF4 SDK.
.DESCRIPTION
SdkDir contains vendor\commonlibf4 and build\windows\x64\releasedbg.
SpdlogRoot contains include\spdlog and lib\spdlog.lib. Use the same compiled
spdlog 1.16.0 with std_format and wchar enabled as the SDK. The build runs
offline and writes its result to build\Native. It never launches the game.
.EXAMPLE
.\native\build.ps1 -SdkDir D:\SDK\Fallout4 -SpdlogRoot D:\SDK\spdlog
.EXAMPLE
.\native\build.ps1
Uses SCRAPROLL_NATIVE_SDK and SPDLOG_ROOT from the environment.
#>
[CmdletBinding()]
param(
    [switch]$Diagnostics,
    [Alias('SDK')][string]$SdkDir = $env:SCRAPROLL_NATIVE_SDK,
    [string]$SpdlogRoot = $env:SPDLOG_ROOT,
    [string]$Source = (Join-Path -Path $PSScriptRoot -ChildPath 'Motion.cpp'),
    [string]$OutputDir = (Join-Path -Path $PSScriptRoot -ChildPath '..\build\Native')
)

$ErrorActionPreference = 'Stop'
if (!$SdkDir -or !$SpdlogRoot) {
    throw 'Specify -SdkDir and -SpdlogRoot or set SCRAPROLL_NATIVE_SDK and SPDLOG_ROOT.'
}
$sdkPath = (Resolve-Path -LiteralPath $SdkDir).Path
$spd = (Resolve-Path -LiteralPath $SpdlogRoot).Path
$src = (Resolve-Path -LiteralPath $Source).Path
$srcDir = Split-Path -Path $src -Parent
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
$common = Join-Path -Path $sdkPath -ChildPath 'vendor\commonlibf4'
$libs = Join-Path -Path $sdkPath -ChildPath 'build\windows\x64\releasedbg'
$api = Join-Path -Path $common -ChildPath 'src\F4SE\API.cpp'
$pch = Join-Path -Path $common -ChildPath 'include\F4SE\Impl\PCH.h'
foreach ($path in ($src, $api, $pch, "$common\include\F4SE\F4SE.h",
                   "$common\lib\commonlib-shared\include\REL\REL.h", "$libs\commonlibf4.lib",
                   "$libs\commonlib-shared.lib", "$spd\include\spdlog\spdlog.h", "$spd\lib\spdlog.lib")) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing native input $path" }
}

if (!$env:VSCMD_VER -or $env:VSCMD_ARG_TGT_ARCH -ne 'x64') {
    $vswhere = Join-Path -Path ([Environment]::GetFolderPath('ProgramFilesX86')) -ChildPath 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (!(Test-Path -LiteralPath $vswhere -PathType Leaf)) {
        throw 'Open an x64 Visual Studio Developer PowerShell with MSVC and a Windows SDK.'
    }
    $vs = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (!$vs) { throw 'Install the x64 C++ build tools for Visual Studio.' }
    $shell = Join-Path -Path $vs -ChildPath 'Common7\Tools\Launch-VsDevShell.ps1'
    & $shell -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
}

$null = [IO.Directory]::CreateDirectory($out)
$work = Join-Path -Path $out -ChildPath ("compile-" + [Guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($work)
$module = [IO.Path]::GetFileNameWithoutExtension($src)
if ($module -ne 'Motion') { throw 'Unknown Scrap Roll module.' }
$name = "ScrapRoll$module.dll"
$target = Join-Path -Path $out -ChildPath $name
$previousTemp = $env:TEMP
$previousTmp = $env:TMP
Push-Location -LiteralPath $work
try {
    $env:TEMP = $work
    $env:TMP = $work
    $compile = @(
        '/nologo', '/c', '/MD', '/O2', '/std:c++23preview', '/EHsc', '/permissive-', '/bigobj',
        '/utf-8', '/cgthreads1', '/Zc:preprocessor', '/Zc:enumTypes', '/Zc:templateScope',
        '/DNOMINMAX', '/DWIN32_LEAN_AND_MEAN', '/DCOMMONLIB_RUNTIMECOUNT=3', '/DNDEBUG',
        '/DSPDLOG_COMPILED_LIB', '/DSPDLOG_USE_STD_FORMAT', '/DSPDLOG_WCHAR_TO_UTF8_SUPPORT',
        "/I$common\include", "/I$common\lib\commonlib-shared\include",
        "/I$common\lib\dearmoddingui-api\include", "/I$spd\include",
        '/experimental:deterministic', "/pathmap:$sdkPath=SDK", "/pathmap:$spd=spdlog",
        "/pathmap:$srcDir=ScrapRoll\native", "/pathmap:$work=ScrapRoll\build"
    )
    if ($Diagnostics) { $compile += '/DSCRAPROLL_DIAGNOSTICS' }
    # The cached API object can retain an absolute Interfaces.h diagnostic
    # path. Compile the unmodified SDK translation unit with the same mapping.
    & cl.exe @compile "/FI$pch" '/FoCommonLibAPI.obj' $api
    if ($LASTEXITCODE) { throw "SDK compilation failed with exit $LASTEXITCODE" }
    & cl.exe @compile '/FoPlugin.obj' $src
    if ($LASTEXITCODE) { throw "Plugin compilation failed with exit $LASTEXITCODE" }

    $link = @(
        '/nologo', '/DLL', '/machine:x64', '/Brepro', '/incremental:no', '/opt:ref', '/opt:icf',
        "/out:$name", "/libpath:$libs", "/libpath:$spd\lib", 'Plugin.obj', 'CommonLibAPI.obj',
        'commonlibf4.lib', 'commonlib-shared.lib', 'spdlog.lib', 'advapi32.lib', 'bcrypt.lib',
        'd3d11.lib', 'd3dcompiler.lib', 'dbghelp.lib', 'dxgi.lib', 'ole32.lib', 'shell32.lib',
        'user32.lib', 'version.lib', 'ws2_32.lib'
    )
    & link.exe @link
    if ($LASTEXITCODE) { throw "DLL link failed with exit $LASTEXITCODE" }
    $exports = & dumpbin.exe /nologo /exports $name
    if ($LASTEXITCODE) { throw 'Could not inspect F4SE exports.' }
    foreach ($symbol in ('F4SEPlugin_Load', 'F4SEPlugin_Version')) {
        if (!($exports -match "\s$symbol\s*$")) { throw "Missing DLL export $symbol" }
    }
    $built = Join-Path -Path $work -ChildPath $name
    $bytes = [IO.File]::ReadAllBytes($built)
    foreach ($text in ([Text.Encoding]::ASCII.GetString($bytes), [Text.Encoding]::Unicode.GetString($bytes),
                       [Text.Encoding]::Unicode.GetString($bytes, 1, $bytes.Length - 1))) {
        if ($text -match '(?i)[A-Z]:[\\/]Users[\\/]') { throw 'A user directory is embedded in the DLL.' }
        foreach ($root in ($sdkPath, $spd, $srcDir, $work)) {
            if ($text.Replace('/', '\').IndexOf($root, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
                throw 'A local build directory is embedded in the DLL. Rebuild the SDK libraries with /pathmap.'
            }
        }
    }
    [IO.File]::Copy($built, $target, $true)
    Write-Output "Built $target"
    Get-FileHash -LiteralPath $target -Algorithm SHA256
} finally {
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
    Pop-Location
    foreach ($file in ('Plugin.obj', 'CommonLibAPI.obj', $name, "ScrapRoll$module.lib", "ScrapRoll$module.exp")) {
        $artifact = Join-Path -Path $work -ChildPath $file
        if (Test-Path -LiteralPath $artifact -PathType Leaf) { Remove-Item -LiteralPath $artifact -Force }
    }
    if (!(Get-ChildItem -LiteralPath $work -Force)) { [IO.Directory]::Delete($work, $false) }
}
