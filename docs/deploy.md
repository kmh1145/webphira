## 部署到 Web 服务器

Web 版是「静态站点 + 两个极小的服务端端点」，任何支持 PHP 的主机都能跑。

**前置条件**：前端把 `/__res` 与 `/__proxy` 硬编码成站点绝对路径，因此必须部署在**域名根目录**（`https://你的域名/`），不要放子目录。

**上传 `web/` 目录中的内容**：

| 项目 | 作用 |
|---|---|
| `index.html` | 页面骨架、加载遮罩、全屏按钮 |
| `index.php` | PHP 后端：静态文件、`/__res`、`/__proxy` |
| `.htaccess` | Apache 规则（MIME、响应头、rewrite）；nginx 不识别 |
| `gl.js`、`gl_extra.js`、`host.js`、`sasa_web.js` | miniquad / 宿主 JS 胶水 |
| `pkg/` | `phira.js`、`phira_bg.wasm`、`env.js`（构建产物） |
| `assets/` | 内置 respack（背景、字体、音效、图标） |
| `mod/`、`rank/`、`respack/` | mod 图标、评级图标、打击特效 |
| 散落的 `*.png` / `*.jpg` / `*.ogg` / `*.ttf` | 游戏直接加载的资源（`background.jpg`、`button.ogg`、`font.ttf` 等） |

即：除 `build.ps1`、`serve.py`、`serve.ps1`、`start.bat` 之外的全部文件（约 55 MB）。

`.htaccess` 是点文件，很多 FTP 客户端默认隐藏点文件，务必确认它真的被上传，否则 `/__res` 与 `/__proxy` 会 404。

使用 nginx 时（`nginx` 不识别 `.htaccess`，下面的规则要写进站点配置或主机面板的「伪静态 / URL Rewrite」）：

```nginx
location / {
    try_files $uri $uri/ /index.php?$args;
}
```

另外需要保证 `wasm` 映射为 `application/wasm`（Apache 由 `.htaccess` 中的 `AddType` 完成；nginx：`types { application/wasm wasm; }`），否则浏览器不会流式编译模块。

也可以用 PHP 内置服务器做本地验证（Windows 下 `PHP_CLI_SERVER_WORKERS` 不生效）：

```powershell
$env:PHP_CLI_SERVER_WORKERS=8; php -S 0.0.0.0:8000 index.php
```

### 用 GitHub CI 产物部署（Release 拉取）

本仓库的 `.github/workflows/build-web.yml` 会在 push 到 `main`（或手动触发）时自动构建：用仓库锁定的 Rust 工具链编译 wasm、按 `Cargo.lock` 下载对应版本 wasm-bindgen、生成离线缓存清单，并把整个 `web/` 目录打包为 `webphira-web.tar.gz` 发布到固定 tag 的 Release `web-latest`（每次构建覆盖旧产物，缓存版本号按构建序号自动递增）。

服务器无需登录 GitHub 即可拉取部署。首次部署先准备好运行环境：`web/serve.py`（Python 3，静态文件 + `/__res` + `/__proxy`，监听 `127.0.0.1:18080`）用 systemd 托管，前面用 Caddy 反代并自动签发 HTTPS 证书：

```ini
# /etc/systemd/system/webphira.service
[Unit]
Description=webphira
After=network.target

[Service]
WorkingDirectory=/opt/webphira/web
Environment=PHIRA_NO_BROWSER=1
ExecStart=/usr/bin/python3 /opt/webphira/web/serve.py 18080
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```
# /etc/caddy/Caddyfile
phira.example.com {
    encode gzip
    reverse_proxy 127.0.0.1:18080
}
```

之后每次更新只需在服务器上执行一键部署脚本（下载 Release 产物 → 解压 → 旧版挪到 `web-old` 留作回滚 → 切换新版 → 重启服务并自检）：

```bash
cat > /opt/webphira/deploy.sh <<'EOS'
#!/bin/bash
set -euo pipefail
URL="https://github.com/kmh1145/webphira/releases/download/web-latest/webphira-web.tar.gz"
TMP=$(mktemp -d)
trap "rm -rf $TMP" EXIT
curl -fL "$URL" -o "$TMP/webphira-web.tar.gz"
mkdir -p "$TMP/web"
tar xzf "$TMP/webphira-web.tar.gz" -C "$TMP/web"
test -f "$TMP/web/pkg/phira_bg.wasm"
rm -rf /opt/webphira/web-old
mv /opt/webphira/web /opt/webphira/web-old
mv "$TMP/web" /opt/webphira/web
systemctl restart webphira
EOS
chmod +x /opt/webphira/deploy.sh
/opt/webphira/deploy.sh
```

回滚：把 `web-old` 挪回 `web` 后 `systemctl restart webphira` 即可。注意产物包里不含 `serve.py` 本身以外的服务端配置，首次部署时 `serve.py` 随包一起解压到 `web/` 目录。
