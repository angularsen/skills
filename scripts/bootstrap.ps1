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

# Native commands do not throw on a non-zero exit; fail on it so later steps never run on a failed one.
function Invoke-Native([string]$What, [scriptblock]$Command) {
  & $Command
  if ($LASTEXITCODE -ne 0) { throw "$What failed with exit code $LASTEXITCODE" }
}

$Root = Split-Path -Parent $PSScriptRoot
$Self = Join-Path $Root 'scripts\bootstrap.ps1'
$Source = if ($Local) { $Root } else { 'angularsen/skills' }
$TaskName = 'skills-bootstrap-update'
# The first Python that actually runs: the Microsoft Store 'python3' alias only opens the Store when Store Python is absent.
function Resolve-Python {
  foreach ($c in @(@('py', '-3'), @('python3'), @('python'))) {
    if (-not (Get-Command $c[0] -ErrorAction SilentlyContinue)) { continue }
    $exe = & $c[0] @($c | Select-Object -Skip 1) -c 'import sys; print(sys.executable)' 2>$null
    if ($LASTEXITCODE -eq 0 -and $exe) { return ($exe | Select-Object -Last 1).Trim() }
  }
  throw 'Missing: a working Python 3 (py, python3 or python)'
}
$Python = Resolve-Python

function Test-Tools {
  foreach ($t in 'git', 'node', 'npx') {
    if (-not (Get-Command $t -ErrorAction SilentlyContinue)) { throw "Missing: $t" }
  }
  if (Get-Command gh -ErrorAction SilentlyContinue) {
    $v = ((gh --version | Select-Object -First 1) -split ' ')[2]
    if ([version]$v -lt [version]'2.99.0') { Write-Warning "gh $v is older than 2.99.0; PR screenshots need 'gh ... --attach'." }
  } else { Write-Warning 'gh is not installed; PR skills need it for GitHub.' }
}

function Update-Clone {
  $branch = git -C $Root symbolic-ref --quiet --short HEAD
  if ($branch -eq 'main' -and -not (git -C $Root status --porcelain)) { Invoke-Native 'git pull' { git -C $Root pull --ff-only --quiet } }
  else { Write-Host "Skipped pull: $Root is not a clean checkout of main" }
}

function Install-Skills { Invoke-Native 'skills add' { npx --yes skills add $Source --global --agent claude-code codex --skill '*' --yes } }

function Remove-Archived {
  $names = & $Python (Join-Path $Root 'scripts\archived-skills.py')
  if ($LASTEXITCODE -ne 0) { throw 'archived-skills.py failed' }
  if (-not $names) { Write-Host 'No archived skills installed'; return }
  foreach ($name in $names) {
    Invoke-Native "skills remove $name" { npx --yes skills remove $name --global --agent claude-code codex --yes }
  }
}

function Install-Instructions { Invoke-Native 'global instructions' { & $Python (Join-Path $Root 'scripts\global-instructions.py') install } }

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
  'update' {
    # Prune wrap-up recovery saves older than 7 days first, so a failed update never blocks expiry.
    $trash = Join-Path $HOME '.agents\wrap-up-trash'
    if (Test-Path $trash) {
      Get-ChildItem $trash -Directory | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-7) } | Remove-Item -Recurse -Force
    }
    Test-Tools; Update-Clone; Install-Skills; Remove-Archived; Install-Instructions
    # Every two weeks: count skill usage (counts only) into ~/.agents/metrics, pushed when that is a clone
    # of the private metrics repo (override with SKILLS_METRICS_REPO); skipped quietly without access.
    $metrics = Join-Path $HOME '.agents\metrics'
    if (-not (Test-Path $metrics)) {
      $repo = if ($env:SKILLS_METRICS_REPO) { $env:SKILLS_METRICS_REPO } else { 'angularsen/agent-metrics' }
      git clone -q "https://github.com/$repo" $metrics 2>$null
    }
    & $Python (Join-Path $Root 'skills\skill-usage\scripts\skill-usage.py') --if-due 14 --publish
    if ($LASTEXITCODE -ne 0) { Write-Warning 'skill usage snapshot failed' }
  }
  'unschedule' { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue; Write-Host 'Weekly update removed' }
  'status' {
    npx --yes skills list --global
    & $Python (Join-Path $Root 'scripts\global-instructions.py') status
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) { 'Weekly update: scheduled' } else { 'Weekly update: not scheduled' }
  }
}
