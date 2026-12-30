<#
.SYNOPSIS
  DGPS4 RDP tool doctor: inventory reverse-engineering and build tools on an agent RDP.

.DESCRIPTION
  Checks availability and versions of the core tools used by the Drunken Goddess
  PS4 fleet (git, python, node, npm, java, Ghidra, REA, radare2, llvm-objdump,
  dotnet, ffmpeg, 7zip, cmake, clang/cl, winget/choco/scoop) plus useful optional
  extras, and emits a compact text or JSON report with safe install hints for
  missing tools.

  Security: this script never prints environment variable values, tokens, keys,
  credential-helper config, or raw tool output. Only parsed version tokens and
  executable paths are emitted. It never invokes git config or reads SSH keys.

  Compatible with Windows PowerShell 5.1 and PowerShell 7+ (pwsh).

.PARAMETER Format
  Text (default), Json, or Both.

.PARAMETER OutputPath
  Optional file path; the same report text is written as UTF-8 (no BOM).

.PARAMETER Require
  Optional list of tool names that must be present. If any is missing the script
  still prints the report and exits with code 2. Unknown names exit 3.

.PARAMETER Agent
  Agent label (default: derived from DGPS4_AGENT / workspace path, e.g. agent-44).

.PARAMETER TimeoutSec
  Per-probe timeout in seconds (default 15).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\rdp\doctor.ps1
  pwsh -NoProfile -File tools/rdp/doctor.ps1 -Format Json -OutputPath doctor.json
  pwsh -NoProfile -File tools/rdp/doctor.ps1 -Require git,python,cmake

.NOTES
  Schema: dgps4.rdp_tool_doctor.v1
