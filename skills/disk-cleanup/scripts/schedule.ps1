<#
.SYNOPSIS
Install, remove or show the periodic disk cleanup on Windows (Task Scheduler).

.DESCRIPTION
install copies cleanup.ps1 to %LOCALAPPDATA%\disk-cleanup so the schedule survives skill updates;
rerun install after updating the skill. The task runs as the current user, only when logged on,
hidden, every -EveryHours. Logs go to %LOCALAPPDATA%\disk-cleanup\cleanup.log.

.EXAMPLE
.\schedule.ps1 install -EveryHours 6 -CleanupArgs '-Root', 'D:\worktrees'
.\schedule.ps1 status
.\schedule.ps1 uninstall
#>
param(
    [ValidateSet("install", "uninstall", "status")]
    [string]$Action = "status",
    [int]$EveryHours = 6,
    [string[]]$CleanupArgs = @()
)

$ErrorActionPreference = "Stop"
$TaskName = "disk-cleanup"
$Dest = Join-Path $env:LOCALAPPDATA "disk-cleanup"
$Script = Join-Path $Dest "cleanup.ps1"
$Log = Join-Path $Dest "cleanup.log"

switch ($Action) {
    "install" {
        New-Item -ItemType Directory -Force -Path $Dest | Out-Null
        Copy-Item (Join-Path $PSScriptRoot "cleanup.ps1") $Script -Force
        $shell = if (Get-Command pwsh -ErrorAction SilentlyContinue) { "pwsh.exe" } else { "powershell.exe" }
        $extra = ($CleanupArgs | ForEach-Object { if ($_ -match '\s') { "'$_'" } else { $_ } }) -join " "
        $command = "& '$Script' $extra *>> '$Log'"
        $taskAction = New-ScheduledTaskAction -Execute $shell `
            -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"$command`""
        $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(10) `
            -RepetitionInterval (New-TimeSpan -Hours $EveryHours)
        $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
            -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew -Priority 7
        $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
        Register-ScheduledTask -TaskName $TaskName -Action $taskAction -Trigger $trigger -Settings $settings `
            -Principal $principal -Description "Deletes build output in idle agent worktrees and prunes unused Docker images" `
            -Force | Out-Null
        Write-Output "Installed: every $EveryHours h, log $Log"
        Write-Output "Run now: Start-ScheduledTask -TaskName $TaskName"
    }
    "uninstall" {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
        Remove-Item $Dest -Recurse -Force -ErrorAction SilentlyContinue
        Write-Output "Removed"
    }
    "status" {
        $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        if (-not $task) { Write-Output "Not installed"; return }
        $info = Get-ScheduledTaskInfo -TaskName $TaskName
        Write-Output "State: $($task.State), last run: $($info.LastRunTime) (result $($info.LastTaskResult)), next: $($info.NextRunTime)"
        if (Test-Path $Log) { Get-Content $Log -Tail 5 }
    }
}
