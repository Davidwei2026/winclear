# ps\reg_cleanup.ps1 — 注册表温和清理（仅示例）
$timestamp = Get-Date -Format yyyyMMdd_HHmmss
$backup = "$env:ProgramData\SafeCleanerBackups\$timestamp"
New-Item -ItemType Directory -Path $backup -Force | Out-Null

# 备份
reg export "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU" "$backup\RunMRU.reg" /y | Out-Null

# 删除键值（不删键）
Try {
  Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU" -Name * -ErrorAction SilentlyContinue
  Write-Host "RunMRU 键值已清理（已备份至 $backup）"
} Catch {
  Write-Host "清理失败：$($_.Exception.Message)"
}