#>
[CmdletBinding()]
param(
    [ValidateSet('Text', 'Json', 'Both')]
    [string]$Format = 'Text',
    [string]$OutputPath,
    [string[]]$Require,
    [string]$Agent,
    [ValidateRange(2, 120)]
    [int]$TimeoutSec = 15
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
$script:Schema = 'dgps4.rdp_tool_doctor.v1'
$script:IsWin = ($env:OS -eq 'Windows_NT')

function Test-IsWindowsPlatform {
    if ($PSVersionTable.PSVersion.Major -lt 6) { return $true }
    try { return [bool]$IsWindows } catch { return $false }
}

function Get-AgentLabel {
    param([string]$Explicit)
    if ($Explicit) { return $Explicit }
    if ($env:DGPS4_AGENT) { return [string]$env:DGPS4_AGENT }
    $cands = @($PWD.Path, $env:DGPS4_WORKSPACE)
    foreach ($c in $cands) {
        if ($c -and ($c -match 'dgps4-a(\d+)')) { return ('agent-' + $Matches[1]) }
    }
    if ($env:COMPUTERNAME -and ($env:COMPUTERNAME -match '^agent-(\d+)')) { return ('agent-' + $Matches[1]) }
    return 'unknown'
}

function Get-ShallowGlobs {
    param([string]$Root, [string]$Filter, [int]$Depth)
    $found = @()
    if (-not $Root -or -not (Test-Path -LiteralPath $Root -PathType Container)) { return $found }
    try {
        $items = Get-ChildItem -LiteralPath $Root -Recurse -Depth $Depth -Filter $Filter -File -ErrorAction SilentlyContinue |
            Sort-Object FullName
        foreach ($i in $items) { $found += $i.FullName }
    } catch { }
    return $found
}

function Find-FirstExisting {
    param([string[]]$Patterns, [string]$Root, [string]$RecursiveFilter, [int]$RecursiveDepth = 4)
    foreach ($pat in @($Patterns)) {
        if (-not $pat) { continue }
        try {
            $items = @(Get-ChildItem -Path $pat -File -ErrorAction SilentlyContinue | Sort-Object FullName)
            if ($items.Count -gt 0) { return $items[0].FullName }
        } catch { }
    }
    if ($Root -and $RecursiveFilter) {
        $deep = @(Get-ShallowGlobs -Root $Root -Filter $RecursiveFilter -Depth $RecursiveDepth)
        if ($deep.Count -gt 0) { return $deep[0] }
    }
    return $null
}

function Find-CommandPath {
    param([string]$Name)
    if (-not $Name) { return $null }
    if ($Name -match '[\\/]') {
        if (Test-Path -LiteralPath $Name -PathType Leaf) { return (Resolve-Path -LiteralPath $Name).ProviderPath }
        return $null
    }
    $dirs = @()
    if ($env:PATH) {
        foreach ($d in ($env:PATH -split [System.IO.Path]::PathSeparator)) {
            $t = $d.Trim().Trim('"')
            if ($t) { $dirs += $t }
        }
    }
    $extSets = @()
    if ($script:IsWin -or (Test-IsWindowsPlatform)) {
        $extSets += ,@('.exe', '.cmd', '.bat', '.com')
        $extSets += ,@('')
        $extSets += ,@('.ps1')
    } else {
        $extSets += ,@('')
    }
    foreach ($exts in $extSets) {
        foreach ($d in $dirs) {
            foreach ($e in $exts) {
                $cand = Join-Path $d ($Name + $e)
                try {
                    if (Test-Path -LiteralPath $cand -PathType Leaf) {
                        return (Resolve-Path -LiteralPath $cand).ProviderPath
                    }
                } catch { }
            }
        }
    }
    return $null
}

function Invoke-Capture {
    param([string]$FilePath, [string]$Arguments = '', [int]$TimeoutSeconds = 15)
    $result = [ordered]@{ exit_code = $null; timed_out = $false; text = '' }
    if (-not $FilePath) { return $result }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $argLine = $Arguments
    $isBatch = $script:IsWin -and ($FilePath -match '\.(cmd|bat)$')
    $isPs1 = $FilePath -match '\.ps1$'
    if ($isBatch) {
        $comspec = $env:ComSpec
        if (-not $comspec) { $comspec = 'cmd.exe' }
        $psi.FileName = $comspec
        $psi.Arguments = '/d /s /c ""' + $FilePath + '" ' + $argLine + '"'
    } elseif ($isPs1) {
        $hostExe = 'powershell.exe'
        try { if ($PSVersionTable.PSEdition -eq 'Core') { $hostExe = 'powershell.exe' } } catch { }
        $psi.FileName = $hostExe
        $psi.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $FilePath + '" ' + $argLine
    } else {
        $psi.FileName = $FilePath
        $psi.Arguments = $argLine
    }
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $probeDir = $env:TEMP
    if (-not $probeDir) { $probeDir = [System.IO.Path]::GetTempPath() }
    if ($probeDir -and (Test-Path -LiteralPath $probeDir)) { $psi.WorkingDirectory = $probeDir }
    $proc = $null
    try {
        $proc = New-Object System.Diagnostics.Process
        $proc.StartInfo = $psi
        [void]$proc.Start()
        $outTask = $proc.StandardOutput.ReadToEndAsync()
        $errTask = $proc.StandardError.ReadToEndAsync()
        $ms = [int]($TimeoutSeconds * 1000)
        $exited = $proc.WaitForExit($ms)
        if (-not $exited) {
            $result.timed_out = $true
            try {
                if ($script:IsWin -and (Test-Path -LiteralPath "$env:SystemRoot\System32\taskkill.exe")) {
                    & "$env:SystemRoot\System32\taskkill.exe" /T /F /PID $proc.Id 2>$null | Out-Null
                }
            } catch { }
            try { $proc.Kill() } catch { }
            try { [void]$proc.WaitForExit(2000) } catch { }
        }
        try { $result.exit_code = $proc.ExitCode } catch { }
        $out = ''
        $err = ''
        try { if ($outTask.Wait(3000)) { $out = $outTask.Result } } catch { }
        try { if ($errTask.Wait(3000)) { $err = $errTask.Result } } catch { }
        $result.text = [string]$out + "`n" + [string]$err
    } catch {
        $result.text = ''
    } finally {
        if ($proc) {
            try { $proc.Dispose() } catch { }
        }
    }
    return $result
}

function Get-RegexToken {
    param([string]$Text, [string]$Pattern)
    if (-not $Text) { return $null }
    try {
        $m = [regex]::Match($Text, $Pattern, [System.Text.RegularExpressions.RegexOptions]::Multiline)
        if ($m.Success) {
            if ($m.Groups.Count -gt 1) { return $m.Groups[1].Value.Trim() }
            return $m.Value.Trim()
        }
    } catch { }
    return $null
}

function Get-JavaMajor {
    param([string]$Version)
    if (-not $Version) { return $null }
    $m = [regex]::Match($Version, '^(\d+)')
    if (-not $m.Success) { return $null }
    $first = [int]$m.Groups[1].Value
    if ($first -eq 1 -and ($Version -match '^1\.(\d+)')) { return [int]$Matches[1] }
    return $first
}

function Get-FileVersionText {
    param([string]$Path)
    if (-not $Path) { return $null }
    try {
        $vi = (Get-Item -LiteralPath $Path).VersionInfo
        $v = $vi.ProductVersion
        if (-not $v) { $v = $vi.FileVersion }
        if ($v) { return ([string]$v).Trim() }
    } catch { }
    return $null
}

function Get-ToolSpecs {
    $cacheTools = 'C:\dgps4-cache\tools'
    $chocoBin = 'C:\ProgramData\chocolatey\bin'
    $chocoLib = 'C:\ProgramData\chocolatey\lib'
    $pf = $env:ProgramFiles
    $pf86 = ${env:ProgramFiles(x86)}
    if (-not $pf) { $pf = 'C:\Program Files' }
    if (-not $pf86) { $pf86 = 'C:\Program Files (x86)' }
    $localApp = $env:LOCALAPPDATA
    $userHome = $env:USERPROFILE

    $specs = @(
        @{ name='git'; category='vcs'; required=$true; commands=@('git'); patterns=@("$pf\Git\cmd\git.exe", "$pf\Git\bin\git.exe"); args='--version'; regex='git version\s+(\S+)'; hint='winget install --id Git.Git -e  (or: choco install git -y)' },
        @{ name='python'; category='runtime'; required=$true; commands=@('python', 'python3'); patterns=@("$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$cacheTools\python*\python.exe"); args='--version'; regex='Python\s+(\S+)'; hint='winget install --id Python.Python.3.12 -e  (or: choco install python -y). Verify: python --version' },
        @{ name='node'; category='runtime'; required=$true; commands=@('node'); patterns=@("$pf\nodejs\node.exe", "$env:LOCALAPPDATA\Programs\nodejs\node.exe"); args='--version'; regex='v?(\d+\.\d+\.\d+[^\s]*)'; hint='winget install --id OpenJS.NodeJS.LTS -e  (or: choco install nodejs-lts -y)' },
        @{ name='npm'; category='runtime'; required=$true; commands=@('npm'); patterns=@("$pf\nodejs\npm.cmd", "$pf\nodejs\npm.exe", "$chocoBin\npm.cmd"); args='--version'; regex='(\d+\.\d+\.\d+[^\s]*)'; hint='Ships with Node.js (npm.cmd); install Node LTS, then verify npm --version' },
        @{ name='java'; category='runtime'; required=$true; commands=@('java'); patterns=@(); args='-version'; regex='version "([^"]+)"'; hint='Install a JDK required by your Ghidra release (Ghidra 12.2 needs JDK 25; Temurin 21 for older Ghidra). Recipes: choco install temurin25 -y or extract Temurin zip to C:\tools\jdk25 and set JAVA_HOME. See docs/rdp/tool_doctor.md' },
        @{ name='ghidra'; category='re'; required=$true; commands=@(); patterns=@(); args=''; regex=''; hint='Install Ghidra PUBLIC zip (e.g. ghidra_12.2_PUBLIC) under C:\tools\ghidra and extract; ensure a matching JDK (12.2 requires JDK 25 per application.properties). Run support\analyzeHeadless.bat; see docs/rdp/tool_doctor.md' },
        @{ name='rea'; category='re'; required=$true; commands=@(); patterns=@(); args=''; regex=''; hint='npm install -g rea-agents, then run node <prefix>\node_modules\rea-agents\scripts\rea.mjs setup --yes --client opencode --skill-client opencode (see scripts/windows-rdp/configure-rea.ps1)' },
        @{ name='radare2'; category='re'; required=$true; commands=@('r2', 'radare2'); patterns=@("$pf\radare2\bin\radare2.exe", "$pf\radare2\bin\r2.exe", "C:\tools\radare2*\bin\radare2.exe", "C:\tools\radare2*\bin\r2.exe", "C:\tools\radare2\bin\radare2.exe", "$chocoBin\radare2.exe", "$chocoBin\r2.exe"); root="$chocoLib"; recFilter='radare2.exe'; recDepth=5; args='-v'; regex='radare2\s+(\S+)'; hint='choco install radare2 -y, or download a radare2 release zip from github.com/radareorg/radare2/releases and extract to C:\tools\radare2' },
        @{ name='llvm-objdump'; category='re'; required=$true; commands=@('llvm-objdump'); patterns=@("$pf\LLVM\bin\llvm-objdump.exe", "C:\tools\llvm\bin\llvm-objdump.exe"); args='--version'; regex='LLVM version\s+(\S+)'; hint='choco install llvm -y  (or: winget install --id LLVM.LLVM -e); binary lands in C:\Program Files\LLVM\bin' },
        @{ name='dotnet'; category='build'; required=$true; commands=@('dotnet'); patterns=@("$pf\dotnet\dotnet.exe", "$pf86\dotnet\dotnet.exe"); args='--version'; regex='(\d+\.\d+\.\d+[^\s]*)'; hint='winget install --id Microsoft.DotNet.SDK.8 -e  (or: choco install dotnet-sdk -y)' },
        @{ name='ffmpeg'; category='media'; required=$true; commands=@('ffmpeg'); patterns=@("$cacheTools\ffmpeg\ffmpeg-*\bin\ffmpeg.exe", "$cacheTools\ffmpeg\*\bin\ffmpeg.exe", "$cacheTools\ffmpeg\*\*\bin\ffmpeg.exe", "$cacheTools\ffmpeg\bin\ffmpeg.exe", "$cacheTools\ffmpeg*\bin\ffmpeg.exe", "C:\tools\ffmpeg*\bin\ffmpeg.exe", "C:\tools\ffmpeg*\*\bin\ffmpeg.exe", "$chocoBin\ffmpeg.exe"); root="$cacheTools"; recFilter='ffmpeg.exe'; recDepth=4; args='-version'; regex='ffmpeg version\s+(\S+)'; hint='choco install ffmpeg -y, or extract gyan.dev essentials build to C:\dgps4-cache\tools\ffmpeg\ffmpeg-<ver>-essentials_build\bin and add bin to PATH (or set DGPS4_FFMPEG/FFMPEG_PATH). See docs/rdp/tool_doctor.md' },
        @{ name='7zip'; category='archive'; required=$true; commands=@('7z', '7za', '7zz'); patterns=@("$pf\7-Zip\7z.exe", "$pf86\7-Zip\7z.exe", "$chocoBin\7z.exe"); args='i'; regex='7-Zip\s+([0-9.]+)'; hint='choco install 7zip.install -y  (or: winget install --id 7zip.7zip -e)' },
        @{ name='cmake'; category='build'; required=$true; commands=@('cmake'); patterns=@("$pf\CMake\bin\cmake.exe", "$chocoBin\cmake.exe"); args='--version'; regex='cmake version\s+(\S+)'; hint='choco install cmake.install -y  (or: winget install --id Kitware.CMake -e)' },
        @{ name='clang'; category='compiler'; required=$true; commands=@('clang'); patterns=@("$pf\LLVM\bin\clang.exe", "C:\tools\llvm\bin\clang.exe"); args='--version'; regex='clang version\s+(\S+)'; hint='choco install llvm -y  (or: winget install --id LLVM.LLVM -e)' },
        @{ name='cl'; category='compiler'; required=$true; commands=@(); patterns=@(); args=''; regex=''; hint='Install VS 2022 Build Tools with the C++ workload: vs_buildtools.exe --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended, or choco install visualstudio2022buildtools visualstudio2022-workload-vctools -y. Use an x64 Native Tools prompt or call cl.exe from VC\Tools\MSVC\<ver>\bin\Hostx64\x64' },
        @{ name='winget'; category='pkgmgr'; required=$true; commands=@('winget'); patterns=@("$localApp\Microsoft\WindowsApps\winget.exe"); args='--version'; regex='v?(\d+\.\d+[^\s]*)'; hint='Windows Server usually lacks App Installer. Install winget from github.com/microsoft/winget-cli/releases (msixbundle + dependencies) or use choco/direct downloads. See docs/rdp/tool_doctor.md' },
        @{ name='choco'; category='pkgmgr'; required=$true; commands=@('choco'); patterns=@("$chocoBin\choco.exe", 'C:\ProgramData\chocolatey\bin\choco.exe'); args='--version'; regex='([0-9][^\s]*)'; hint='Set-ExecutionPolicy Bypass -Scope Process -Force; [Net.ServicePointManager]::SecurityProtocol=3072; iex ((New-Object Net.WebClient).DownloadString("https://community.chocolatey.org/install.ps1"))' },
        @{ name='scoop'; category='pkgmgr'; required=$true; commands=@('scoop'); patterns=@("$userHome\scoop\shims\scoop.cmd", "$userHome\scoop\shims\scoop.ps1", "$userHome\scoop\shims\scoop.exe"); args='--version'; regex='([0-9]+\.[0-9.]+)'; hint='Set-ExecutionPolicy RemoteSigned -Scope CurrentUser; irm get.scoop.sh | iex  (needs git; optional on RDPs with choco/direct downloads)' },
        @{ name='pip'; category='runtime'; required=$false; commands=@('pip', 'pip3'); patterns=@(); args='--version'; regex='pip\s+([0-9][^\s]*)'; hint='python -m ensurepip --upgrade  (or: python -m pip install --upgrade pip)' },
        @{ name='ffprobe'; category='media'; required=$false; commands=@('ffprobe'); patterns=@("$cacheTools\ffmpeg\ffmpeg-*\bin\ffprobe.exe", "$cacheTools\ffmpeg\*\bin\ffprobe.exe", "$cacheTools\ffmpeg\*\*\bin\ffprobe.exe", "$cacheTools\ffmpeg\bin\ffprobe.exe", "C:\tools\ffmpeg*\bin\ffprobe.exe", "C:\tools\ffmpeg*\*\bin\ffprobe.exe"); root="$cacheTools"; recFilter='ffprobe.exe'; recDepth=4; args='-version'; regex='ffprobe version\s+(\S+)'; hint='Ships with the ffmpeg essentials build (same bin directory as ffmpeg.exe)' },
        @{ name='ninja'; category='build'; required=$false; commands=@('ninja'); patterns=@("$chocoBin\ninja.exe", "$pf\CMake\bin\ninja.exe"); args='--version'; regex='([0-9]+\.[0-9.]+)'; hint='choco install ninja -y  (or: winget install --id Ninja-build.Ninja -e)' },
        @{ name='make'; category='build'; required=$false; commands=@('make'); patterns=@('C:\mingw64\bin\make.exe', 'C:\mingw32\bin\make.exe'); args='--version'; regex='GNU Make\s+([0-9.]+)'; hint='choco install make -y  (or use CMake/Ninja)' },
        @{ name='gcc'; category='compiler'; required=$false; commands=@('gcc'); patterns=@('C:\mingw64\bin\gcc.exe', 'C:\mingw32\bin\gcc.exe'); args='--version'; regex='([0-9]+\.[0-9]+\.[0-9]+)'; hint='choco install mingw -y  (MSYS2/MinGW-w64)' },
        @{ name='g++'; category='compiler'; required=$false; commands=@('g++'); patterns=@('C:\mingw64\bin\g++.exe', 'C:\mingw32\bin\g++.exe'); args='--version'; regex='([0-9]+\.[0-9]+\.[0-9]+)'; hint='choco install mingw -y  (MSYS2/MinGW-w64)' },
        @{ name='cargo'; category='runtime'; required=$false; commands=@('cargo'); patterns=@("$userHome\.cargo\bin\cargo.exe"); args='--version'; regex='cargo\s+([0-9.]+)'; hint='winget install --id Rustlang.Rustup -e  (or: choco install rust -y)' },
        @{ name='rustc'; category='runtime'; required=$false; commands=@('rustc'); patterns=@("$userHome\.cargo\bin\rustc.exe"); args='--version'; regex='rustc\s+([0-9.]+)'; hint='winget install --id Rustlang.Rustup -e' },
        @{ name='git-lfs'; category='vcs'; required=$false; commands=@('git-lfs'); patterns=@("$pf\Git\cmd\git-lfs.exe"); args='--version'; regex='git-lfs/([0-9.]+)'; hint='git lfs install  (or: winget install --id GitHub.GitLFS -e)' },
        @{ name='curl'; category='util'; required=$false; commands=@('curl'); patterns=@("$env:SystemRoot\System32\curl.exe"); args='--version'; regex='curl\s+([0-9.]+)'; hint='Built into Windows 10/11 and Server 2019+; choco install curl -y if missing' },
        @{ name='tar'; category='util'; required=$false; commands=@('tar'); patterns=@("$env:SystemRoot\System32\tar.exe"); args='--version'; regex='(?:bsd)?tar[^0-9]*([0-9]+\.[0-9]+(?:\.[0-9]+)?)'; hint='Built into Windows 10/11 and Server 2019+; choco install tar -y if missing' },
        @{ name='x64dbg'; category='re'; required=$false; commands=@('x64dbg'); fileOnly=$true; patterns=@("C:\tools\x64dbg*\release\x64\x64dbg.exe", "C:\tools\x64dbg*\release\x32\x32dbg.exe", "$pf\x64dbg\release\x64\x64dbg.exe", "$pf86\x64dbg\release\x64\x64dbg.exe", "$userHome\Downloads\x64dbg*\release\x64\x64dbg.exe", "$chocoBin\x64dbg.exe"); root="$chocoLib"; recFilter='x64dbg.exe'; recDepth=5; args=''; regex=''; hint='Download the x64dbg snapshot zip from x64dbg.com and extract to C:\tools\x64dbg (or choco install x64dbg -y); x64\x64dbg.exe is a portable GUI debugger, no installer needed' },
        @{ name='windbg'; category='re'; required=$false; commands=@('windbg'); fileOnly=$true; patterns=@("$localApp\Microsoft\WindowsApps\WinDbgX.exe", "$pf86\Windows Kits\10\Debuggers\x64\windbg.exe", "$pf\Windows Kits\10\Debuggers\x64\windbg.exe"); root='C:\Program Files\WindowsApps'; recFilter='windbg.exe'; recDepth=3; args=''; regex=''; hint='winget install --id Microsoft.WinDbg -e  (WinDbg modern) or install the Windows SDK Debugging Tools' },
        @{ name='ida'; category='re'; required=$false; commands=@(); fileOnly=$true; patterns=@("$pf\IDA*\ida64.exe", "$pf86\IDA*\ida64.exe", "C:\tools\ida*\ida64.exe", "C:\tools\IDA*\ida64.exe"); args=''; regex=''; hint='Proprietary commercial disassembler; install manually if licensed (optional, not required by the fleet)' },
        @{ name='opencode'; category='agent'; required=$false; commands=@('opencode'); patterns=@("C:\npm\prefix\opencode.cmd", "$env:APPDATA\npm\opencode.cmd"); args='--version'; regex='([0-9]+\.[0-9]+\.[0-9]+[^\s]*)'; hint='npm install -g opencode-ai  (fleet agents normally already have this)' },
        @{ name='gh'; category='vcs'; required=$false; commands=@('gh'); patterns=@("$pf\GitHub CLI\gh.exe"); args='--version'; regex='gh version\s+([0-9.]+)'; hint='winget install --id GitHub.cli -e  (or: choco install gh -y)' },
        @{ name='ssh'; category='util'; required=$false; commands=@('ssh'); patterns=@("$env:SystemRoot\System32\OpenSSH\ssh.exe"); args='-V'; regex='OpenSSH[^0-9]*([0-9][^\s,]*)'; hint='Windows optional feature OpenSSH.Client: Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0' }
    )
    return $specs
}

function Resolve-GenericTool {
    param($Spec)
    $path = $null
    $fromPath = $false
    foreach ($cmd in @($Spec.commands)) {
        $p = Find-CommandPath -Name $cmd
        if ($p) { $path = $p; $fromPath = $true; break }
    }
    if (-not $path) {
        $recRoot = $null
        $recFilter = $null
        $recDepth = 4
        if ($Spec.ContainsKey('root')) { $recRoot = $Spec.root }
        if ($Spec.ContainsKey('recFilter')) { $recFilter = $Spec.recFilter }
        if ($Spec.ContainsKey('recDepth')) { $recDepth = [int]$Spec.recDepth }
        $path = Find-FirstExisting -Patterns @($Spec.patterns) -Root $recRoot -RecursiveFilter $recFilter -RecursiveDepth $recDepth
    }
    $entry = [ordered]@{
        name = $Spec.name
        category = $Spec.category
        required = [bool]$Spec.required
        found = $false
        path = $null
        version = $null
        source = $null
    }
    if (-not $path) {
        $entry.version = $null
        $entry.source = 'missing'
        $entry['install_hint'] = [string]$Spec.hint
        return $entry
    }
    $entry.found = $true
    $entry.path = $path
    if ($fromPath) { $entry.source = 'path' } else { $entry.source = 'search' }
    $version = $null
    if ($Spec.ContainsKey('fileOnly') -and $Spec.fileOnly) {
        $version = Get-FileVersionText -Path $path
        if ($version) { $entry.version = $version } else { $entry.version = 'present' }
    } else {
        $cap = Invoke-Capture -FilePath $path -Arguments ([string]$Spec.args) -TimeoutSeconds $TimeoutSec
        if ($cap.timed_out) {
            $version = 'timeout'
        } else {
            $version = Get-RegexToken -Text $cap.text -Pattern ([string]$Spec.regex)
            if (-not $version) {
                if ($cap.exit_code -eq 0) { $version = 'unknown' } else { $version = 'unknown (exit ' + [string]$cap.exit_code + ')' }
            }
        }
        $entry.version = $version
    }
    return $entry
}

function Get-JdkCandidates {
    $patterns = @()
    if ($env:JAVA_HOME) { $patterns += (Join-Path $env:JAVA_HOME 'bin\java.exe') }
    $patterns += @(
        'C:\hostedtoolcache\windows\Java_Temurin-Hotspot_jdk\*\x64\bin\java.exe',
        'C:\hostedtoolcache\windows\Java_Temurin-Hotspot_jdk\*\bin\java.exe',
        'C:\tools\jdk*\jdk*\bin\java.exe',
        'C:\tools\jdk*\bin\java.exe',
        'C:\Program Files\Eclipse Adoptium\jdk*\bin\java.exe',
        'C:\Program Files\Java\jdk*\bin\java.exe',
        'C:\Program Files\Microsoft\jdk*\bin\java.exe',
        'C:\ProgramData\chocolatey\lib\temurin*\tools\*\bin\java.exe'
    )
    $seen = @{}
    $list = @()
    foreach ($pat in $patterns) {
        if (-not $pat) { continue }
        try {
            $items = @(Get-ChildItem -Path $pat -File -ErrorAction SilentlyContinue | Sort-Object FullName)
        } catch { $items = @() }
        foreach ($it in $items) {
            $full = $it.FullName
            $key = $full.ToLowerInvariant()
            if ($seen.ContainsKey($key)) { continue }
            $seen[$key] = $true
            $list += $full
        }
    }
    return $list
}

function Invoke-JavaTool {
    $base = Resolve-GenericTool -Spec @{ name='java'; category='runtime'; required=$true; commands=@('java'); patterns=@(); args='-version'; regex='version "([^"]+)"'; hint='Install JDK 21+ (JDK 25 for Ghidra 12.2): choco install temurin25 -y or extract Temurin to C:\tools\jdk and set JAVA_HOME' }
    $alts = @()
    $primary = $null
    if ($base.found) { $primary = $base.path }
    $cands = @(Get-JdkCandidates)
    $maxAlts = 8
    foreach ($c in $cands) {
        if ($primary -and ($c.ToLowerInvariant() -eq $primary.ToLowerInvariant())) { continue }
        if ($alts.Count -ge $maxAlts) { break }
        $cap = Invoke-Capture -FilePath $c -Arguments '-version' -TimeoutSeconds $TimeoutSec
        $v = Get-RegexToken -Text $cap.text -Pattern 'version "([^"]+)"'
        if ($v) {
            $maj = Get-JavaMajor -Version $v
            $alt = [ordered]@{ path = $c; version = $v; major = $maj }
            $alts += $alt
        }
    }
    if ($alts.Count -gt 0) {
        $base['alternatives'] = @($alts)
        $primaryMajor = $null
        if ($base.found -and $base.version) { $primaryMajor = Get-JavaMajor -Version ([string]$base.version) }
        $base['primary_major'] = $primaryMajor
        if ($primaryMajor -and ($primaryMajor -lt 21)) {
            $best = $null
            foreach ($a in $alts) { if ($a.major -and ($a.major -ge 21)) { if (-not $best -or $a.major -gt $best.major) { $best = $a } } }
            if ($best) { $base['alternate_jdk_note'] = ('PATH java major ' + $primaryMajor + ' is old; newer JDK ' + $best.version + ' at ' + $best.path + ' (set JAVA_HOME for Ghidra/builds)') }
        }
    }
    return $base
}

function Invoke-GhidraTool {
    $patterns = @()
    if ($env:GHIDRA_HOME) {
        $patterns += (Join-Path $env:GHIDRA_HOME 'support\analyzeHeadless.bat')
        $patterns += (Join-Path $env:GHIDRA_HOME 'support\analyzeHeadless')
    }
    if ($env:GHIDRA_INSTALL_DIR) {
        $patterns += (Join-Path $env:GHIDRA_INSTALL_DIR 'support\analyzeHeadless.bat')
        $patterns += (Join-Path $env:GHIDRA_INSTALL_DIR 'support\analyzeHeadless')
    }
    $patterns += @(
        'C:\tools\ghidra\*\support\analyzeHeadless.bat',
        'C:\tools\ghidra*\support\analyzeHeadless.bat',
        'C:\tools\ghidra*\*\support\analyzeHeadless.bat',
        'C:\ghidra*\support\analyzeHeadless.bat',
        'C:\ghidra*\*\support\analyzeHeadless.bat',
        'C:\Program Files\ghidra*\*\support\analyzeHeadless.bat',
        'C:\Program Files\ghidra*\support\analyzeHeadless.bat',
        'C:\runner-tools\ghidra*\*\support\analyzeHeadless.bat',
        'C:\dgps4-cache\tools\ghidra*\*\support\analyzeHeadless.bat',
        'C:\dgps4-cache\tools\ghidra*\support\analyzeHeadless.bat'
    )
    $path = Find-CommandPath -Name 'analyzeHeadless'
    if (-not $path) { $path = Find-CommandPath -Name 'ghidraRun' }
    if (-not $path) {
        $path = Find-FirstExisting -Patterns $patterns -Root 'C:\tools' -RecursiveFilter 'analyzeHeadless.bat' -RecursiveDepth 4
    }
    if (-not $path) {
        $path = Find-FirstExisting -Patterns @() -Root 'C:\ProgramData\chocolatey\lib' -RecursiveFilter 'analyzeHeadless.bat' -RecursiveDepth 5
    }
    $entry = [ordered]@{
        name = 'ghidra'
        category = 're'
        required = $true
        found = $false
        path = $null
        version = $null
        source = $null
    }
    if (-not $path) {
        $entry.source = 'missing'
        $entry['install_hint'] = 'Install Ghidra PUBLIC zip (e.g. ghidra_12.2_PUBLIC) under C:\tools\ghidra and extract; ensure a matching JDK (Ghidra 12.2 requires JDK 25 per application.properties). Run support\analyzeHeadless.bat; see docs/rdp/tool_doctor.md'
        return $entry
    }
    $entry.found = $true
    $entry.path = $path
    $entry.source = 'search'
    # If launcher came from PATH, keep the path-source label.
    foreach ($cmd in @('analyzeHeadless', 'ghidraRun')) {
        $p = Find-CommandPath -Name $cmd
        if ($p -and ($p.ToLowerInvariant() -eq $path.ToLowerInvariant())) { $entry.source = 'path'; break }
    }
    $root = $null
    if ($path -match '^(.*)[\\/]support[\\/][^\\/]+$') { $root = $Matches[1] }
    $version = $null
    $javaMin = $null
    $javaMax = $null
    if ($root) {
        $propFile = Join-Path $root 'Ghidra\application.properties'
        if (-not (Test-Path -LiteralPath $propFile)) {
            $altProp = Join-Path $root 'support\application.properties'
            if (Test-Path -LiteralPath $altProp) { $propFile = $altProp }
        }
        if (Test-Path -LiteralPath $propFile) {
            try {
                $lines = Get-Content -LiteralPath $propFile -ErrorAction Stop
                foreach ($ln in $lines) {
                    if ($ln -match '^\s*application\.version\s*=\s*(.+?)\s*$') { $version = $Matches[1].Trim() }
                    elseif ($ln -match '^\s*application\.java\.min\s*=\s*(.*?)\s*$') { $javaMin = $Matches[1].Trim() }
                    elseif ($ln -match '^\s*application\.java\.max\s*=\s*(.*?)\s*$') { $javaMax = $Matches[1].Trim() }
                }
            } catch { }
        }
        $entry['home'] = $root
    }
    if (-not $version) { $version = 'present' }
    $entry.version = $version
    if ($javaMin) { $entry['requires_java_min'] = $javaMin }
    if ($javaMax) { $entry['requires_java_max'] = $javaMax }
    return $entry
}

function Test-ReaConfig {
    $cands = @()
    if ($env:OPENCODE_CONFIG) { $cands += $env:OPENCODE_CONFIG }
    if ($env:OPENCODE_CONFIG_DIR) { $cands += (Join-Path $env:OPENCODE_CONFIG_DIR 'opencode.json') }
    if ($env:USERPROFILE) {
        $cands += (Join-Path $env:USERPROFILE '.config\opencode\opencode.json')
        $cands += (Join-Path $env:USERPROFILE '.config\opencode\opencode.jsonc')
    }
    if ($env:APPDATA) { $cands += (Join-Path $env:APPDATA 'opencode\opencode.json') }
    $cands += 'C:\ProgramData\opencode\opencode.json'
    $configured = $false
    $configFile = $null
    foreach ($f in $cands) {
        if (-not $f -or -not (Test-Path -LiteralPath $f -PathType Leaf)) { continue }
        try {
            $raw = Get-Content -LiteralPath $f -Raw -ErrorAction Stop
        } catch { continue }
        $hit = $false
        try {
            $doc = $raw | ConvertFrom-Json -ErrorAction Stop
            if ($doc -and $doc.mcp) {
                $m = $doc.mcp
                if ($m.servers -and $m.servers.rea) { $hit = $true }
                if ($m.rea) { $hit = $true }
            }
        } catch {
            # JSONC or nonstandard config: conservative structural presence check only.
            if ($raw -match '"rea"\s*:\s*\{') { $hit = $true }
        }
        if ($hit) { $configured = $true; $configFile = $f; break }
    }
    return [ordered]@{ configured = $configured; config_file = $configFile }
}

function Test-ReaSkill {
    $paths = @()
    if ($env:USERPROFILE) {
        $paths += (Join-Path $env:USERPROFILE '.config\opencode\skills\reverse-engineer-anything\SKILL.md')
        $paths += (Join-Path $env:USERPROFILE '.agents\skills\reverse-engineer-anything\SKILL.md')
    }
    $paths += 'C:\ProgramData\opencode\skills\reverse-engineer-anything\SKILL.md'
    foreach ($p in $paths) {
        if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) { return $p }
    }
    return $null
}

