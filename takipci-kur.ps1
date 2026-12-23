# Takipciyi Windows acilisina ekler ve baslatir. Kaldirmak icin: takipci-kaldir.ps1
$l = Join-Path ([Environment]::GetFolderPath('Startup')) 'LoL Kocu Takipci.lnk'
$k = (New-Object -ComObject WScript.Shell).CreateShortcut($l)
$k.TargetPath = 'C:\WINDOWS\pyw.exe'
$k.Arguments = 'takipci.py'
$k.WorkingDirectory = $PSScriptRoot
$k.IconLocation = "$PSScriptRoot\simge.ico,0"
$k.Save()
explorer.exe $l
"Kuruldu: $l"