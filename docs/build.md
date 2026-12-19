## 环境要求

| 依赖 | 说明 |
|---|---|
| Rust stable | Windows 上推荐 GNU 工具链 `stable-x86_64-pc-windows-gnu` |
| wasm 目标 | `rustup target add wasm32-unknown-unknown` |
| wasm-bindgen-cli | 需要 0.2.114，且可被脚本找到（见下文） |
| Python 3 | 用于 `patch_glue.py` 与本地静态服务器 |
| PHP 7.4+（可选） | 仅在部署到 PHP 主机时需要 |

## 构建

### 1. 准备 Rust 与 wasm 目标

```powershell
rustup target add wasm32-unknown-unknown
```

### 2. 准备 wasm-bindgen

三选一：

- 把预编译的 `wasm-bindgen-<版本>` 目录放到仓库根目录的 `tools/` 下（脚本会自动把其中的 `wasm-bindgen.exe` 加入 `PATH`）；
- 或安装到全局：`cargo install wasm-bindgen-cli --version 0.2.114`；
- 或自行下载官方 release 后把目录加入 `PATH`。

> 版本必须与 `Cargo.lock` 中 `wasm-bindgen` 的版本一致，否则运行时会报版本不匹配。

### 3. 执行构建

在仓库根目录执行：

```powershell
pwsh web/build.ps1
```

脚本依次完成：

1. `cargo build -p phira --target wasm32-unknown-unknown --release --no-default-features --features chat`（release profile 开启薄 LTO、单 codegen unit、`panic=abort` 与 wasm 现代指令，体积和帧率都优于旧配置）
2. `wasm-bindgen --target web` 生成 `web/pkg/phira.js` 与 `web/pkg/phira_bg.wasm`
3. 若本机装有 binaryen 的 `wasm-opt`，额外做一次 `-Oz` 压缩（未安装则自动跳过，不影响构建）
4. 调用 `tools/patch_glue.py` 把 miniquad 的 `env` 导入合并进 wasm-bindgen 胶水代码，并生成空的 `web/pkg/env.js`
5. 把根目录 `assets/` 复制到 `web/assets/`

说明：

- 脚本会优先使用 `D:\Rust`、`D:\python`（作者本机路径）作为工具链与 Python 目录，这两个目录不存在时自动回退到系统 `PATH`。如果你把自己的 Rust / Python 装在别处，直接改 `web/build.ps1` 顶部对应变量即可。
- 建议串行构建（`-j 1`），并行度过高可能因磁盘空间不足报 `os error 112`。
- `phira-main`（桌面版）不在 Web 构建范围内，可忽略；`cargo build -p phira-main` 可单独构建桌面版。

### 4. 本地运行

```powershell
python web/serve.py
```

然后打开 <http://localhost:8000/>，或直接双击 `web/start.bat`（会启动服务器并自动打开浏览器）。

首次进入页面会显示加载进度条（下载进度、速度与预计剩余时间）。

### 性能 / 渲染设置

页面右下角的齿轮按钮可以打开性能面板，选项保存在浏览器 `localStorage` 中：

- **渲染后端**：`自动`（沿用原行为）、`Vulkan / 高性能`、`WebGL / 兼容`。
  浏览器不会把 Vulkan 直接暴露给 WebAssembly；高性能模式实际是优先请求 WebGL2 +
  `high-performance` GPU（Windows/Linux 上通常走 ANGLE 的 Vulkan/D3D12 后端，
  macOS 走 Metal），关闭浏览器抗锯齿并使用无同步呈现。切换后页面会自动重载，
  以便用新参数重建 WebGL 上下文。面板同时会显示 WebGPU 适配器和 GPU 名称。
- **渲染分辨率**：100% / 85% / 70% / 50%，直接改变 canvas  backing store 尺寸，
  是低配设备提升帧率最有效的选项。
- **帧率上限**：跟随屏幕 / 60 / 30 / 24，跳过多余的 `requestAnimationFrame` 回调。
- **低配省电模式**：本次会话内关闭粒子、FXAA、后期特效与 MSAA，且不会覆盖你
  在存档里保存的原有设置。