function Invoke-ReaTool {
    $wrapper = Find-CommandPath -Name 'rea'
    if (-not $wrapper) { $wrapper = Find-CommandPath -Name 'rea-agents' }
    $pkgCands = @()
    if ($wrapper) {
        $dir = Split-Path -Parent $wrapper
        $pkgCands += (Join-Path $dir 'node_modules\rea-agents\package.json')
    }
    $pkgCands += @(
        'C:\npm\prefix\node_modules\rea-agents\package.json',
        'C:\npm\node_modules\rea-agents\package.json'
    )
    if ($env:APPDATA) { $pkgCands += (Join-Path $env:APPDATA 'npm\node_modules\rea-agents\package.json') }
    if ($env:ProgramFiles) { $pkgCands += (Join-Path $env:ProgramFiles 'nodejs\node_modules\rea-agents\package.json') }
    $pkg = $null
    $version = $null
    foreach ($p in $pkgCands) {
        if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) {
            $pkg = $p
            try {
                $doc = Get-Content -LiteralPath $p -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop
                if ($doc.version) { $version = [string]$doc.version }
            } catch { }
            break
        }
    }
    $entry = [ordered]@{
        name = 'rea'
        category = 're'
        required = $true
        found = $false
        path = $null
        version = $null
        source = $null
    }
    if (-not $wrapper -and -not $pkg) {
        $entry.source = 'missing'
        $entry['install_hint'] = 'npm install -g rea-agents, then run node <prefix>\node_modules\rea-agents\scripts\rea.mjs setup --yes --client opencode --skill-client opencode (see scripts/windows-rdp/configure-rea.ps1)'
        return $entry
    }
    $entry.found = $true
    if ($wrapper) { $entry.path = $wrapper; $entry.source = 'path' } else { $entry.path = $pkg; $entry.source = 'search' }
    if ($version) { $entry.version = $version } else { $entry.version = 'present' }
    if ($pkg) { $entry['package_json'] = $pkg }
    $cfg = Test-ReaConfig
    $entry['mcp_configured'] = [bool]$cfg.configured
    if ($cfg.config_file) { $entry['config_file'] = $cfg.config_file }
    $skill = Test-ReaSkill
    $entry['skill_installed'] = [bool]($null -ne $skill)
    if ($skill) { $entry['skill_path'] = $skill }
    return $entry
}

