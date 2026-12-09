# Auto-Sync ClipKu AI ke GitHub secara hampir real-time (debounce 10 detik)
$RepoPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoPath

$DebounceSeconds = 10
$IgnorePattern = '\\(\.git|\.venv|__pycache__|data)\\|\.pyc$|\.tmp$|~$'

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " ClipKu AI -> GitHub Auto-Sync Aktif" -ForegroundColor Cyan
Write-Host " Folder : $RepoPath"
Write-Host " Remote : $(git remote get-url origin)"
Write-Host " Tekan Ctrl+C untuk berhenti."
Write-Host "============================================================" -ForegroundColor Cyan

$watcher = New-Object System.IO.FileSystemWatcher
$watcher.Path = $RepoPath
$watcher.IncludeSubdirectories = $true
$watcher.NotifyFilter = [System.IO.NotifyFilters]'FileName, LastWrite, DirectoryName'
$watcher.EnableRaisingEvents = $true

$script:dirty = $true
$script:lastChange = (Get-Date).AddSeconds(-$DebounceSeconds)

$onChange = {
    $path = $Event.SourceEventArgs.FullPath
    if ($path -notmatch $using:IgnorePattern) {
        $script:dirty = $true
        $script:lastChange = Get-Date
    }
}

$handlers = @(
    Register-ObjectEvent $watcher Changed -Action $onChange
    Register-ObjectEvent $watcher Created -Action $onChange
    Register-ObjectEvent $watcher Deleted -Action $onChange
    Register-ObjectEvent $watcher Renamed -Action $onChange
)

try {
    while ($true) {
        Start-Sleep -Seconds 2
        if ($script:dirty -and ((Get-Date) - $script:lastChange).TotalSeconds -ge $DebounceSeconds) {
            $script:dirty = $false
            $status = git status --porcelain
            if ($status) {
                $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
                Write-Host "[$ts] Perubahan terdeteksi, melakukan commit & push..." -ForegroundColor Yellow
                git add -A
                git commit -m "auto-sync: $ts" | Out-Null
                git push origin main
                if ($LASTEXITCODE -eq 0) {
                    Write-Host "[$ts] Berhasil sync ke GitHub!" -ForegroundColor Green
                } else {
                    Write-Host "[$ts] Push gagal - cek koneksi atau login GitHub." -ForegroundColor Red
                }
            }
        }
    }
} finally {
    foreach ($h in $handlers) { Unregister-Event -SourceIdentifier $h.Name -ErrorAction SilentlyContinue }
    $watcher.Dispose()
}
