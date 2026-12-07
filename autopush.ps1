$Branch = "main"

while ($true) {
    $changes = git status --porcelain
    if ($changes) {
        $time = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        git add .
        git commit -m "auto: $time"
        git push origin $Branch
    }
    Start-Sleep -Seconds 15
}
