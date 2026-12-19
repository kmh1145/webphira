## 使用的开源项目

本项目是 **Phira** 的衍生作品，绝大部分代码来自上游，另有浏览器移植层的修改。

| 项目 | 用途 | 许可证 |
|---|---|---|
| [TeamFlos/phira](https://github.com/TeamFlos/phira) | 上游项目：游戏本体、引擎 `prpr`、本地化、谱面格式、自动偏移等 | GPL-3.0 |
| [TeamFlos/phira-mp](https://github.com/TeamFlos/phira-mp) | 多人联机协议（`phira-mp-common` / `phira-mp-client`） | GPL-3.0 |
| [Mivik/prpr-macroquad](https://github.com/Mivik/prpr-macroquad) | macroquad 分支（Phira 使用的图形框架） | MIT / Apache-2.0 |
| [Mivik/prpr-miniquad](https://github.com/Mivik/prpr-miniquad) | miniquad 分支（底层窗口 / WebGL 抽象） | MIT / Apache-2.0 |
| [Mivik/sasa](https://github.com/Mivik/sasa) | 音频库（仓库内 `vendor/sasa` 增加 WebAudio 后端） | MIT / Apache-2.0 |
| [rustwasm/wasm-bindgen](https://github.com/rustwasm/wasm-bindgen) | Rust ↔ JS 绑定与 wasm 加载胶水 | MIT / Apache-2.0 |
| [tokio](https://github.com/tokio-rs/tokio) | 异步运行时 | MIT |
| [reqwest](https://github.com/seanmonstar/reqwest) | HTTP 客户端 | MIT / Apache-2.0 |
| [serde](https://github.com/serde-rs/serde) / serde_json / serde_yaml | 序列化 | MIT / Apache-2.0 |
| [image](https://github.com/image-rs/image) | 图像解码与处理 | MIT / Apache-2.0 |
| [lyon](https://github.com/nical/lyon) | 2D 路径三角化 | MIT / Apache-2.0 |
| [nalgebra](https://github.com/dimforge/nalgebra) | 线性代数 | Apache-2.0 |
| [symphonia](https://github.com/pdeljanov/Symphonia) | 音频解码 | MPL-2.0 |
| [fluent](https://github.com/projectfluent/fluent-rs) | 本地化 | Apache-2.0 / MIT |
| [zip-rs](https://github.com/zip-rs/zip2) | zip 谱面包解析 | MIT |
| [rust-random/getrandom](https://github.com/rust-random/getrandom) | 随机数（仓库内 `vendor/` 版本改为调用页面 `host_random`） | MIT / Apache-2.0 |
| [rust-lang/regex](https://github.com/rust-lang/regex) | 正则 | MIT / Apache-2.0 |
| [rayon](https://github.com/rayon-rs/rayon) | 并行迭代（部分依赖启用） | MIT / Apache-2.0 |

游戏内美术、字体、音效与示例谱面资源来自上游 Phira 仓库。移植层的 JS（`web/gl.js`、`web/host.js`、`web/sasa_web.js`、`web/index.html`、`web/index.php`）与本仓库新增的 Rust 代码同样以 GPL-3.0 发布。

## 许可证

本项目以 **GNU General Public License v3.0（GPL-3.0）** 开源，完整协议文本见 [LICENSE](./LICENSE)。

由于它是 [Phira](https://github.com/TeamFlos/phira)（GPL-3.0）的衍生作品，分发本项目的修改版或二进制时，必须同样以 GPL-3.0 提供完整对应源码。
