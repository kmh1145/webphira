## 与桌面版的差异

- **文件系统**：wasm 下没有真实文件系统，改为内存 VFS + IndexedDB 持久化，谱面可跨刷新保留
- **音频**：使用 sasa 的 WebAudio 后端（`ScriptProcessorNode` 拉取样本），并保证全局只有一个 Mixer
- **资源加载**：所有游戏资源走无扩展名的 `/__res` 端点（`text/plain` + `inline`），避免下载管理器（IDM 等）拦截
- **输入**：键盘事件在 document 级捕获后转发给 canvas；登录等文本输入使用页内 HTML 覆盖层，不使用 `window.prompt`
- **网络**：同源 `/__proxy` 代理绕过浏览器 CORS
- **多人联机**：浏览器不能开原始 TCP，所以把 phira-mp 的字节流交给后端「HTTP 隧道」
  （`POST /__mp/open`、`/__mp/send`、`/__mp/tunnel`），协议编解码（`vendor/phira-mp-common`）
  与桌面版完全共用。隧道地址取页面里的 `window.__phiraMpBase`

## 已知限制

- **导出谱面 / respack 相关功能不可用**：这些路径依赖 `std::thread::spawn`，wasm 单线程下会 panic
- 首次加载需下载约 9 MB 的 wasm 与游戏资源，网络较慢时黑屏等待属正常现象
