# Programı ve kurulum dosyasını "cikti" klasörüne derler. GitHub Actions da bunu çalıştırır.
param([string]$Python = 'python', [string]$Iscc = 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe')
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$surum = [regex]::Match((Get-Content guncelleme.py -Raw), 'SURUM = "(\d+\.\d+\.\d+)"').Groups[1].Value
if (-not $surum) { throw 'Sürüm okunamadı' }
$ErrorActionPreference = 'Continue'  # PyInstaller günlüğünü stderr'e yazar
& $Python -m PyInstaller --noconfirm --clean --log-level ERROR --windowed --name 'LoL Kocu' --icon "$PSScriptRoot\simge.ico" --add-data "$PSScriptRoot\arayuz.html;." --add-data "$PSScriptRoot\meta.json;." --add-data "$PSScriptRoot\lig_hatalari.json;." --distpath cikti --workpath cikti\ara --specpath cikti\ara --paths . baslat.py
if ($LASTEXITCODE) { throw 'PyInstaller başarısız' }
& $Iscc /Qp "/DSurum=$surum" kurulum.iss
if ($LASTEXITCODE) { throw 'Kurulum dosyası derlenemedi' }
"Hazır: cikti\LoL-Kocu-Kurulum-$surum.exe"