function Invoke-MsvcClTool {
    $clPath = $null
    $toolVersion = $null
    $vsPath = $null
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not ${env:ProgramFiles(x86)}) { $vswhere = 'C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe' }
    if (Test-Path -LiteralPath $vswhere -PathType Leaf) {
        try {
            $vsPath = (& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath 2>$null | Select-Object -First 1)
            if ($vsPath) { $vsPath = ([string]$vsPath).Trim() }
        } catch { $vsPath = $null }
    }
    if ($vsPath) {
        $clPath = Find-FirstExisting -Patterns @((Join-Path $vsPath 'VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe'))
        if ($clPath -and ($clPath -match '[\\/]MSVC[\\/]([^\\/]+)[\\/]')) { $toolVersion = $Matches[1] }
    }
    if (-not $clPath) {
        $pathCl = Find-CommandPath -Name 'cl'
        if ($pathCl) {
            $clPath = $pathCl
            if ($clPath -match '[\\/]MSVC[\\/]([^\\/]+)[\\/]') { $toolVersion = $Matches[1] }
        }
    }
    if (-not $clPath) {
        $globs = @(
            'C:\Program Files\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe',
            'C:\Program Files (x86)\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe'
        )
        $clPath = Find-FirstExisting -Patterns $globs
        if ($clPath -and ($clPath -match '[\\/]MSVC[\\/]([^\\/]+)[\\/]')) { $toolVersion = $Matches[1] }
    }
    $entry = [ordered]@{
        name = 'cl'
        category = 'compiler'
        required = $true
        found = $false
        path = $null
        version = $null
        source = $null
    }
    if (-not $clPath) {
        $entry.source = 'missing'
        $entry['install_hint'] = 'Install VS 2022 Build Tools with the C++ workload: vs_buildtools.exe --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended, or choco install visualstudio2022buildtools visualstudio2022-workload-vctools -y. Use an x64 Native Tools prompt or call cl.exe from VC\Tools\MSVC\<ver>\bin\Hostx64\x64'
        return $entry
    }
    $entry.found = $true
    $entry.path = $clPath
    $entry.source = 'search'
    $entry.version = $(if ($toolVersion) { $toolVersion } else { 'present' })
    if ($vsPath) { $entry['vs_install_path'] = $vsPath }
    $vcvars = $null
    if ($vsPath) {
        $vcvars = Find-FirstExisting -Patterns @((Join-Path $vsPath 'VC\Auxiliary\Build\vcvars64.bat'))
    }
    if ($vcvars) { $entry['vcvars64'] = $vcvars }
    return $entry
}

