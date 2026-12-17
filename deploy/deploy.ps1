<#
.SYNOPSIS
  一键部署。默认局域网主机（SSH 别名 sjd19058f = 192.168.51.41，根目录 C:\jinyuhao\quotaboard，端口 38471，HTTP + 用户名密码登录，开机自启）。
  远端命令一律经 powershell -EncodedCommand 执行，不依赖远端默认 shell 是 cmd 还是 PowerShell；路径写正斜杠。
  步骤：ssh 探活 → 远端没有 uv 就上传本机 uv.exe → 同步项目文件（不碰远端 data/）→ 远端建 .venv
       → 仅首次安装时生成管理员密码 → 注册计划任务并启动 → 本机探活。
.EXAMPLE
  .\deploy\deploy.ps1                                   # 局域网
  .\deploy\deploy.ps1 -SkipPassword                     # 更新代码，不改口令
  .\deploy\deploy.ps1 -SshHost 139.159.214.28 -RemoteIp 139.159.214.28 -Root C:/ps-quotaboard -Tls   # 公网：HTTPS + 客户端证书（先 make-certs.ps1）
#>
param(
  [string]$SshHost = "sjd19058f",
  [string]$RemoteIp = "192.168.51.41",
  [string]$Root = "C:/jinyuhao/quotaboard",
  [int]$Port = 38471,
  [switch]$Tls,
  [string]$CertsDir = (Join-Path (Split-Path -Parent $PSScriptRoot) "certs"),
  [switch]$NoAuth,
  [switch]$SkipPassword
)
$ErrorActionPreference = "Stop"
$Local = Split-Path -Parent $PSScriptRoot
$Root = $Root -replace '\\', '/'
$RootWin = $Root -replace '/', '\'

function Invoke-Remote([string]$Script) {
  $b64 = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes("[Console]::OutputEncoding=[Text.Encoding]::UTF8; `$ProgressPreference='SilentlyContinue'; " + $Script))
  $out = ssh -o BatchMode=yes $SshHost "powershell -NoProfile -ExecutionPolicy Bypass -EncodedCommand $b64"
  if ($LASTEXITCODE -ne 0) { throw "远端命令失败（exit $LASTEXITCODE）：$Script`n$out" }
  $out
}
function Copy-Remote([string[]]$Paths, [string]$Dest) {
  scp -q -r $Paths "${SshHost}:$Dest"
  if ($LASTEXITCODE -ne 0) { throw "scp 失败：$($Paths -join ', ') -> $Dest" }
}

# ---- 0. 探活 ----
$hn = (Invoke-Remote "hostname") | Select-Object -Last 1
Write-Host "==> $SshHost ($RemoteIp) = $hn，根目录 $RootWin，端口 $Port，$(if ($Tls) { 'HTTPS + 客户端证书' } else { 'HTTP' })"

# ---- 1. 证书（仅 -Tls）----
if ($Tls) {
  foreach ($f in @("ca.crt", "server.crt", "server.key", "client.crt", "client.key")) {
    if (-not (Test-Path (Join-Path $CertsDir $f))) { throw "缺少 $CertsDir\$f，先运行 .\deploy\make-certs.ps1" }
  }
}

# ---- 2. uv ----
$hasUv = (Invoke-Remote "(Test-Path C:/temp/bootstrap/uv.exe) -or [bool](Get-Command uv -ErrorAction SilentlyContinue)") | Select-Object -Last 1
if ("$hasUv".Trim() -ne "True") {
  $localUv = (Get-Command uv).Source
  Write-Host "==> 远端没有 uv，上传本机 $localUv → C:/temp/bootstrap/uv.exe"
  Invoke-Remote "New-Item -ItemType Directory -Force C:/temp/bootstrap | Out-Null" | Out-Null
  Copy-Remote @($localUv) "C:/temp/bootstrap/uv.exe"
}

