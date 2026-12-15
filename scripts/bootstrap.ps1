# Windows counterpart of scripts/bootstrap.sh: install every skill under skills/ globally for
# Claude Code and Codex, uninstall archived skills, write global/AGENTS.md into the user-level
# instruction files, and schedule a weekly update (Task Scheduler).
#
# Usage: .\scripts\bootstrap.ps1 [-Action install|update|unschedule|status] [-Local] [-NoSchedule]
# Run it from a long-lived clone: the schedule calls this file by path.

param(
  [ValidateSet('install', 'update', 'unschedule', 'status')][string]$Action = 'install',
  [switch]$Local,
  [switch]$NoSchedule
)
$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Self = Join-Path $Root 'scripts\bootstrap.ps1'
$Source = if ($Local) { $Root } else { 'angularsen/skills' }
$TaskName = 'skills-bootstrap-update'
$Python = if (Get-Command python3 -ErrorAction SilentlyContinue) { 'python3' } else { 'python' }

function Test-Tools {
  foreach ($t in 'git', 'node', 'npx', $Python) {
    if (-not (Get-Command $t -ErrorAction SilentlyContinue)) { throw "Missing: $t" }
  }
  if (Get-Command gh -ErrorAction SilentlyContinue) {
    $v = ((gh --version | Select-Object -First 1) -split ' ')[2]
    if ([version]$v -lt [version]'2.99.0') { Write-Warning "gh $v is older than 2.99.0; PR screenshots need 'gh ... --attach'." }
  } else { Write-Warning 'gh is not installed; PR skills need it for GitHub.' }
}

function Update-Clone {
  $branch = git -C $Root symbolic-ref --quiet --short HEAD
  if ($branch -eq 'main' -and -not (git -C $Root status --porcelain)) { git -C $Root pull --ff-only --quiet }
  else { Write-Host "Skipped pull: $Root is not a clean checkout of main" }
}

function Install-Skills { npx --yes skills add $Source --global --agent claude-code codex --skill '*' --yes }

function Remove-Archived {
  Get-ChildItem (Join-Path $Root 'archive') -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName 'SKILL.md') } |
    ForEach-Object {
      if ((Test-Path "$HOME\.agents\skills\$($_.Name)") -or (Test-Path "$HOME\.claude\skills\$($_.Name)")) {
        npx --yes skills remove $_.Name --global --yes
      }
    }
}

function Install-Instructions { & $Python (Join-Path $Root 'scripts\global-instructions.py') install }

function Register-Update {
  $ps = (Get-Process -Id $PID).Path
  $taskAction = New-ScheduledTaskAction -Execute $ps -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Self`" -Action update"
  $trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 9am
  Register-ScheduledTask -TaskName $TaskName -Action $taskAction -Trigger $trigger -Force | Out-Null
  Write-Host 'Weekly update: Mondays 09:00'
}

switch ($Action) {
  'install' {
    Test-Tools
    if (-not $NoSchedule -and $Root -match '[\\/]\.(t3|codex)[\\/]worktrees[\\/]') {
      throw "Run install from a long-lived clone, not an agent worktree ($Root), or pass -NoSchedule."
    }
    Install-Skills; Remove-Archived; Install-Instructions
    if (-not $NoSchedule) { Register-Update }
  }
  'update' { Test-Tools; Update-Clone; Install-Skills; Remove-Archived; Install-Instructions }
  'unschedule' { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue; Write-Host 'Weekly update removed' }
  'status' {
    npx --yes skills list --global
    & $Python (Join-Path $Root 'scripts\global-instructions.py') status
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { 'Weekly update: scheduled' } else { 'Weekly update: not scheduled' }
  }
}
