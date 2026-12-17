# Coding Plan 额度看板（quotaboard）

集中查看 Coding Plan 账号（Claude / ChatGPT / …）的余量、重置时间和订阅到期日。支持多人共享同一个账号、按登录用户隔离数据、手动查询 Codex 余量。
后端使用 Python 标准库，前端是原生 JS，运行时无第三方依赖。

## 本地运行

```powershell
uv sync                                        # 创建 .venv（无运行时依赖，只装 dev 组的 pytest）
uv run python -m quotaboard --host 127.0.0.1 --open   # 只本机访问、免登录、自动打开浏览器
$env:QUOTABOARD_ADMIN = 'jinyuhao'             # 默认值也是 jinyuhao
uv run python -m quotaboard set-password       # 初始化管理员（交互输入两次，至少 8 位）
uv run python -m quotaboard set-password --username alice  # 新建或重置指定用户
uv run python -m quotaboard                    # 0.0.0.0:8765，必须已设口令（或带 --client-ca / --no-auth）
uv run pytest -q                               # 测试
```

`--host 127.0.0.1` 且没设口令时免登录；监听其它地址而没有任何身份验证时拒绝启动，除非明确加 `--no-auth`。

### 参数（也可用同名环境变量 `QUOTABOARD_*`）

| 参数 | 默认 | 说明 |
|---|---|---|
| `--host` / `--port` | `0.0.0.0` / `8765` | 监听地址与端口 |
| `--data` | `data/accounts.json` | 数据文件（明文 JSON）；口令文件、锁定文件放在同一目录 |
| `--auth-file` | `<数据目录>/auth.json` | 用户名和密码哈希 |
| `--codex-file` | `<数据目录>/codex.json` | 每个邮箱对应的查询凭证，也可设 `QUOTABOARD_CODEX_FILE` |
| `--refresh-minutes` | `0` | 自动查询间隔，默认关闭自动查询，只允许手动刷新；需要时也可设 `QUOTABOARD_REFRESH_MINUTES` |
| `--no-auth` | 关 | 免登录时所有人拥有管理员视图和账号编辑权限，仅用于本机调试 |
| `--max-failures` | `5` | 连续错口令多少次后锁定并停止服务 |
| `--session-hours` | `24` | 登录会话闲置多久失效 |
| `--cert` / `--key` | 无 | 服务端证书与私钥（PEM），给了就走 HTTPS |
| `--client-ca` | 无 | 要求客户端证书（mTLS），公网部署用 |
| `--secure-cookies` / `--trust-proxy` | 关 | 放在 HTTPS 反向代理后面时用 |
| `--log-file` | 无 | 日志文件，自动轮转 |
| `--open` | 关 | 启动后打开浏览器 |

子命令：`serve`（默认，可省略）、`set-password`（也接受管道输入）、`unlock`、`health`。

## 账户和归属

- 管理员由服务进程的 `QUOTABOARD_ADMIN` 指定，默认为 `jinyuhao`。切换管理员前，先创建目标用户，再修改环境变量并重启。仅使用客户端证书而未设置看板密码时，所有获准连接共用管理员视图。
- 登录后点右上角用户名可以修改自己的密码。管理员还可以新建用户、查看所有账号、编辑归属、归档或删除账号。用户名限 1 到 64 位英文字母、数字、点、下划线和短横线，统一存为小写。密码至少 8 位。修改密码需要验证当前密码，成功后本人其他会话失效。
- 新增 Coding 账号时至少勾选一个已注册用户。多人共用同一条记录，总览只计算一次。普通用户只能查看分配给自己的账号（包括归档和登录信息），可为在用账号刷新余量或手动记录已用额度。
- 管理员可收藏 `/?user=alice` 筛选归属。服务端根据会话判断访问权限，普通用户更改网址不会扩大权限。所有人都可用 `?provider=Claude+20X` 筛选服务商。浏览器分用户保存筛选和视图偏好。

## Codex 余量

### 独立授权

