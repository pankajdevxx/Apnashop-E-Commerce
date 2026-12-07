param(
    [string]$Branch = "main",
    [switch]$Once,
    [switch]$Watch,
    [string]$Message = "",
    [int]$PollSeconds = 5,
    [int]$DebounceSeconds = 10
)

$ErrorActionPreference = "Continue"
$RepoRoot = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
Set-Location -LiteralPath $RepoRoot

function Write-Status {
    param(
        [string]$Level,
        [string]$Text
    )
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$ts] [$Level] $Text"
}

function Test-GitBusy {
    $gitDir = Join-Path $RepoRoot ".git"
    $markers = @("MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD", "index.lock")
    foreach ($marker in $markers) {
        if (Test-Path -LiteralPath (Join-Path $gitDir $marker)) {
            return $true
        }
    }
    return $false
}

function Get-WorkingTreeSignature {
    $lines = git status --porcelain -uall
    if ($LASTEXITCODE -ne 0) {
        return $null
    }
    if (-not $lines) {
        return ""
    }
    $parts = @()
    foreach ($line in $lines) {
        if ($line.Length -lt 4) { continue }
        $rawPath = $line.Substring(3).Trim('"')
        if ($rawPath -match " -> (.+)$") {
            $rawPath = $Matches[1].Trim('"')
        }
        $fullPath = Join-Path $RepoRoot $rawPath
        if (Test-Path -LiteralPath $fullPath -PathType Leaf) {
            $item = Get-Item -LiteralPath $fullPath
            $parts += "$line|$($item.Length)|$($item.LastWriteTimeUtc.Ticks)"
        } else {
            $parts += $line
        }
    }
    return ($parts -join "`n")
}

function Push-PendingCommits {
    git fetch origin $Branch --quiet
    if ($LASTEXITCODE -ne 0) {
        Write-Status "ERROR" "Failed to fetch origin/$Branch."
        return $false
    }

    $aheadRemote = (git rev-list --count "HEAD..origin/$Branch")
    if ($LASTEXITCODE -eq 0 -and [int]$aheadRemote -gt 0) {
        Write-Status "INFO" "origin/$Branch has $aheadRemote new commit(s). Rebasing..."
        git pull --rebase origin $Branch
        if ($LASTEXITCODE -ne 0) {
            Write-Status "ERROR" "Rebase failed; aborting rebase so working tree stays clean."
            git rebase --abort | Out-Null
            return $false
        }
    }

    $aheadLocal = (git rev-list --count "origin/$Branch..HEAD")
    if ($LASTEXITCODE -eq 0 -and [int]$aheadLocal -eq 0) {
        return $true
    }

    git push -u origin $Branch
    if ($LASTEXITCODE -ne 0) {
        Write-Status "ERROR" "git push origin $Branch failed."
        return $false
    }

    Write-Status "OK" "Pushed to origin/$Branch (Vercel auto-deploy triggered if connected)."
    return $true
}

function Invoke-SyncAndPush {
    if (Test-GitBusy) {
        Write-Status "SKIP" "Git merge/rebase/lock in progress; waiting."
        return $false
    }

    $statusLines = git status --porcelain
    if ($LASTEXITCODE -ne 0) {
        Write-Status "ERROR" "git status failed."
        return $false
    }

    if (-not $statusLines) {
        return (Push-PendingCommits)
    }

    git add -A
    if ($LASTEXITCODE -ne 0) {
        Write-Status "ERROR" "git add failed."
        return $false
    }

    $staged = git diff --cached --name-only
    $blocked = $staged | Where-Object { $_ -match '(^|/)\.env(\.|$)(?<!\.env\.example$)|(^|/)\.vercel/|(^|/)db\.sqlite3$' }
    if ($blocked) {
        Write-Status "ERROR" "Blocked sensitive file(s) from commit: $($blocked -join ', ')"
        git reset HEAD -- $blocked | Out-Null
        return $false
    }

    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) {
        return (Push-PendingCommits)
    }

    $commitMsg = if ($Message) { $Message } else { "auto: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" }
    git commit -m $commitMsg
    if ($LASTEXITCODE -ne 0) {
        Write-Status "ERROR" "git commit failed."
        return $false
    }

    Write-Status "OK" "Committed: $commitMsg"
    return (Push-PendingCommits)
}

if ($Once) {
    $ok = Invoke-SyncAndPush
    if (-not $ok) { exit 1 }
    exit 0
}

Write-Status "INFO" "Watching $RepoRoot on branch '$Branch' (poll=${PollSeconds}s, debounce=${DebounceSeconds}s). Press Ctrl+C to stop."
$lastSignature = ""
$lastChangeAt = $null

while ($true) {
    try {
        $sig = Get-WorkingTreeSignature
        if ($null -eq $sig) {
            Start-Sleep -Seconds $PollSeconds
            continue
        }

        if ($sig -eq "") {
            $lastSignature = ""
            $lastChangeAt = $null
            $aheadLocal = (git rev-list --count "origin/$Branch..HEAD")
            if ($LASTEXITCODE -eq 0 -and [int]$aheadLocal -gt 0) {
                Push-PendingCommits | Out-Null
            }
        } elseif ($sig -ne $lastSignature) {
            $lastSignature = $sig
            $lastChangeAt = Get-Date
            Write-Status "INFO" "Change detected; waiting ${DebounceSeconds}s for edits to settle..."
        } elseif ($null -ne $lastChangeAt -and ((Get-Date) - $lastChangeAt).TotalSeconds -ge $DebounceSeconds) {
            Invoke-SyncAndPush | Out-Null
            $lastSignature = ""
            $lastChangeAt = $null
        }
    } catch {
        Write-Status "ERROR" $_.Exception.Message
    }

    Start-Sleep -Seconds $PollSeconds
}
