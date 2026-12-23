$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install -r requirements.txt -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed" }
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw "Tests failed" }
python -m PyInstaller --clean --noconfirm Forgentric.spec
if ($LASTEXITCODE -ne 0) { throw "Build failed" }
& .\dist\Forgentric.exe --self-test
if ($LASTEXITCODE -ne 0) { throw "Packaged smoke test failed" }
(Get-FileHash .\dist\Forgentric.exe -Algorithm SHA256).Hash.ToLower() + "  Forgentric.exe" | Set-Content -Encoding ascii .\dist\SHA256SUMS.txt
Write-Host "Verified Windows executable: dist\Forgentric.exe"
