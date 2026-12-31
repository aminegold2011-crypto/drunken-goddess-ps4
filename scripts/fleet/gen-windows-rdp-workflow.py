#!/usr/bin/env python3
"""Generate the Windows RDP runner workflow for one 20-agent fleet account.

The canonical project repository runs agents 41-60 on its own workflow. The two
thin runner repositories each carry a copy of the generated workflow limited to
their account's agent range and check out the canonical project repository into
``project/`` via the PROJECT_TOKEN secret.

Usage:
  python scripts/fleet/gen-windows-rdp-workflow.py --min 1 --max 20 --out /path/to/repo/.github/workflows/windows-rdp.yml
"""
from __future__ import annotations

import argparse
from pathlib import Path

TEMPLATE = r'''name: windows-rdp

run-name: "dgps4 windows-rdp agent-${{{{ inputs.agent || '{default}' }}}}"

on:
  workflow_dispatch:
    inputs:
      agent:
        description: "Agent number {min}-{max} (Tailscale hostname agent-<n>; shared board aminegold2011-crypto/drunken-goddess-ps4)"
        required: false
        default: "{default}"
        type: string
      username:
        description: Windows RDP username
        required: false
        default: RDP
      password:
        description: Windows RDP password (falls back to the RDP_PASSWORD repository secret)
        required: false
        default: ""
      runner_os:
        description: "Runner image (windows-2022 = Windows 10 gen default; windows-2025 = Windows 11 gen fallback when windows-2022 is busy)"
        required: false
        default: "windows-2022"
        type: choice
        options:
          - windows-2022
          - windows-2025

permissions:
  contents: write
  actions: write
  checks: write

jobs:
  windows:
    runs-on: ${{{{ (inputs.runner_os == 'windows-2025') && 'windows-2025' || 'windows-2022' }}}}
    timeout-minutes: 350

    steps:
      - name: Validate agent range for this runner repository
        shell: pwsh
        env:
          AGENT_NUMBER: ${{{{ inputs.agent }}}}
          RUNNER_OS_REQUEST: ${{{{ inputs.runner_os }}}}
        run: |
          $raw = "$env:AGENT_NUMBER".Trim()
          if (-not $raw) {{ $raw = "{default}" }}
          $n = 0
          if (-not [int]::TryParse($raw, [ref]$n) -or $n -lt {min} -or $n -gt {max}) {{
            throw "This runner repository serves agent numbers {min}-{max} (got '$raw')."
          }}
          "DG_AGENT_NUMBER=$n" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          "DG_WORK_DIR=C:\dgps4-a$n" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          Write-Host "Agent: agent-$n  workspace: C:\dgps4-a$n  runner-image: $env:ImageOS/$env:ImageVersion (requested=$env:RUNNER_OS_REQUEST)"

      - name: Checkout runner repository (workflow)
        uses: actions/checkout@v4
        with:
          path: runner
          persist-credentials: false

      - name: Checkout canonical project repository
        uses: actions/checkout@v4
        with:
          repository: aminegold2011-crypto/drunken-goddess-ps4
          ref: main
          token: ${{{{ secrets.PROJECT_TOKEN }}}}
          path: project
          persist-credentials: false

      - name: Set up Node.js for OpenCode
        uses: actions/setup-node@v4
        with:
          node-version: "26.15.1"

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Validate fleet scripts (PowerShell 7 + Windows PowerShell 5.1)
        shell: pwsh
        run: |
          pwsh -NoProfile -File project/scripts/windows-rdp/validate-scripts.ps1 -Root project
          if ($LASTEXITCODE -ne 0) {{ throw "Fleet script validation failed under PowerShell 7" }}
          & "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File project/scripts/windows-rdp/validate-scripts.ps1 -Root project -SkipPython
          if ($LASTEXITCODE -ne 0) {{ throw "Fleet script validation failed under Windows PowerShell 5.1" }}
          python --version

      - name: Install OpenCode CLI and REA
        shell: pwsh
        run: pwsh -NoProfile -File project/scripts/windows-rdp/setup-opencode.ps1

      - name: Configure REA for OpenCode
        shell: pwsh
        run: |
          & pwsh -NoProfile -File project/scripts/windows-rdp/configure-rea.ps1
          if ($LASTEXITCODE -ne 0) {{ throw "configure-rea.ps1 failed ($LASTEXITCODE)" }}

      - name: Create RDP user and resolve profile paths
        shell: pwsh
        env:
          GITHUB_TOKEN: ${{{{ github.token }}}}
          RDP_USER: ${{{{ inputs.username }}}}
          RDP_PASSWORD: ${{{{ inputs.password || secrets.RDP_PASSWORD }}}}
        run: |
          pwsh -NoProfile -File project/scripts/windows-rdp/setup-rdp-user.ps1
          $user = "$env:RDP_USER".Trim()
          if (-not $user) {{ $user = "RDP" }}
          $profile = "C:\Users\$user"
          try {{
            $u = Get-LocalUser -Name $user -ErrorAction Stop
            $sid = $u.SID.Value
            $p = Get-CimInstance Win32_UserProfile -ErrorAction SilentlyContinue | Where-Object {{ $_.SID -eq $sid -and $_.LocalPath }} | Select-Object -First 1
            if (-not $p -or -not (Test-Path -LiteralPath ([string]$p.LocalPath))) {{
              throw "RDP profile for $user was not created by the warm-up logon (SID $sid)."
            }}
            $profile = [string]$p.LocalPath
          }} catch {{
            throw
          }}
          if (-not (Test-Path -LiteralPath $profile)) {{ throw "Resolved RDP profile directory does not exist: $profile" }}
          "DG_RDP_USER=$user" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          "DG_RDP_PROFILE=$profile" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          "DG_OPENCODE_DB=$profile\.local\share\opencode\opencode.db" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          "DG_DOWNLOADS_DIR=$profile\Downloads" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          "DG_CHECKPOINT_STATE_DIR=C:\ProgramData\opencode\checkpoint" | Out-File -FilePath $env:GITHUB_ENV -Append -Encoding utf8
          Write-Host "RDP user=$user profile=$profile"

      - name: Install agent kit into per-agent workspace
        shell: pwsh
        run: |
          $agentNum = "$env:DG_AGENT_NUMBER".Trim()
          $extraArgs = @()
          if ($agentNum -eq "20") {{
            $extraArgs += @("-SkillsOnly")
            Write-Host "agent-20 minimal provisioning: REA MCP + repo skills (no workspace kit, repo, board, task, progress or restore)"
          }}
          $workDir = $env:DG_WORK_DIR
          Write-Host "Per-agent workspace: $workDir"
          & pwsh -NoProfile -File project/scripts/windows-rdp/install-agent-kit.ps1 -KitDir "$env:GITHUB_WORKSPACE\project\agent-kit" -RdpUser "$env:DG_RDP_USER" -WorkDir "$workDir" @extraArgs
          if ($LASTEXITCODE -ne 0) {{ throw "install-agent-kit.ps1 failed ($LASTEXITCODE)" }}

      - name: Baseline and restore agent checkpoint
        shell: pwsh
        env:
          DG_REPO: ${{{{ github.repository }}}}
          DG_CHECKPOINT_TOKEN: ${{{{ github.token }}}}
          DG_RUN_ID: ${{{{ github.run_id }}}}
          DG_RUN_NUMBER: ${{{{ github.run_number }}}}
        run: |
          if ("$env:DG_AGENT_NUMBER".Trim() -eq "20") {{
            Write-Host "agent-20 minimal provisioning: skipping checkpoint baseline/restore (no workspace/task/progress/session restore; REA MCP + repo skills)"
            exit 0
          }}
          $agent = "agent-$env:DG_AGENT_NUMBER"
          $work = $env:DG_WORK_DIR
          New-Item -ItemType Directory -Force -Path "C:\ProgramData\opencode\checkpoint", (Split-Path -Parent $env:DG_OPENCODE_DB), $env:DG_DOWNLOADS_DIR | Out-Null
          $py = (Get-Command python.exe).Source
          Write-Host "Checkpoint agent=$agent work=$work repo=$env:DG_REPO python=$py"
          & $py project/agent-kit/checkpoint.py baseline --work $work --agent $agent
          if ($LASTEXITCODE -ne 0) {{ throw "checkpoint baseline failed ($LASTEXITCODE)" }}
          & $py project/agent-kit/checkpoint.py restore --work $work --agent $agent
          $restoreRc = $LASTEXITCODE
          if ($restoreRc -eq 3) {{
            Write-Warning "Checkpoint restore failed/unavailable for $agent (integrity, rate-limit or API error); workspace was left untouched, starting fresh (no partial restore)."
            $global:LASTEXITCODE = 0
          }} elseif ($restoreRc -ne 0) {{
            throw "checkpoint restore failed ($restoreRc)"
          }}
          # Strict restore allowlist: only durable agent files are restored
          # (workspace repo/work, task progress/current-task, AGENTS.md/GLOBAL_AGENTS.md
          # and agent-kit helpers). OpenCode runtime/session/auth/cache, the local
          # share-folder copy, diagnostics and Downloads are never restored; the
          # profile share folder is re-provisioned fresh from repo agent-kit/files.
          # Previous-session seasons (plural, history preserved) are archived
          # externally to repo seasons/agent-<N>/history/<season-id>.md + .json with
          # history/index.json + latest.md (branch agent-<N>/session-log) and fetched
          # by the watchdog into .agent/session-log/latest.md + history/ (not injected);
          # list/read any season with session_archive.py list|read.
          Write-Host "OpenCode runtime left fresh; profile share folder re-provisioned from repo agent-kit/files; restored allowlisted agent files (repo/work + task progress + AGENTS/kit); fresh session will be created for $agent (workspace=$work)"

      - name: Refresh fleet helpers and shared skills after checkpoint restore
        shell: pwsh
        run: |
          if ("$env:DG_AGENT_NUMBER".Trim() -eq "20") {{
            Write-Host "agent-20 minimal provisioning: skipping fleet helper/workspace refresh (REA MCP + repo skills; no workspace restore)"
            exit 0
          }}
          $work = $env:DG_WORK_DIR
          $kit = Join-Path $env:GITHUB_WORKSPACE "project\agent-kit"
          foreach ($rel in @("bin","skills")) {{
            $src = Join-Path $kit $rel
            $dst = Join-Path $work $rel
            if (-not (Test-Path -LiteralPath $src)) {{ continue }}
            if (Test-Path -LiteralPath $dst) {{ Remove-Item -LiteralPath $dst -Recurse -Force }}
            Copy-Item -LiteralPath $src -Destination $dst -Recurse -Force
          }}
          foreach ($f in @("AGENTS.md","GLOBAL_AGENTS.md","checkpoint.py")) {{
            $src = Join-Path $kit $f
            if (Test-Path -LiteralPath $src) {{ Copy-Item -LiteralPath $src -Destination (Join-Path $work $f) -Force }}
          }}
          # The repo share snapshot (agent-kit\files, synced from the coordinator
          # phone) stays in repo\agent-kit\files and is copied fresh into the RDP
          # profile share folder by setup below. Only the old workspace files\
          # mirror is removed; never delete the repo checkout's agent-kit\files.
          $workspaceShare = Join-Path $work "files"
          if (Test-Path -LiteralPath $workspaceShare) {{ Remove-Item -LiteralPath $workspaceShare -Recurse -Force -ErrorAction SilentlyContinue }}
          # Allowlisted restore keeps repo/work + .agent progress; kit helpers/skills/AGENTS
          # are refreshed from this repository; the share snapshot is provisioned fresh
          # from repo agent-kit\files into %USERPROFILE%\.local\share\opencode\files
          # (real local copy; never restored across replacement RDPs).
          # Container repo .git/config carries no token; ps4-git.py uses an env credential helper.
          Write-Host "Refreshed fleet helpers + shared skills into $work (allowlisted agent files preserved; share folder provisioned from repo agent-kit/files)"

      - name: Install board-driven watchdog and start OpenCode service
        shell: pwsh
        env:
          GITHUB_TOKEN: ${{{{ github.token }}}}
          PROJECT_TOKEN: ${{{{ secrets.PROJECT_TOKEN }}}}
          DG_PROJECT_REPO: aminegold2011-crypto/drunken-goddess-ps4
          RDP_PASSWORD: ${{{{ inputs.password || secrets.RDP_PASSWORD }}}}
          RUNNER_OS_REQUEST: ${{{{ inputs.runner_os }}}}
        run: |
          $n = [int]$env:DG_AGENT_NUMBER
          $workDir = $env:DG_WORK_DIR
          $extraArgs = @()
          if ($n -eq 20) {{
            $extraArgs += @("-SimpleTask", "test")
            Write-Host "agent-20 simple watchdog task: prompt='test' (REA MCP + repo skills; no restore)"
          }}
          & powershell.exe -NoProfile -ExecutionPolicy Bypass -File project/scripts/windows-rdp/setup-agent-automation.ps1 `
            -WatchdogFile "$env:GITHUB_WORKSPACE\project\scripts\windows-rdp\quota-recovery.ps1" `
            -CheckpointFile "$env:GITHUB_WORKSPACE\project\agent-kit\checkpoint.py" `
            -RdpUser "$env:DG_RDP_USER" -RdpPassword "$env:RDP_PASSWORD" `
            -AgentNumber $n -Repo "${{{{ github.repository }}}}" `
            -ProjectRepo "aminegold2011-crypto/drunken-goddess-ps4" `
            -WorkDir $workDir -ShareSourceDir "$env:GITHUB_WORKSPACE\project\agent-kit\files" @extraArgs
          if ($LASTEXITCODE -ne 0) {{ throw "setup-agent-automation.ps1 failed ($LASTEXITCODE)" }}

      - name: Enable RDP/SSH and join Tailscale as agent-N
        shell: pwsh
        env:
          GITHUB_TOKEN: ${{{{ github.token }}}}
          TAILSCALE_AUTHKEY: ${{{{ secrets.TAILSCALE_AUTHKEY }}}}
          FLEET_SSH_PRIVKEY: ${{{{ secrets.FLEET_SSH_KEY }}}}
          FLEET_SSH_PUBKEY: ${{{{ secrets.FLEET_SSH_PUB }}}}
          RDP_PASSWORD: ${{{{ inputs.password || secrets.RDP_PASSWORD }}}}
        run: pwsh -NoProfile -File project/scripts/windows-rdp/start-rdp.ps1
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, required=True)
    ap.add_argument("--max", type=int, required=True)
    ap.add_argument("--default", type=int, default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    default = args.default if args.default is not None else args.min
    if not (1 <= args.min <= args.max <= 60) or not (args.min <= default <= args.max):
        raise SystemExit("invalid range")
    text = TEMPLATE.format(min=args.min, max=args.max, default=default)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"wrote {out} ({len(text)} bytes, agents {args.min}-{args.max}, default {default})")


if __name__ == "__main__":
    main()