function Get-PlatformInfo {
    $os = [System.Environment]::OSVersion.VersionString
    if ($script:IsWin) {
        try {
            $cv = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction Stop
            if ($cv.ProductName) {
                $os = [string]$cv.ProductName
                if ($cv.DisplayVersion) { $os = $os + ' ' + [string]$cv.DisplayVersion }
                if ($cv.CurrentBuild) { $os = $os + ' (build ' + [string]$cv.CurrentBuild + ')' }
            }
        } catch { }
    }
    $editionName = 'Desktop'
    try { $editionName = [string]$PSVersionTable.PSEdition } catch { }
    return [ordered]@{
        os = $os
        powershell = [string]$PSVersionTable.PSVersion.ToString()
        powershell_edition = $editionName
        is_windows = [bool](Test-IsWindowsPlatform)
    }
}

# ---------------------------------------------------------------- main --------
$agentLabel = Get-AgentLabel -Explicit $Agent
$specs = @(Get-ToolSpecs)
$toolResults = @()
$warnings = @()

foreach ($spec in $specs) {
    $entry = $null
    switch ($spec.name) {
        'java'   { $entry = Invoke-JavaTool }
        'ghidra' { $entry = Invoke-GhidraTool }
        'rea'    { $entry = Invoke-ReaTool }
        'cl'     { $entry = Invoke-MsvcClTool }
        default  { $entry = Resolve-GenericTool -Spec $spec }
    }
    $toolResults += $entry
}

