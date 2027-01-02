$ErrorActionPreference = 'Stop'
$root = 'D:\fix02_v4\pkg'
$s = (Get-Content "$root\status.txt" -Raw).Trim()
if ($s -ne '0') { throw "Build status is $s" }
$pkg = "$root\out\IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg"
$fi = Get-Item $pkg
Write-Output ("PKG_SIZE=" + $fi.Length)
Write-Output ("PKG_SHA256=" + (Get-FileHash $pkg -Algorithm SHA256).Hash.ToLower())
Write-Output ("PKG_MD5=" + (Get-FileHash $pkg -Algorithm MD5).Hash.ToLower())
$servers = (Invoke-RestMethod -Uri 'https://api.gofile.io/servers' -TimeoutSec 30).data.servers
$srv = $servers[0].name
Write-Output ("SERVER=" + $srv)
$out = "$root\upload_response.json"
Remove-Item $out -ErrorAction SilentlyContinue
$url = "https://$srv.gofile.io/uploadfile"
& curl.exe -sS --retry 3 --retry-delay 5 --connect-timeout 30 --max-time 1500 -F "file=@$pkg;filename=IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg" $url -o $out
$rc = $LASTEXITCODE
Write-Output ("CURL_RC=" + $rc)
if (Test-Path $out) { Get-Content $out -Raw }
if ($rc -ne 0) { exit $rc }
