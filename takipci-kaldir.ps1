# Takipciyi Windows acilisindan kaldirir ve calisiyorsa durdurur.
$l = Join-Path ([Environment]::GetFolderPath('Startup')) 'LoL Kocu Takipci.lnk'
if (Test-Path -LiteralPath $l) { Remove-Item -LiteralPath $l }
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' or Name='pyw.exe'" |
    Where-Object { $_.CommandLine -match '\btakipci\.py\b' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
'Kaldirildi.'