# Special fallback: py launcher when python/python3 are absent.
$pyEntry = $toolResults | Where-Object { $_.name -eq 'python' } | Select-Object -First 1
if ($pyEntry -and (-not $pyEntry.found)) {
    $pyLauncher = Find-CommandPath -Name 'py'
    if ($pyLauncher) {
        $cap = Invoke-Capture -FilePath $pyLauncher -Arguments '-3 --version' -TimeoutSeconds $TimeoutSec
        $v = Get-RegexToken -Text $cap.text -Pattern 'Python\s+(\S+)'
        if ($v) {
            $pyEntry.found = $true
            $pyEntry.path = $pyLauncher
            $pyEntry.version = $v
            $pyEntry.source = 'path'
            $pyEntry.Remove('install_hint')
            $warnings += 'python found via py launcher (-3); direct python/python3 not on PATH'
        }
    }
}

# Cross-tool warnings: Ghidra vs Java.
$ghidraEntry = $toolResults | Where-Object { $_.name -eq 'ghidra' } | Select-Object -First 1
$javaEntry = $toolResults | Where-Object { $_.name -eq 'java' } | Select-Object -First 1
if ($ghidraEntry -and $ghidraEntry.found -and $ghidraEntry.Contains('requires_java_min')) {
    $minText = [string]$ghidraEntry.requires_java_min
    if ($minText -match '^\d+$') {
        $need = [int]$minText
        $primaryMajor = $null
        if ($javaEntry -and $javaEntry.found) { $primaryMajor = Get-JavaMajor -Version ([string]$javaEntry.version) }
        if (-not $primaryMajor -or ($primaryMajor -lt $need)) {
            $altOk = $false
            if ($javaEntry -and $javaEntry.Contains('alternatives')) {
                foreach ($a in @($javaEntry.alternatives)) {
                    if ($a.major -and ([int]$a.major -ge $need)) { $altOk = $true }
                }
            }
            if ($altOk) {
                $warnings += ('Ghidra ' + $ghidraEntry.version + ' needs Java >= ' + $need + '; PATH java is ' + [string]$javaEntry.version + ' but a suitable alternate JDK is installed (set JAVA_HOME before launching Ghidra)')
            } else {
                $warnings += ('Ghidra ' + $ghidraEntry.version + ' needs Java >= ' + $need + '; no suitable JDK detected (PATH java: ' + [string]$javaEntry.version + ')')
            }
        }
    }
}
if ($ghidraEntry -and (-not $ghidraEntry.found)) {
    $warnings += 'Ghidra not found; install Ghidra PUBLIC + matching JDK under C:\tools (see install_hint)'
}
if ($reaEntry -and $reaEntry.found -and (-not $reaEntry.mcp_configured)) {
    $warnings += 'REA package found but mcp.servers.rea is not configured for opencode; run rea-agents setup --yes --client opencode'
}
if ($javaEntry -and $javaEntry.Contains('alternate_jdk_note')) {
    $warnings += [string]$javaEntry.alternate_jdk_note
}