# ---- 3. 同步文件 ----
$stage = Join-Path $env:TEMP ("quotaboard-deploy-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force $stage | Out-Null
foreach ($item in @("pyproject.toml", "uv.lock", ".python-version", "README.md", "quotaboard", "static", "deploy")) {
  Copy-Item (Join-Path $Local $item) -Destination $stage -Recurse -Force
}
$stagePath = (Resolve-Path -LiteralPath $stage).ProviderPath
if ((Split-Path $stagePath -Parent) -ne (Resolve-Path -LiteralPath $env:TEMP).ProviderPath -or
    (Split-Path $stagePath -Leaf) -notmatch '^quotaboard-deploy-[a-f0-9]{32}$') { throw "临时路径异常" }
foreach ($cache in (Get-ChildItem -LiteralPath $stagePath -Recurse -Directory -Filter "__pycache__")) {
  if (-not $cache.FullName.StartsWith("$stagePath\")) { throw "缓存路径异常" }
  Remove-Item -LiteralPath $cache.FullName -Recurse -Force
}
if ($Tls) {
  New-Item -ItemType Directory -Force (Join-Path $stage "certs") | Out-Null
  foreach ($f in @("ca.crt", "server.crt", "server.key")) { Copy-Item (Join-Path $CertsDir $f) (Join-Path $stage "certs") }   # 只传服务端需要的三件
}
Invoke-Remote "New-Item -ItemType Directory -Force $Root, $Root/data, C:/temp/bootstrap | Out-Null" | Out-Null
Write-Host "==> scp 项目文件 → ${SshHost}:$Root/"
Copy-Remote (Get-ChildItem $stage -Force | ForEach-Object { $_.FullName }) "$Root/"
Remove-Item -LiteralPath $stagePath -Recurse -Force

# ---- 4. 远端建环境 ----
$setup = "powershell -NoProfile -ExecutionPolicy Bypass -File $Root/deploy/remote-setup.ps1 -Root $Root -Port $Port"
Invoke-Remote "$setup -Stage env"

# ---- 5. 已有用户时不重置管理员密码 ----
$pwFile = Join-Path $Local "data\access-password.txt"
if (-not $NoAuth -and -not $SkipPassword) {
  $existing = (Invoke-Remote "Test-Path -LiteralPath '$Root/data/auth.json'") | Select-Object -Last 1
  if ("$existing".Trim() -eq "True") { $SkipPassword = $true }
}
if (-not $NoAuth -and -not $SkipPassword) {
  New-Item -ItemType Directory -Force (Split-Path $pwFile -Parent) | Out-Null
  $bytes = New-Object byte[] 15
  $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
  try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
  $password = [Convert]::ToBase64String($bytes)
  $tmp = Join-Path $env:TEMP ("quotaboard-pw-" + [guid]::NewGuid().ToString("N") + ".txt")
  [IO.File]::WriteAllText($tmp, $password + "`n", [Text.Encoding]::ASCII)
  Copy-Remote @($tmp) "C:/temp/bootstrap/quotaboard-pw.txt"
  Remove-Item $tmp -Force
  Invoke-Remote "Set-Location $Root; Get-Content C:/temp/bootstrap/quotaboard-pw.txt | .venv/Scripts/python.exe -m quotaboard set-password --data $Root/data/accounts.json; Remove-Item C:/temp/bootstrap/quotaboard-pw.txt -Force" | Out-Null
  [IO.File]::WriteAllText($pwFile, $password + "`n", [Text.Encoding]::ASCII)
  Write-Host "==> 访问口令已设置，保存在本机 $pwFile（已 gitignore）"
}

# ---- 6. 远端计划任务 + 启动 ----
$flags = ""
if ($Tls) { $flags += " -Tls" }
if ($NoAuth) { $flags += " -NoAuth" }
Invoke-Remote "$setup -Stage service$flags"

# ---- 7. 本机探活 ----
if ($Tls) {
  $url = "https://${RemoteIp}:$Port/"
  & uv run python -m quotaboard health --url "${url}api/ping" --ca (Join-Path $CertsDir "ca.crt") --cert (Join-Path $CertsDir "client.crt") --key (Join-Path $CertsDir "client.key")
} else {
  $url = "http://${RemoteIp}:$Port/"
  & uv run python -m quotaboard health --url "${url}api/ping"
}
if ($LASTEXITCODE -ne 0) {
  Write-Warning "从本机连不上 ${RemoteIp}:$Port（服务器本地已监听）。公网机器请检查云控制台安全组是否放行 TCP $Port。"
  exit 1
}
Write-Host "==> 部署完成：$url"
if ($Tls) { Write-Host "    浏览器需先导入 certs\client.pfx 与 ca.crt" }
if (-not $NoAuth -and -not $SkipPassword -and (Test-Path $pwFile)) { Write-Host "    管理员初始密码见 $pwFile" }
