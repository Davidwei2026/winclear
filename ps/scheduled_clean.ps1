# ps\scheduled_clean.ps1 — 安全定时清理脚本（默认预览）
param(
  [int]$AgeDays = 7,
  [switch]$Execute = $false
)

$AllowedDirs = @(
  $env:TEMP,
  "$env:LOCALAPPDATA\Temp",
  "C:\Windows\Temp"
) | Where-Object { $_ -and (Test-Path $_) }

$Extensions = @("*.tmp","*.temp","*.log","*.bak","*.dmp","*.etl")
$Cutoff = (Get-Date).AddDays(-$AgeDays)

Write-Host "开始扫描：AgeDays=$AgeDays，目录=$($AllowedDirs -join ';')，后缀=$($Extensions -join ',')"

foreach($dir in $AllowedDirs){
  foreach($pat in $Extensions){
    Get-ChildItem -Path $dir -Include $pat -File -Recurse -Force -ErrorAction SilentlyContinue |
      Where-Object { $_.LastWriteTime -lt $Cutoff } |
      ForEach-Object {
        try {
          if(-not $Execute){
            Write-Host "[预览] $($_.FullName)"
          } else {
            Remove-Item $_.FullName -Force -ErrorAction Stop
            Write-Host "[删除] $($_.FullName)"
          }
        } catch {
          Write-Host "[跳过] $($_.FullName) => $($_.Exception.Message)"
        }
      }
  }
}
