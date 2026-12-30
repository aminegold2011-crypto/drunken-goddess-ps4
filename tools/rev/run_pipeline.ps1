<#
.SYNOPSIS
  End-to-end reproducible decompilation pipeline for p01 (UE5 shipping exe).

.DESCRIPTION
  Steps:
    1. Ensure the pinned toolchain (Ghidra 12.2 + Temurin JDK 25.0.5.1+2) via install_tools.ps1
    2. Ensure/verify the original exe (pinned SHA-256; calls ..\bin\ps4-fetch.py ensure if missing)
    3. PE metadata: pe_meta.py -> analysis/rev/{pe_meta,imports,exports,vtables_rtti}.json
    4. UE reflection tables: native_reflection.py -> work/native_functions.jsonl,
       analysis/rev/{ue_reflection_tables,native_reflection_summary}.json
    5. Full Ghidra headless auto-analysis (PreAnalyzeConfig.java disables Create Address Tables,
       x86 Constant Reference Analyzer and Decompiler Parameter ID, which OOM or thrash on this
       151 MB exe on a 16 GB host) + ExportDerived.java raw export (cached in -WorkRoot) ->
       raw/{functions,call_edges,strings}.jsonl, export_summary.json
    6. Decompile targeted key functions: DecompileTargets.java -> analysis/rev/decompiled/*.c
    7. Compact / split indexes: build_indexes.py -> analysis/rev/* (manifest: index_manifest.json)
    8. Key-function map: build_key_functions.py -> analysis/rev/key_functions.json
    9. Verify every dataset/part/hash/JSON line: verify_indexes.py
   10. Write analysis/rev/pipeline_run.json (commands, versions, hashes, runtimes;
       when -SkipAnalyze is used, analysis_cache records the earlier analysis start/end
       timestamps from logs/analyze_time.txt)

  Raw outputs (project DB, raw JSONL, logs) live under -WorkRoot (default
  C:\dgps4-cache\rev-work) and are never committed.

.PARAMETER SkipAnalyze
  Reuse an existing completed raw export (raw/export_summary.json) and project.
  Fails if the export is missing. DecompileTargets still runs unless -SkipDecompile
  is also given.

.PARAMETER ForceAnalyze
  Delete the cached Ghidra project/raw export and rerun full auto-analysis.

.PARAMETER SkipDecompile
  Skip DecompileTargets.java (keeps existing analysis/rev/decompiled output).

.PARAMETER TimeoutSeconds
  Ghidra -analysisTimeoutPerFile (default 7200 = 2 hours).

.EXAMPLE
  pwsh -NoProfile -File tools/rev/run_pipeline.ps1
#>
[CmdletBinding()]
param(
    [string]$Exe = '',
    [string]$WorkRoot = $(if ($env:DG_REV_WORK) { $env:DG_REV_WORK } else { 'C:\dgps4-cache\rev-work' }),
    [string]$ToolsRoot = $(if ($env:DG_REV_TOOLS) { $env:DG_REV_TOOLS } else { 'C:\dgps4-cache\rev-tools' }),
    [string]$OutDir = 'analysis\rev',
    [int]$TimeoutSeconds = 7200,
    [int]$MaxCpu = 4,
    [string]$GhidraMaxMem = '12G',
    [switch]$SkipInstall,
    [switch]$SkipAnalyze,
    [switch]$ForceAnalyze,
    [switch]$SkipDecompile
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
if (-not [IO.Path]::IsPathRooted($Exe) -or [string]::IsNullOrWhiteSpace($Exe)) {
    $Exe = Join-Path $env:USERPROFILE 'dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
    if (-not (Test-Path -LiteralPath $Exe)) {
        $Exe = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
    }
}
$ExeSha = '9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082'
$ExpectedExeSize = 151393064
$ProgramName = 'PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe'
$ProjectDirName = 'dg_p01'

if (-not [IO.Path]::IsPathRooted($OutDir)) { $OutDir = Join-Path $RepoRoot $OutDir }
$OutDir = [IO.Path]::GetFullPath($OutDir)
$WorkRoot = [IO.Path]::GetFullPath($WorkRoot)
$RawDir = Join-Path $WorkRoot 'raw'
$ProjParent = Join-Path $WorkRoot 'ghidra_proj'
$LogDir = Join-Path $WorkRoot 'logs'
$GhidraScriptDir = Join-Path $PSScriptRoot 'ghidra_scripts'

New-Item -ItemType Directory -Force -Path $OutDir, $WorkRoot, $RawDir, $ProjParent, $LogDir | Out-Null

$runStart = Get-Date
$steps = [System.Collections.Generic.List[object]]::new()
$script:StageTimings = [ordered]@{}

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

function Write-Log([string]$Message) {
    $line = "[{0}] {1}" -f ((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')), $Message
    Write-Host $line
}

function Invoke-Step {
    param(
        [string]$Name,
        [string]$FilePath,
        [string[]]$Arguments,
        [string]$LogFile,
        [switch]$AllowFailure
    )
    Write-Log "STEP $Name : $FilePath $($Arguments -join ' ')"
    $t0 = Get-Date
    $output = & $FilePath @Arguments 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $elapsed = [math]::Round(((Get-Date) - $t0).TotalSeconds, 2)
    if ($LogFile) {
        $output | Set-Content -LiteralPath $LogFile -Encoding utf8
    }
    $tail = @($output | Select-Object -Last 8)
    foreach ($l in $tail) { Write-Host "    $l" }
    $script:Steps.Add([ordered]@{
        step = $Name
        command = "$FilePath $($Arguments -join ' ')"
        exit_code = $code
        seconds = $elapsed
        log = $(if ($LogFile) { $LogFile } else { $null })
    })
    $script:StageTimings[$Name] = $elapsed
    Write-Log "STEP $Name done exit=$code in ${elapsed}s"
    if ($code -ne 0 -and -not $AllowFailure) {
        throw "step $Name failed with exit code $code (log: $LogFile)"
    }
    return $tail
}

# --- 1. Toolchain -----------------------------------------------------------
if (-not $SkipInstall) {
    & (Join-Path $PSScriptRoot 'install_tools.ps1') -ToolsRoot $ToolsRoot
    if (-not $?) { throw 'install_tools.ps1 failed' }
}
$toolsJsonPath = Join-Path $ToolsRoot 'rev_tools.json'
if (-not (Test-Path -LiteralPath $toolsJsonPath)) {
    throw "missing $toolsJsonPath (run install_tools.ps1 without -SkipInstall)"
}
$tools = Get-Content -LiteralPath $toolsJsonPath -Raw | ConvertFrom-Json
$javaHome = [string]$tools.java_home
$ghidraHome = [string]$tools.ghidra_home
$analyzeHeadless = [string]$tools.analyze_headless
if (-not (Test-Path -LiteralPath $analyzeHeadless)) { throw "analyzeHeadless missing: $analyzeHeadless" }
$env:JAVA_HOME = $javaHome
$env:GHIDRA_HEADLESS_MAXMEM = $GhidraMaxMem

# --- 2. Original exe --------------------------------------------------------
if (-not (Test-Path -LiteralPath $Exe)) {
    $fetch = Join-Path (Split-Path -Parent $RepoRoot) 'bin\ps4-fetch.py'
    if (Test-Path -LiteralPath $fetch) {
        Write-Log "exe missing; running python $fetch ensure"
        & python $fetch ensure
        if ($LASTEXITCODE -ne 0) { throw 'ps4-fetch.py ensure failed' }
    }
}
if (-not (Test-Path -LiteralPath $Exe)) { throw "original exe not found: $Exe (run python bin\ps4-fetch.py ensure)" }
$exeSize = (Get-Item -LiteralPath $Exe).Length
$exeSha = Get-Sha256 $Exe
if ($exeSize -ne $ExpectedExeSize -or $exeSha -ne $ExeSha) {
    throw "exe pin mismatch: size=$exeSize sha256=$exeSha expected size=$ExpectedExeSize sha256=$ExeSha"
}
Write-Log "exe verified: $Exe ($exeSize B, sha256 $exeSha)"

$venvPython = 'python'
$PeMeta = Join-Path $PSScriptRoot 'pe_meta.py'
$NativeRefl = Join-Path $PSScriptRoot 'native_reflection.py'
$BuildIdx = Join-Path $PSScriptRoot 'build_indexes.py'
$BuildKey = Join-Path $PSScriptRoot 'build_key_functions.py'
$KeySpec = Join-Path $PSScriptRoot 'key_functions_spec.json'
$VerifyIdx = Join-Path $PSScriptRoot 'verify_indexes.py'
$ClassesJson = Join-Path $RepoRoot 'analysis\gameplay\classes.json'

# --- 3. PE metadata ---------------------------------------------------------
Invoke-Step -Name 'pe_meta' -FilePath $venvPython -Arguments @($PeMeta, '--exe', $Exe, '--out-dir', $OutDir) -LogFile (Join-Path $LogDir 'pe_meta.log') | Out-Null

# --- 4. UE reflection tables ------------------------------------------------
$nativeWork = Join-Path $WorkRoot 'native_functions.jsonl'
Invoke-Step -Name 'native_reflection' -FilePath $venvPython -Arguments @(
    $NativeRefl, '--exe', $Exe, '--classes', $ClassesJson,
    '--out', $nativeWork,
    '--summary-out', (Join-Path $OutDir 'native_reflection_summary.json'),
    '--tables-out', (Join-Path $OutDir 'ue_reflection_tables.json')
) -LogFile (Join-Path $LogDir 'native_reflection.log') | Out-Null

# --- 5. Ghidra auto-analysis + raw export -----------------------------------
$rawSummary = Join-Path $RawDir 'export_summary.json'
if ($ForceAnalyze) {
    Write-Log 'ForceAnalyze: removing cached Ghidra project and raw export'
    $projPath = Join-Path $ProjParent $ProjectDirName
    if (Test-Path -LiteralPath $projPath) { Remove-Item -LiteralPath $projPath -Recurse -Force }
    foreach ($f in @('functions.jsonl','call_edges.jsonl','strings.jsonl','memory_blocks.json','export_summary.json')) {
        $p = Join-Path $RawDir $f
        if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force }
    }
}
if ($SkipAnalyze) {
    if (-not (Test-Path -LiteralPath $rawSummary)) {
        throw "SkipAnalyze set but $rawSummary does not exist"
    }
    Write-Log "SkipAnalyze: reusing $rawSummary"
} else {
    $projPath = Join-Path $ProjParent $ProjectDirName
    if (Test-Path -LiteralPath $rawSummary) {
        Write-Log "existing raw export found at $rawSummary; skipping analysis (use -ForceAnalyze to rerun)"
    } else {
        if (Test-Path -LiteralPath $projPath) {
            # Incomplete project from an interrupted run: remove and restart cleanly.
            Write-Log "removing incomplete project directory $projPath"
            Remove-Item -LiteralPath $projPath -Recurse -Force
        }
        $stampPath = Join-Path $LogDir 'analyze_time.txt'
        "START $((Get-Date).ToUniversalTime().ToString('o'))" | Set-Content -LiteralPath $stampPath -Encoding utf8
        $analyzeArgs = @(
            $ProjParent, $ProjectDirName,
            '-import', $Exe,
            '-scriptPath', $GhidraScriptDir,
            '-preScript', 'PreAnalyzeConfig.java',
            '-postScript', 'ExportDerived.java', $RawDir,
            '-max-cpu', "$MaxCpu",
            '-analysisTimeoutPerFile', "$TimeoutSeconds"
        )
        $analyzeLog = Join-Path $LogDir 'analyze_headless.log'
        $tA = Get-Date
        $lines = & $analyzeHeadless @analyzeArgs 2>&1 | ForEach-Object { "$_" }
        $code = $LASTEXITCODE
        $lines | Set-Content -LiteralPath $analyzeLog -Encoding utf8
        $secA = [math]::Round(((Get-Date) - $tA).TotalSeconds, 2)
        $lines | Select-Object -Last 12 | ForEach-Object { Write-Host "    $_" }
        $script:Steps.Add([ordered]@{
            step = 'ghidra_analyze_export'
            command = "$analyzeHeadless $($analyzeArgs -join ' ')"
            exit_code = $code
            seconds = $secA
            log = $analyzeLog
        })
        $script:StageTimings['ghidra_analyze_export'] = $secA
        "END $((Get-Date).ToUniversalTime().ToString('o'))" | Add-Content -LiteralPath $stampPath -Encoding utf8
        Write-Log "STEP ghidra_analyze_export done exit=$code in ${secA}s"
        if ($code -ne 0 -or -not (Test-Path -LiteralPath $rawSummary)) {
            throw "Ghidra analysis/export failed (exit=$code); see $analyzeLog"
        }
    }
}

# --- 6. Targeted decompile --------------------------------------------------
$decompDir = Join-Path $OutDir 'decompiled'
$targetsTsv = Join-Path $OutDir 'decompile_targets.tsv'
if (-not $SkipDecompile) {
    if (-not (Test-Path -LiteralPath $targetsTsv)) { throw "missing $targetsTsv" }
    New-Item -ItemType Directory -Force -Path $decompDir | Out-Null
    $decompArgs = @(
        $ProjParent, $ProjectDirName,
        '-process', $ProgramName,
        '-noanalysis',
        '-scriptPath', $GhidraScriptDir,
        '-postScript', 'DecompileTargets.java', $decompDir, $targetsTsv
    )
    $decompLog = Join-Path $LogDir 'decompile_headless.log'
    $tD = Get-Date
    $dlines = & $analyzeHeadless @decompArgs 2>&1 | ForEach-Object { "$_" }
    $dcode = $LASTEXITCODE
    $dlines | Set-Content -LiteralPath $decompLog -Encoding utf8
    $secD = [math]::Round(((Get-Date) - $tD).TotalSeconds, 2)
    $dlines | Select-Object -Last 10 | ForEach-Object { Write-Host "    $_" }
    $script:Steps.Add([ordered]@{
        step = 'ghidra_decompile_targets'
        command = "$analyzeHeadless $($decompArgs -join ' ')"
        exit_code = $dcode
        seconds = $secD
        log = $decompLog
    })
    $script:StageTimings['ghidra_decompile_targets'] = $secD
    Write-Log "STEP ghidra_decompile_targets done exit=$dcode in ${secD}s"
    if ($dcode -ne 0) { throw "DecompileTargets failed (exit=$dcode); see $decompLog" }
} else {
    Write-Log 'SkipDecompile: keeping existing analysis/rev/decompiled output'
}

# --- 7. Build compact/split indexes ----------------------------------------
Invoke-Step -Name 'build_indexes' -FilePath $venvPython -Arguments @(
    $BuildIdx, '--exe', $Exe, '--raw', $RawDir, '--work', $WorkRoot,
    '--out', $OutDir, '--classes', $ClassesJson
) -LogFile (Join-Path $LogDir 'build_indexes.log') | Out-Null

# --- 8. Key-function map ----------------------------------------------------
Invoke-Step -Name 'build_key_functions' -FilePath $venvPython -Arguments @(
    $BuildKey, '--dir', $OutDir, '--spec', $KeySpec
) -LogFile (Join-Path $LogDir 'build_key_functions.log') | Out-Null

# --- 9. Verify --------------------------------------------------------------
Invoke-Step -Name 'verify_indexes' -FilePath $venvPython -Arguments @(
    $VerifyIdx, '--dir', $OutDir
) -LogFile (Join-Path $LogDir 'verify_indexes.log') | Out-Null

# --- 10. Run report ---------------------------------------------------------
$rawExport = if (Test-Path -LiteralPath $rawSummary) { Get-Content -LiteralPath $rawSummary -Raw | ConvertFrom-Json } else { $null }
$toolFiles = @()
Get-ChildItem -LiteralPath $PSScriptRoot -File | Sort-Object Name | ForEach-Object {
    $toolFiles += [ordered]@{ path = "tools/rev/$($_.Name)"; bytes = $_.Length; sha256 = (Get-Sha256 $_.FullName) }
}
Get-ChildItem -LiteralPath $GhidraScriptDir -File | Sort-Object Name | ForEach-Object {
    $toolFiles += [ordered]@{ path = "tools/rev/ghidra_scripts/$($_.Name)"; bytes = $_.Length; sha256 = (Get-Sha256 $_.FullName) }
}
$analysisCache = $null
$stampPath = Join-Path $LogDir 'analyze_time.txt'
if (Test-Path -LiteralPath $stampPath) {
    $stampLines = @(Get-Content -LiteralPath $stampPath)
    $startLine = $stampLines | Where-Object { $_ -like 'START *' } | Select-Object -First 1
    $endLine = $stampLines | Where-Object { $_ -like 'END *' } | Select-Object -First 1
    if ($startLine -and $endLine) {
        $sTxt = $startLine.Substring(6).Trim()
        $eTxt = $endLine.Substring(4).Trim()
        $secs = $null
        try {
            $sDt = [DateTimeOffset]::Parse($sTxt).UtcDateTime
            $eDt = [DateTimeOffset]::Parse($eTxt).UtcDateTime
            $secs = [math]::Round(($eDt - $sDt).TotalSeconds, 2)
        } catch {
            $secs = $null
        }
        $analysisCache = [ordered]@{
            source = $stampPath
            started_utc = $sTxt
            finished_utc = $eTxt
            seconds = $secs
        }
    }
}

$runDoc = [ordered]@{
    schema = 'dgps4.rev.pipeline_run/1'
    generated_utc = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    host = $env:COMPUTERNAME
    repo_commit = $null
    analysis_reused = [bool]$SkipAnalyze
    analysis_cache = $analysisCache
    inputs = [ordered]@{
        exe_path = $Exe
        exe_size = $exeSize
        exe_sha256 = $exeSha
        classes_json_sha256 = (Get-Sha256 $ClassesJson)
    }
    tools = [ordered]@{
        java = $tools.pins | Where-Object { $_.id -eq 'jdk' }
        ghidra = $tools.pins | Where-Object { $_.id -eq 'ghidra' }
        ghidra_headless_maxmem = $GhidraMaxMem
        max_cpu = $MaxCpu
        analysis_timeout_per_file_seconds = $TimeoutSeconds
    }
    commands = [ordered]@{
        pe_meta = "python tools/rev/pe_meta.py --exe `"$Exe`" --out-dir $OutDir"
        native_reflection = "python tools/rev/native_reflection.py --exe `"$Exe`" --classes $ClassesJson --out $nativeWork --summary-out <out>/native_reflection_summary.json --tables-out <out>/ue_reflection_tables.json"
        ghidra_analyze_export = "$analyzeHeadless $ProjParent $ProjectDirName -import `"$Exe`" -scriptPath tools/rev/ghidra_scripts -preScript PreAnalyzeConfig.java -postScript ExportDerived.java `"$RawDir`" -max-cpu $MaxCpu -analysisTimeoutPerFile $TimeoutSeconds"
        ghidra_decompile_targets = "$analyzeHeadless $ProjParent $ProjectDirName -process $ProgramName -noanalysis -scriptPath tools/rev/ghidra_scripts -postScript DecompileTargets.java `"$decompDir`" `"$targetsTsv`""
        build_indexes = "python tools/rev/build_indexes.py --exe `"$Exe`" --raw `"$RawDir`" --work `"$WorkRoot`" --out `"$OutDir`" --classes `"$ClassesJson`""
        build_key_functions = "python tools/rev/build_key_functions.py --dir `"$OutDir`" --spec `"$KeySpec`""
        verify_indexes = "python tools/rev/verify_indexes.py --dir `"$OutDir`""
    }
    raw_export_summary = $rawExport
    raw_export_dir = $RawDir
    script_sha256 = $toolFiles
    steps = $script:Steps
    elapsed_seconds = [math]::Round(((Get-Date) - $runStart).TotalSeconds, 2)
    outputs = [ordered]@{
        index_manifest = 'analysis/rev/index_manifest.json'
        key_functions = 'analysis/rev/key_functions.json'
        decompiled_dir = 'analysis/rev/decompiled'
    }
}
$runDoc.repo_commit = (& git -C $RepoRoot rev-parse HEAD 2>$null | Select-Object -First 1)
$runPath = Join-Path $OutDir 'pipeline_run.json'
$runText = (($runDoc | ConvertTo-Json -Depth 12) -replace "`r`n", "`n") + "`n"
[System.IO.File]::WriteAllText($runPath, $runText, (New-Object System.Text.UTF8Encoding($false)))
Write-Log "pipeline complete in $($runDoc.elapsed_seconds)s; wrote $runPath"
