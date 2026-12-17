<#
.SYNOPSIS
  仅同步本机 data\codex.json 中填完整的账号，按邮箱合并，忽略大小写。
  两项都留空或未列出的账号保留服务器上的凭证。面板下次查询即生效，无需重启。
#>
param(
  [string]$SshHost = "sjd19058f",
  [string]$Root = "C:/jinyuhao/quotaboard",
  [string]$Source = (Join-Path (Split-Path -Parent $PSScriptRoot) "data\codex.json")
)
$ErrorActionPreference = "Stop"
$Root = ($Root -replace '\\', '/').TrimEnd('/')
if ($SshHost -notmatch '^(?:[\w.-]+@)?[a-z0-9][a-z0-9_.-]*\z' -or $SshHost.StartsWith('-') -or
    $Root -notmatch '^[a-z]:(?:/[a-z0-9_-][a-z0-9_.-]*)+\z') {
  throw "请指定有效的 SSH 别名和不含空格的 Windows 绝对部署路径。"
}

# 不回显凭证或 JSON 解析异常。校验规则与 quota.py 一致。
try {
  $json = Get-Content -LiteralPath $Source -Raw -Encoding UTF8
  if (-not $json.TrimStart().StartsWith('{')) { throw "format" }
  $config = ConvertFrom-Json -InputObject $json
  $updates = @{}
  foreach ($entry in $config.PSObject.Properties) {
    $pair = $entry.Value
    if ($entry.Name -notmatch '^[^\s@]+@[^\s@]+\.[^\s@]+\z' -or $pair -isnot [PSCustomObject] -or
        @($pair.PSObject.Properties).Count -ne 2 -or $pair.PSObject.Properties.Name -cnotcontains 'accessToken' -or
        $pair.PSObject.Properties.Name -cnotcontains 'accountId' -or
        $pair.accessToken -isnot [string] -or $pair.accountId -isnot [string]) { throw "format" }
    $token = $pair.accessToken.Trim()
    $id = $pair.accountId.Trim()
    if (-not $token -and -not $id) { continue }
    if ($token -notmatch '^[!-~]+\z' -or $id -notmatch '^[!-~]+\z') { throw "pair" }
    $updates[$entry.Name] = @{ accessToken = $token; accountId = $id }
  }
} catch {
  throw "凭证文件读取或校验失败。请使用 UTF-8 JSON，以邮箱为键，每项仅含 accessToken 和 accountId 两个字符串，两者须同时填写或同时留空。"
}
if (-not $updates.Count) { throw "请至少填写一组 Codex 凭证，未上传任何内容。" }

# 凭证只经 SSH 标准输入传递。Base64 避免 Windows PowerShell 转码，不放入命令行。
$cmd = @"
`$ErrorActionPreference = 'Stop'
[Console]::In.ReadLine() | & '$Root/.venv/Scripts/python.exe' -c @'
import base64, json, sys, tempfile
from pathlib import Path

root = Path(sys.argv[1])
target = root / 'data/codex.json'
if not (root / 'quotaboard/quota.py').is_file() or not (root / 'data/accounts.json').is_file():
    sys.exit(2)

def snapshot():
    try:
        return target.read_bytes()
    except FileNotFoundError:
        return None

incoming = json.loads(base64.b64decode(sys.stdin.buffer.read().strip(), validate=True))
updates = {email.casefold(): pair for email, pair in incoming.items()}
before = snapshot()
current = json.loads(before.decode('utf-8-sig')) if before is not None else {}
merged = {k: v for k, v in current.items() if k.strip().casefold() not in updates}
merged.update(updates)
temp = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent, delete=False)
pending = Path(temp.name)
try:
    with temp:
        json.dump(merged, temp, indent=2, allow_nan=False)
    if snapshot() != before:
        sys.exit(3)
    pending.replace(target)
finally:
    pending.unlink(missing_ok=True)
'@ '$Root' *> `$null
exit `$LASTEXITCODE
"@
try {
  $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
  $payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($updates | ConvertTo-Json -Compress)))
  $payload | ssh -T -o BatchMode=yes $SshHost "powershell -NoProfile -NonInteractive -EncodedCommand $encoded" *> $null
  if ($LASTEXITCODE -ne 0) { throw "ssh" }
} catch {
  throw "同步失败，请检查 SSH 连接、部署目录与远端配置文件。若页面刚写入凭证，请重试。"
}
Write-Host "已合并 $($updates.Count) 组 Codex 凭证，面板下次查询时生效。"
