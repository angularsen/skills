<#
.SYNOPSIS
Reclaim disk from idle agent worktrees and Docker on Windows. Safe to run unattended.

.DESCRIPTION
Worktrees: in Git checkouts under the roots that have been idle for -IdleHours (neither the Git
index nor any non-build file changed), delete rebuildable build output only: node_modules, .next,
.turbo, .expo, .cxx, Pods, .NET bin/obj next to a project file, and ios/android build folders.
Source, Git data and uncommitted changes are never touched. Junctions and symlinks are not followed.

Docker (when the daemon answers): images no container uses and build cache, both older than
-DockerAge. Containers, running or stopped, and volumes are never removed.

Roots default to ~/.t3/worktrees, ~/.codex/worktrees and ~/conductor/workspaces, or the
semicolon-separated DISK_CLEANUP_ROOTS. -Root replaces the defaults.

.EXAMPLE
.\cleanup.ps1 -DryRun
#>
param(
    [switch]$DryRun,
    [int]$IdleHours = 24,
    [string]$DockerAge = "168h",
    [switch]$NoDocker,
    [string[]]$Root
)

$ErrorActionPreference = "Continue"

if (-not $Root) {
    $Root = if ($env:DISK_CLEANUP_ROOTS) { $env:DISK_CLEANUP_ROOTS -split ";" } else {
        @("$HOME\.t3\worktrees", "$HOME\.codex\worktrees", "$HOME\conductor\workspaces")
    }
}

function Log([string]$Message) { Write-Output "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message" }
function Get-FreeBytes { (Get-PSDrive -Name ($HOME.Substring(0, 1))).Free }
function Format-GB([double]$Bytes) { "{0:N1} GB" -f ($Bytes / 1GB) }

$Generic = @("node_modules", ".next", ".turbo", ".expo", ".cxx", "Pods")
$Build = $Generic + @("bin", "obj", "build", ".gradle")
$Cutoff = (Get-Date).AddHours(-$IdleHours)

function Get-Subdirs([string]$Path) {
    try {
        [System.IO.DirectoryInfo]::new($Path).EnumerateDirectories() |
            Where-Object { -not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) }
    } catch { @() }
}

# Whether any file outside .git and build output changed after the cutoff. Stops at the first hit.
function Test-RecentWork([string]$Path) {
    $stack = [System.Collections.Generic.Stack[string]]::new()
    $stack.Push($Path)
    while ($stack.Count -gt 0) {
        $dir = [System.IO.DirectoryInfo]::new($stack.Pop())
        try {
            foreach ($file in $dir.EnumerateFiles()) { if ($file.LastWriteTime -gt $Cutoff) { return $true } }
        } catch { }
        foreach ($sub in Get-Subdirs $dir.FullName) {
            if ($sub.Name -ne ".git" -and $Build -notcontains $sub.Name) { $stack.Push($sub.FullName) }
        }
    }
    $false
}

function Test-Idle([string]$Path) {
    $git = Join-Path $Path ".git"
    $gitDir = if (Test-Path $git -PathType Leaf) {
        ((Get-Content $git -TotalCount 1) -replace "^gitdir:\s*", "").Trim()
    } else { $git }
    $index = Join-Path $gitDir "index"
    if ((Test-Path $index) -and (Get-Item $index).LastWriteTime -gt $Cutoff) { return $false }
    -not (Test-RecentWork $Path)
}

# Build output folders in a checkout, without descending into them.
function Get-BuildDirs([string]$Path) {
    $stack = [System.Collections.Generic.Stack[string]]::new()
    $stack.Push($Path)
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        $parent = Split-Path $dir -Leaf
        $grandparent = Split-Path (Split-Path $dir -Parent) -Leaf
        foreach ($sub in Get-Subdirs $dir) {
            $name = $sub.Name
            # android/build, android/.gradle, android/app/build and ios/build.
            $isNative = ($parent -eq "android" -and $name -in @("build", ".gradle")) -or
                ($parent -eq "ios" -and $name -eq "build") -or
                ($parent -eq "app" -and $grandparent -eq "android" -and $name -eq "build")
            # .NET output only next to a project file, so tracked bin/ folders survive.
            $isDotnet = $name -in @("bin", "obj") -and
                [bool](Get-ChildItem -LiteralPath $dir -Filter "*.*proj" -File -ErrorAction SilentlyContinue)
            if ($name -eq ".git") { continue }
            elseif ($Generic -contains $name -or $isNative -or $isDotnet) { $sub.FullName }
            else { $stack.Push($sub.FullName) }
        }
    }
}

# Find checkouts up to three levels below a root, skipping submodules inside a checkout.
function Get-Checkouts([string]$Path, [int]$Depth = 3) {
    if ($Depth -lt 0) { return }
    if (Test-Path (Join-Path $Path ".git")) { return $Path }
    foreach ($sub in Get-Subdirs $Path) { Get-Checkouts $sub.FullName ($Depth - 1) }
}

function Remove-Dir([string]$Path) {
    # rmdir handles long node_modules paths and removes junctions without following them.
    cmd /c rmdir /s /q "\\?\$Path" 2>$null
    if (Test-Path -LiteralPath $Path) { Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction SilentlyContinue }
}

$lock = Join-Path ([IO.Path]::GetTempPath()) "disk-cleanup.lock"
if (Test-Path $lock) {
    if ((Get-Item $lock).LastWriteTime -gt (Get-Date).AddDays(-1)) { Log "Another cleanup is running, skipping"; exit 0 }
    Remove-Item $lock -Force
}
New-Item -ItemType Directory -Path $lock | Out-Null

try {
    $before = Get-FreeBytes
    Log "Start$(if ($DryRun) { ' (dry run)' }), free: $(Format-GB $before)"

    $cleaned = 0; $active = 0
    foreach ($r in $Root) {
        if (-not (Test-Path $r)) { continue }
        foreach ($wt in Get-Checkouts $r) {
            if (-not (Test-Idle $wt)) { $active++; continue }
            $dirs = @(Get-BuildDirs $wt)
            if ($dirs.Count -eq 0) { continue }
            $cleaned++
            if ($DryRun) {
                Log "Would clean ${wt}:"
                $dirs | ForEach-Object { Write-Output "    $_" }
            } else {
                $dirs | ForEach-Object { Remove-Dir $_ }
                Log "Cleaned $wt ($($dirs.Count) folders)"
            }
        }
    }
    Log "Checkouts: $cleaned $(if ($DryRun) { 'to clean' } else { 'cleaned' }), $active active"

    if (-not $NoDocker -and (Get-Command docker -ErrorAction SilentlyContinue)) {
        $probe = Start-Job { docker info *> $null; $LASTEXITCODE }
        $ok = (Wait-Job $probe -Timeout 20) -and ((Receive-Job $probe) -eq 0)
        Remove-Job $probe -Force
        if (-not $ok) { Log "Docker is not responding, skipped" }
        elseif ($DryRun) { Log "Would prune unused Docker images and build cache older than $DockerAge" }
        else {
            docker image prune -a -f --filter "until=$DockerAge" | Select-Object -Last 1
            docker builder prune -f --filter "until=$DockerAge" | Select-Object -Last 1
        }
    }

    $after = Get-FreeBytes
    Log "Done, freed $(Format-GB ($after - $before)), free: $(Format-GB $after)"
} finally {
    Remove-Item $lock -Force -ErrorAction SilentlyContinue
}