$requiredTools = @($toolResults | Where-Object { $_.required })
$optionalTools = @($toolResults | Where-Object { -not $_.required })
$foundAll = @($toolResults | Where-Object { $_.found })
$missingAll = @($toolResults | Where-Object { -not $_.found })
$missingRequired = @($requiredTools | Where-Object { -not $_.found } | ForEach-Object { $_.name })
$missingOptional = @($optionalTools | Where-Object { -not $_.found } | ForEach-Object { $_.name })
$foundRequiredCount = @($requiredTools | Where-Object { $_.found }).Count
$foundOptionalCount = @($optionalTools | Where-Object { $_.found }).Count

$report = [ordered]@{
    schema = $script:Schema
    generated_at_utc = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
    host = [string]$env:COMPUTERNAME
    agent = $agentLabel
    platform = Get-PlatformInfo
    summary = [ordered]@{
        required_total = $requiredTools.Count
        required_found = $foundRequiredCount
        required_missing = @($missingRequired)
        optional_total = $optionalTools.Count
        optional_found = $foundOptionalCount
        optional_missing = @($missingOptional)
        total = $toolResults.Count
        found = $foundAll.Count
        missing = $missingAll.Count
    }
    warnings = @($warnings)
    tools = @($toolResults)
}

# -Require handling (exit code 2 for missing, 3 for unknown).
$requireExit = 0
if ($Require -and $Require.Count -gt 0) {
    $alias = @{ '7z' = '7zip'; 'r2' = 'radare2'; 'python3' = 'python'; 'radare' = 'radare2'; 'llvm_objdump' = 'llvm-objdump'; 'msvc' = 'cl' }
    $reqNames = @()
    $unknown = @()
    $known = @{}
    foreach ($t in $toolResults) { $known[$t.name.ToLowerInvariant()] = $true }
    foreach ($raw in $Require) {
        foreach ($tok in ([string]$raw -split ',')) {
            $n = $tok.Trim().ToLowerInvariant()
            if (-not $n) { continue }
            if ($alias.ContainsKey($n)) { $n = $alias[$n] }
            if (-not $known.ContainsKey($n)) { $unknown += $n } else { $reqNames += $n }
        }
    }
    if ($unknown.Count -gt 0) {
        [Console]::Error.WriteLine(('doctor: unknown tool name(s) in -Require: ' + ($unknown -join ', ')))
        $requireExit = 3
    } else {
        $miss = @()
        foreach ($n in $reqNames) {
            $e = $toolResults | Where-Object { $_.name -eq $n } | Select-Object -First 1
            if (-not $e.found) { $miss += $n }
        }
        if ($miss.Count -gt 0) {
            [Console]::Error.WriteLine(('doctor: required tool(s) missing: ' + ($miss -join ', ')))
            $requireExit = 2
        }
    }
    $report['require'] = [ordered]@{ requested = @($reqNames); exit_code = $requireExit }
}

