## 目录结构

```
phira/             游戏本体（Rust）
prpr/              引擎
prpr-avc/          AVC 视频解码
prpr-l10n/         本地化
prpr-pbc/          pbc 谱面格式
prpr-auto-offset/  自动偏移
phira-monitor/     监控工具
phira-main/        桌面版入口（非 Web 必需）
vendor/            随仓库提供的补丁依赖（sasa、getrandom、phira-mp-common）
web/               网页外壳与构建/运行脚本
  index.html         页面骨架 + 首屏加载进度条
  index.php          PHP 后端（静态文件 / __res / __proxy）
  .htaccess          Apache 规则（MIME、响应头、rewrite）
  gl.js              miniquad 的 WebGL / 事件层
  gl_extra.js        WebGL 额外绑定
  host.js            宿主绑定（存储、剪贴板、输入框、键盘转发）
  sasa_web.js        WebAudio 音频后端
  build.ps1          构建脚本
  start.bat          一键启动（本地服务器 + 打开浏览器）
  serve.py           本地静态服务器
  assets/ mod/ rank/ respack/  游戏资源
  pkg/               构建产物（不随仓库提供，由构建脚本生成）
tools/             构建辅助脚本（patch_glue.py）
```