管理员或所属用户在首页卡片或列表点击「授权 Codex」→「获取设备码」。请核对账号邮箱，保留看板弹窗，只在 [OpenAI 设备授权页](https://auth.openai.com/codex/device) 使用本人发起的设备码。如果设备登录不可用，请在 ChatGPT 的「设置 → 安全」检查设备码登录选项，或联系工作区管理员。[官方身份验证说明](https://developers.openai.com/codex/auth/)

看板服务器会获得独立的 Codex 登录，权限不限于查询余量。只在可信的服务器上授权。看板仅调用[官方 App Server 的登录、账号和余量接口](https://developers.openai.com/codex/app-server/)，通过本地标准流通信。每条记录的登录目录独立保存在数据目录的 `codex-oauth/` 下。请按凭证保护整个目录。CLI 负责托管和按需续期，网页和日志不接收登录令牌。

授权成功前会比对邮箱，不会顺带查询额度。取消、超时或校验失败都会保留原配置。使用独立授权后，个人电脑退出 Codex 不会删除服务器登录文件。若授权失效，请点击「管理授权 → 重新授权」。点击「断开授权」会让服务器退出该记录的独立登录并清理目录，原有的手动凭证会恢复使用。归档、删除、更换邮箱或服务商也会清理旧登录。共享该记录的所有用户都会受到影响。

服务端需要支持设备码登录的官方 Codex CLI。Windows 可将已验证签名的原生可执行文件放在项目的 `bin/codex.exe`，其他平台使用 `bin/codex`，也可为服务进程设置 `QUOTABOARD_CODEX_BIN` 指向可执行文件绝对路径。当前部署使用 0.172.0。二进制文件与登录目录均不随代码发布，新主机需单独安装 CLI。未安装 CLI 时仍可使用手动凭证。

### 手动凭证

在首页「授权 Codex」中点击「手动配置凭证」或「更新手动凭证」，填写对应账号的 Access Token 和 Account ID。保存凭证后请按需手动刷新该账号，已保存的值不会返回浏览器。请勿提交完整的登录文件、平台 API Key 或刷新令牌。

管理员及该账号所属的用户均可更换凭证，更新会影响同一邮箱的查询。当前局域网部署使用明文 HTTP，仅在可信网络填写。若需跨网络使用，请启用 HTTPS 或使用下述 SSH 配置方式。

服务器在 `data/codex.json` 中按账号邮箱存储这两个字段。邮箱匹配忽略大小写。

```json
{
  "person@example.com": {"accessToken": "", "accountId": ""}
}
```

管理员也可在本机填写 `data/codex.json` 后运行 `.\deploy\sync-codex.ps1`，通过 SSH 合并填写完整的条目。至少填好一组，两个字段均留空或未列出的账号保留服务器配置。凭证文件不随代码部署。令牌过期时替换该组配置即可，下次刷新生效，无需重启。

### 查询周期

默认不会在服务启动或后台定时查询额度。面板的「刷新全部余量」只查询当前登录用户可访问的在用账号，不受页面筛选影响。「刷新余量」只查当前账号。独立授权通过 `account/rateLimits/read` 查询，手动凭证通过 `https://chatgpt.com/backend-api/codex/usage` 查询。同一账号的并发查询合并。只有显式设置 `--refresh-minutes` 或 `QUOTABOARD_REFRESH_MINUTES` 为正数时才会启用后台定时查询。面板每分钟重新读取已保存的结果，不会因此发起额度查询。

各窗口独立显示剩余百分比和重置时刻，总已用取各窗口已用百分比最大值。查询失败保留上次成功结果，已过重置时间的窗口显示待刷新。手动更新已用额度后会清除旧窗口，下一次成功查询恢复自动结果。其他服务商继续手动记录。

## 服务商档位

服务商和档位平铺在同一个字段里：`Claude 5X`、`Claude 20X`、`ChatGPT 5X`、`ChatGPT 20X`……新增账号时从候选里选，也可以手填别的名字。
结尾的档位会统一写成「空格 + 数字 + 大写 X」（`claude-20x`、`Claude 20×` 都存成 `… 20X`），同一档不会分成几组。
配色和排列顺序只看名称，同名的 5X 排在 20X 前面。

## 归档

已封号、已到期的账号可以移到归档栏：卡片左下角（列表视图是每行最后）的「归档」，选一个原因（已封号 / 已到期 / 其他）即可。
归档的账号不计入总览、时间线和账号区，集中显示在页面底部的归档栏（默认收起，点标题展开），账号信息原样保留；点「移回」回到账号区。
筛选对归档栏同样生效：栏里的账号和标题上的数量都只算当前筛选下的，筛选下没有归档账号时整栏不显示。

## 访问口令与自锁

- 看板登录密码用 PBKDF2-SHA256（60 万次迭代、独立随机盐）哈希后存在 `data/auth.json`。环境变量 `QUOTABOARD_PASSWORD` 仅在缺少管理员时初始化其密码。旧版单口令迁给管理员，曾经共用的口令应在开放服务前更换。
- 登录成功后发放 `HttpOnly; SameSite=Strict` 的会话 Cookie，会话只在内存里，闲置 24 小时失效，重启服务即全部失效。
- 登录或验证当前密码失败后延迟 1 秒。所有用户合计连续失败 `--max-failures` 次（默认 5）将写入 `data/LOCKDOWN.json`、清空会话并停止进程（退出码 3）。锁定状态下服务拒绝启动，需要人工解除。

  ```powershell
  uv run python -m quotaboard set-password     # 先换口令
  uv run python -m quotaboard unlock           # 再解除锁定，然后重新启动
  ```

- 代价：知道地址的人可以故意输错让服务停掉（拒绝服务），但拿不到数据。
- 所有响应带 `Content-Security-Policy`、`X-Frame-Options: DENY`、`X-Content-Type-Options: nosniff`、`Referrer-Policy: no-referrer`。

## 数据文件

`data/accounts.json` 结构为 `{"version": 3, "nextId": N, "accounts": [ … ]}`。Coding 账号密码、其他登录信息和单独的 Codex 凭证文件均为明文，限制数据目录的文件权限，勿提交到 Git。局域网 HTTP 传输同样是明文，跨不受信任网络时请开启 HTTPS。

| 字段 | 必填 | 说明 |
|---|---|---|
| `owners` | 是 | 归属用户名数组，新增必须选择一个或多个已有用户。旧数据中空数组仅管理员可见 |
| `name` | 是 | 账号显示名 |
| `provider` | 是 | 服务商 + 档位，如 Claude 20X、ChatGPT 5X；前端按名字（不含档位）匹配色卡，未知名字从备用色卡顺序取色 |
| `account` / `password` | 是 | 登录账号 / 密码（明文） |
| `resetDay` / `resetTime` | 是 | 每周重置：周几（1 = 周一 … 7 = 周日）/ `HH:MM` |
| `subStart` | 是 | 订阅开始时间 `YYYY-MM-DDTHH:MM`（只给日期按 00:00），订阅一个月，到期时刻自动算；到期后即使有额度也不可用 |
| `used` | 是 | 已用额度 0 到 100 |
| `quotaUpdatedAt` | 自动 | 上次成功查询或手动记录已用额度的时间。手动记录早于最近一次重置点时前端按「已重置」（0%）显示 |
| `quotaWindows` `quotaPlan` | 自动 | 余量窗口列表（周期、已用百分比、重置时刻）和套餐 |
| `quotaCheckedAt` `quotaError` | 自动 | 最近一次查询时间与错误。返回时计算 `quotaConfigured` 和 `quotaMode`（`oauth`、`manual` 或 `null`） |
| `oauthRef` | 内部 | 当前记录的独立登录目录引用，仅服务器使用，不通过 API 返回 |
| `notes` `mailPlatform` `recoveryEmail` `phone` `smsPlatform` `totp` | 否 | 备注、邮件接码平台、辅助邮箱、手机号、短信接码平台、2FA |
| `archived` | 否 | 是否在归档栏，默认 `false` |
| `archiveReason` | 否 | 归档原因：`banned`（已封号）/ `expired`（已到期）/ `other`（其他）；归档时没给按 `other`，移回后清空 |
| `archivedAt` | 自动 | 归档时间；移回后清空 |

写入是「写临时文件再替换」的原子操作，多线程访问加锁。

### 从 v1 或 v2 升级

启动时先按原版本备份成 `accounts.json.v1.bak` 或 `accounts.json.v2.bak`，已有备份不会覆盖。v1 先补档位（默认为 `20X`）和归档字段，再和 v2 一样把旧的 `owner` 转为 `owners`。原先留空、填「全部」或「共享」的账号仅管理员可见，需明确分配。尚无对应用户的旧标签保留在原账号上，创建同名用户后即可访问。

## API（除 `/api/ping`、`/login`、`/logout` 外都要先登录，未登录返回 401）

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/ping` | 存活探针，不带数据 |
| GET / POST | `/login` | 登录页 / 表单提交（`username` 和 `password`），成功后 302 跳转并下发 Cookie |
| POST | `/logout` | 退出，清 Cookie |
| POST | `/api/users` | 管理员提交 `username` 和 `password` 新建用户 |
| POST | `/api/password` | 本人提交 `currentPassword` 和 `newPassword` 修改密码 |
| GET | `/api/accounts` | 可见账号（含归档）、当前用户名、管理权限、定时刷新间隔。只有管理员会收到用户列表 |
| GET | `/api/accounts/{id}` | 查看单个账号，未分配的账号对普通用户返回 404 |
| POST | `/api/accounts` | 管理员新增，返回 201 |
| PUT / PATCH | `/api/accounts/{id}` | 局部更新。普通用户只能提交 `used`。管理员可归档 `{"archived": true, "archiveReason": "banned"}`，移回 `{"archived": false}` |
| DELETE | `/api/accounts/{id}` | 管理员删除 |
| POST | `/api/accounts/{id}/oauth/start` | 提交 `{}` 开始授权，返回 `loginId`、`verificationUrl`、`userCode` 和有效秒数 `expiresIn` |
| POST | `/api/accounts/{id}/oauth/status` 或 `/api/accounts/{id}/oauth/cancel` | 发起授权的看板会话提交 `loginId`，获取状态或取消 |
| POST | `/api/accounts/{id}/oauth/disconnect` | 提交 `{}` 退出该账号的独立登录 |
| POST | `/api/accounts/{id}/credentials` | 管理员或所属用户为在用 Codex 账号提交 `accessToken` 和 `accountId`，仅返回保存结果 |
| POST | `/api/accounts/refresh` 或 `/api/accounts/{id}/refresh` | 刷新全部可见账号或单个账号，返回逐项 `results`，包含 `id`、`ok` 和失败时的 `error` |
| GET | `/api/health` | 可见账号数、是否启用登录 / TLS。仅管理员可见数据路径和修改时间 |

校验失败返回 400 `{"error": "…"}`。

## 部署（局域网主机 192.168.51.41）

```powershell
.\deploy\deploy.ps1                 # 部署到 sjd19058f 的 C:\jinyuhao\quotaboard，端口 38471
.\deploy\deploy.ps1 -SkipPassword   # 之后更新代码，不改口令
```

`deploy.ps1` 做的事：ssh 探活 → 远端没有 uv 就把本机 `uv.exe` 传到 `C:\temp\bootstrap\` → 同步项目文件（不碰远端 `data/`）
→ 远端 `uv sync --frozen --no-dev` 建 `.venv` → 仅当远端没有用户文件且未指定 `-SkipPassword` 时生成管理员初始密码，保存在本机 `data\access-password.txt`
→ 防火墙放行、注册计划任务 `quotaboard-boot`（SYSTEM、开机自启、崩溃 1 分钟后自动重启，日志 `data\server.log`）并启动 → 本机探活 `http://192.168.51.41:38471/api/ping`。

远端命令一律经 `powershell -EncodedCommand` 执行，不依赖远端默认 shell；`.ps1` 文件保存为带 BOM 的 UTF-8（Windows PowerShell 5.1 才能正确读中文）。

服务器上的常用命令（PowerShell）：

```powershell
Get-ScheduledTask quotaboard-boot | Select-Object State
Stop-ScheduledTask quotaboard-boot; Start-ScheduledTask quotaboard-boot
Set-Location C:\jinyuhao\quotaboard
Get-Content data\server.log -Tail 50
# 使用 CLI 改密前先停止任务，完成后重新启动。也可以在看板中直接修改自己的密码。
Stop-ScheduledTask quotaboard-boot
.venv\Scripts\python.exe -m quotaboard set-password --username jinyuhao
.venv\Scripts\python.exe -m quotaboard unlock
Start-ScheduledTask quotaboard-boot
```

### 公网部署（可选，未启用）

代码已支持 HTTPS + 客户端证书：`.\deploy\make-certs.ps1` 生成私有 CA / 服务端 / 客户端证书（`certs/`，不入库），再
`.\deploy\deploy.ps1 -SshHost 139.159.214.28 -RemoteIp 139.159.214.28 -Root C:/ps-quotaboard -Tls`。
之后要把 `certs\client.pfx` 导入每台要用的设备、`ca.crt` 装进受信任根，并在云控制台安全组放行端口。没有证书的连接在 TLS 握手阶段就被拒绝，口令只是第二道门。

## 目录

```
quotaboard/   服务端（server.py 路由与命令行，auth.py 用户与会话，storage.py 存储与校验，quota.py 余量查询）
static/       前端（index.html / app.js / style.css / login.html）
data/         数据、口令哈希、锁定文件、日志（不入库、不随部署覆盖）
deploy/       deploy.ps1 / remote-setup.ps1 / sync-codex.ps1 / make-certs.ps1
tests/        pytest（tests/certs 是仅供测试的自签证书）
```

## 许可

MIT，见 LICENSE。