function Format-TextReport {
    param($Report)
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.AppendLine(('DGPS4 RDP tool doctor (' + $Report.schema + ')'))
    [void]$sb.AppendLine(('agent=' + $Report.agent + ' host=' + $Report.host + ' os=' + $Report.platform.os + ' ps=' + $Report.platform.powershell + ' (' + $Report.platform.powershell_edition + ')'))
    [void]$sb.AppendLine(('generated=' + $Report.generated_at_utc + '  found=' + $Report.summary.found + '/' + $Report.summary.total + '  required=' + $Report.summary.required_found + '/' + $Report.summary.required_total))
    $nameWidth = 1
    foreach ($t in @($Report.tools)) { if ($t.name.Length -gt $nameWidth) { $nameWidth = $t.name.Length } }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('FOUND:')
    foreach ($t in @($Report.tools)) {
        if (-not $t.found) { continue }
        $ver = [string]$t.version
        if ($ver.Length -gt 32) { $ver = $ver.Substring(0, 29) + '...' }
        $line = '  [ok] ' + $t.name.PadRight($nameWidth) + '  ' + $ver.PadRight(32) + '  ' + [string]$t.path
        if ($t.Contains('alternatives') -and @($t.alternatives).Count -gt 0) {
            $altTxt = @()
            foreach ($a in @($t.alternatives)) { $altTxt += ([string]$a.version + ' @ ' + [string]$a.path) }
            $line += '  (alternates: ' + ($altTxt -join '; ') + ')'
        }
        if ($t.Contains('mcp_configured')) { $line += '  [mcp=' + [string]$t.mcp_configured + ', skill=' + [string]$t.skill_installed + ']' }
        [void]$sb.AppendLine($line)
    }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('MISSING:')
    foreach ($t in @($Report.tools)) {
        if ($t.found) { continue }
        $tag = 'optional'
        if ($t.required) { $tag = 'REQUIRED' }
        [void]$sb.AppendLine(('  [--] ' + $t.name.PadRight($nameWidth) + '  (' + $tag + ')  hint: ' + [string]$t.install_hint))
    }
    if (@($Report.warnings).Count -gt 0) {
        [void]$sb.AppendLine('')
        [void]$sb.AppendLine('WARNINGS:')
        foreach ($w in @($Report.warnings)) { [void]$sb.AppendLine('  - ' + [string]$w) }
    }
    [void]$sb.AppendLine('')
    if (@($Report.summary.required_missing).Count -gt 0) {
        [void]$sb.AppendLine(('SUMMARY: required ' + $Report.summary.required_found + '/' + $Report.summary.required_total + ' found; missing required: ' + (@($Report.summary.required_missing) -join ', ')))
    } else {
        [void]$sb.AppendLine(('SUMMARY: required ' + $Report.summary.required_found + '/' + $Report.summary.required_total + ' found; all required tools present'))
    }
    if (@($Report.summary.optional_missing).Count -gt 0) {
        [void]$sb.AppendLine(('         optional missing: ' + (@($Report.summary.optional_missing) -join ', ')))
    }
    return $sb.ToString().TrimEnd()
}

$jsonText = $null
$textText = $null
if ($Format -eq 'Json' -or $Format -eq 'Both') {
    $jsonText = ConvertTo-Json -InputObject $report -Depth 8
}
if ($Format -eq 'Text' -or $Format -eq 'Both') {
    $textText = Format-TextReport -Report $report
}
$outText = ''
if ($Format -eq 'Json') { $outText = $jsonText }
elseif ($Format -eq 'Text') { $outText = $textText }
else { $outText = $textText + "`n`n--- JSON ---`n" + $jsonText }

if ($OutputPath) {
    try {
        $fullOut = [System.IO.Path]::GetFullPath($OutputPath)
        $parent = Split-Path -Parent $fullOut
        if ($parent -and -not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($fullOut, $outText + "`n", $utf8NoBom)
    } catch {
        [Console]::Error.WriteLine(('doctor: failed to write OutputPath: ' + $_.Exception.Message))
        exit 4
    }
}
Write-Output $outText
exit $requireExit
