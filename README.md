# 抗翻录攻击音频水印算法复现与改进

**音频内容保护系统（DWT-FDPS 数字音频水印）**

语音识别与合成课程个人项目。完整复现论文 *A novel audio watermarking algorithm robust against recapturing attacks*（MTAP 2023）的嵌入、同步、盲提取与攻击评测流程，并封装为桌面端 Web 工作台部署到华为云。个人独立完成（无组内分工）。

- 项目仓库：<https://github.com/X1Fen9/audio-watermark>
- 在线演示：<http://1.92.91.222:8000>
- 项目报告：[`docs/项目报告.docx`](docs/项目报告.docx)
- 论文原文：[`docs/s11042-022-14197-w.pdf`](docs/s11042-022-14197-w.pdf)
- 汇报 PPT：[`docs/项目汇报PPT.pptx`](docs/项目汇报PPT.pptx)

**目录**

- [抗翻录攻击音频水印算法复现与改进](#抗翻录攻击音频水印算法复现与改进)
  - [1. 项目简介](#1-项目简介)
  - [2. 项目文件说明](#2-项目文件说明)
    - [2.1 文档索引（`docs/`）](#21-文档索引docs)
    - [2.2 输出目录说明（`output/`）](#22-输出目录说明output)
    - [2.3 代码与依赖索引](#23-代码与依赖索引)
  - [3. 运行方法](#3-运行方法)
    - [3.1 命令行 / 算法](#31-命令行--算法)
    - [3.2 前端本地启动](#32-前端本地启动)
  - [4. 后端说明](#4-后端说明)
    - [4.1 架构与模块](#41-架构与模块)
    - [4.2 API 接口](#42-api-接口)
  - [5. 前端说明](#5-前端说明)
  - [6. 部署说明](#6-部署说明)

---

## 1. 项目简介

项目面向数字音频版权保护与翻录攻击场景。算法以 4 s 为帧：前 44 个子段用 DWT 近似系数关系嵌入 m 序列同步码，后 56 个子段通过三段 FDPS 特征关系量化 56 bit 版权位；提取端结合前缀和盲搜、起点/逐帧精修、缩放估计与多帧投票完成提取。

系统支持 WAV 上传、嵌入水印、盲检测提取、17 项论文攻击与补充攻击的流式评测。后端保留 `paper / balanced / robust / lean / best` 五档参数，前端展示 `paper`（论文）与 `best`（最佳）两档。

关键结果（15 组变化谐波测试，每次 33 项攻击）：

- `paper` 档：三音频平均 SNR **21.89 dB**；音高 80%/120% BER **0.393–0.518 / 0.321–0.500**，模拟翻录 **0.500–0.571**。
- `robust` 档：平均通过项最高（**25.3/33**）、平均 BER 最低（**0.0808**），平均 SNR **15.89 dB**。
- `best` 档：平均 SNR **19.79 dB**、平均通过 **23.7/33**、平均 BER **0.1063**；相对 `paper` 改善，但未消除音高/翻录误码，且在 60 s/180 s 音频上 SNR 低于 20 dB。
- 15 次干净检测均为 **P=1.00、BER=0**；完整对照见 [`docs/实验结果汇总.md`](docs/实验结果汇总.md)，方法与分析见项目报告。

> 使用提示：公网演示无访问控制，请只上传自己有权使用的音频；商业音乐仅建议本地离线测试。

---

## 2. 项目文件说明

```text
.
├─ README.md
├─ docs/             项目报告、汇报 PPT、实验结果汇总、论文原文、复现问答
├─ src/
│  ├─ audio_watermark.py  核心水印算法
│  ├─ attacks.py          攻击模拟库
│  ├─ presets.py          五档参数预设
│  ├─ cli.py              通用命令行测试入口
│  └─ requirements.txt
├─ webapp/           FastAPI 服务、adapter.py、static/、selftest.py、requirements.txt
├─ deploy/           awm-web.service
├─ output/           CLI 测试输出（每次运行独立时间戳目录）
└─ test_audio/       harmonic_12s.wav（3 段变化谐波）、harmonic_1min.wav（5 段变化谐波）、harmonic_3min.wav（15 段变化谐波）
```

### 2.1 文档索引（`docs/`）

| 文件 | 说明 |
|---|---|
| [`项目报告.docx`](docs/项目报告.docx) | 完整项目报告：背景、方法、原文偏离、实验、结果分析、局限与加分项 |
| [`项目汇报PPT.pptx`](docs/项目汇报PPT.pptx) | 正式汇报 PPT（10 页） |
| [`实验结果汇总.md`](docs/实验结果汇总.md) | 15 组测试的 SNR、关键攻击 BER 与通过项汇总 |
| [`s11042-022-14197-w.pdf`](docs/s11042-022-14197-w.pdf) | 论文原文 |
| [`论文复现疑问汇总.docx`](docs/论文复现疑问汇总.docx) | 论文复现过程中的疑问整理 |
| [`疑问答复.pdf`](docs/疑问答复.pdf) | 论文复现疑问的答复记录 |

### 2.2 输出目录说明（`output/`）

`output/` 保存命令行测试生成的完整产物。每次带保存参数运行都会创建一个独立目录：

```text
output/
└─ <测试时间>_<原音频名>_<预设>/
   ├─ <原音频名>_wm.wav
   ├─ result.md
   └─ attack/
      └─ <原音频名>_<攻击名>.wav
```

当前保留 15 次测试：`harmonic_12s.wav`、`harmonic_1min.wav`、`harmonic_3min.wav` 三个音频 × `paper / balanced / robust / lean / best` 五档预设；每次测试使用 `--attacks all`（论文与补充攻击去重后共 33 项，含“无攻击”），并输出 `result.md`、水印音频和逐项攻击音频。

### 2.3 代码与依赖索引

- `src/audio_watermark.py`、`src/attacks.py`、`src/presets.py`：核心算法、攻击模拟与五档预设，核心算法只依赖 `numpy`。
- `src/cli.py`：通用命令行测试入口，对任意 8 秒以上 PCM WAV 执行嵌入、盲检测与攻击评测；可选保存 `result.md`、水印音频和攻击音频。
- `webapp/`：`adapter.py`（唯一算法适配层）、`server.py`（FastAPI 路由）、`run.py`、`selftest.py`、`static/`。
- `deploy/`：`awm-web.service`（systemd 服务，直接监听 8000 端口）。
- 依赖文件：[`src/requirements.txt`](src/requirements.txt)（numpy / scipy）、[`webapp/requirements.txt`](webapp/requirements.txt)（numpy / scipy / fastapi / uvicorn / python-multipart）。

---

## 3. 运行方法

环境要求：Python 3.10+，在项目根目录执行。

```powershell
python -m pip install -r src/requirements.txt
python -m pip install -r webapp/requirements.txt
```

### 3.1 命令行 / 算法

```powershell
python src/cli.py test_audio/harmonic_12s.wav                               # 仅终端输出
python src/cli.py "E:\你的音频.wav" --preset best --attacks all --save-all  # 保存完整产物到 output/
python src/cli.py test_audio/harmonic_12s.wav --save-report --save-wm       # 只保存报告和水印音频
python src/cli.py test_audio/harmonic_1min.wav --save-attacks               # 只保存攻击音频
python src/cli.py --list-attacks                                            # 查看可用攻击标签
```

`--attacks` 支持 `quick`（默认）、`none`、`paper`、`supp`、`all` 或逗号分隔的中文标签；`--preset` 可取 `paper / balanced / robust / lean / best`。输出选项 `--save-wm`、`--save-report`、`--save-attacks` 可分别启用，`--save-all` 等价于三者全开；不传保存选项时不创建文件，只在终端打印结果。

### 3.2 前端本地启动

```powershell
python webapp/run.py
# 浏览器打开 http://127.0.0.1:8000
```

服务启动后另开终端自测：

```powershell
python webapp/selftest.py test_audio/harmonic_12s.wav
python webapp/selftest.py test_audio/harmonic_12s.wav --base http://127.0.0.1:8000
python webapp/selftest.py "E:\你的音频.wav" --all
```

`selftest.py` 用于确认 Web 服务接口链路是否正常；默认使用 `paper` 档并跑 3 项常用攻击，`--all` 跑全部攻击。服务不在 8000 端口时通过 `--base` 指定地址。

---

## 4. 后端说明

### 4.1 架构与模块

```mermaid
flowchart LR
    UI[桌面端浏览器<br/>HTML/CSS/JS] -->|HTTP JSON / multipart| API[FastAPI<br/>webapp/server.py]
    API --> AD[适配层<br/>webapp/adapter.py]
    AD --> CORE[核心算法包<br/>src/audio_watermark.py]
    API --> OUT[输出音频<br/>webapp/output/]
```

- `webapp/adapter.py`：WAV 解码、混单、重采样 44.1 kHz、调用嵌入/检测、执行攻击集；是唯一与算法耦合的文件。
- `webapp/server.py`：路由、静态托管、输出下载；输出文件保留 3 天后自动清理。
- 核心算法包不依赖 Web 层；`src/cli.py` 与 `webapp/` 依赖它。

### 4.2 API 接口

除 `GET /api/health`、`GET /api/meta`、`GET /output/{name}` 外，均使用 `multipart/form-data`；`/api/attack` 返回 NDJSON 流。

| 接口 | 输入 / 返回 |
|---|---|
| `GET /api/health` | 返回 `ok`、`error`、`target_sr`（44100） |
| `GET /api/meta` | 返回五档预设、攻击列表与限制（`max_mb=40`、`min_seconds=8`、`max_seconds=180`） |
| `POST /api/embed` | 字段 `file`、`payload`（默认 `UESTC23`，56 bit）、`preset`；返回 `snr`、`duration`、`frames`、`params`、`msg_bits_str`、`watermarked_url`、`original_url` |
| `POST /api/detect` | 字段 `file`、`payload?`、`preset`；返回 `detection`（P）、`ber`、`start`、`sync_ok`、`sync_hamming`、`frames[]`、`bits_str`、`text`、`params` |
| `POST /api/attack` | 字段 `file`、`payload`、`preset`、`attacks`（JSON 数组，取自 `/api/meta` 的 `attacks[].id`）；逐行返回 `start` / `result` / `done` |

约束：仅 PCM WAV，≤40 MB、8–180 s；多声道自动混为单声道并重采样到 44.1 kHz，输出单声道 16-bit WAV。前端只展示 `paper` 与 `best`，接口保留五档。

性能：攻击耗时随时长与攻击项数增长；上传非 WAV 返回 400；算法异常可通过 `/api/health` 的 `error` 定位。

---

## 5. 前端说明

- 零构建原生 HTML/CSS/JS 桌面端单页工作台，无外部 CDN；未做移动端适配。
- 顶部三步导航：**嵌入水印**、**检测提取**、**攻击评测**；右上角仅显示 **论文 / 最佳** 两档策略。
- 嵌入水印页展示波形、嵌入 SNR、时长、帧数与输出音频；检测提取页展示 P、BER、同步起点、解出文本与 56 bit 比特矩阵；攻击评测页按基线、信号处理、去同步攻击、时间缩放、音高缩放、翻录六组展示攻击项，结果以逐项卡片（BER、P、起点、帧数与攻击音频下载）配合可折叠 BER 对比条形图和右侧通过率汇总呈现。
- 相关文件：[`webapp/static/index.html`](webapp/static/index.html)、[`webapp/static/app.js`](webapp/static/app.js)、[`webapp/static/style.css`](webapp/static/style.css)。

---

## 6. 部署说明

项目部署在华为云 ECS 上，公网地址为 <http://1.92.91.222:8000>。

部署过程如下：

1. 在华为云控制台创建 ECS，绑定公网 IP `1.92.91.222`，并在安全组入方向放行 `22` 和 `8000` 端口。
2. 在本地项目根目录把运行所需的 `src`、`webapp`、`deploy`、`test_audio` 上传到服务器：

   ```bash
   scp -r src webapp deploy test_audio root@1.92.91.222:/tmp/awm-release
   ```

3. 登录服务器，把代码放到 `/opt/awm/app`，虚拟环境放在 `/opt/awm/venv`，并安装依赖：

   ```bash
   ssh root@1.92.91.222

   mkdir -p /opt/awm/app /opt/awm/backups
   cp -a /tmp/awm-release/src /opt/awm/app/
   cp -a /tmp/awm-release/webapp /opt/awm/app/
   cp -a /tmp/awm-release/deploy /opt/awm/app/
   cp -a /tmp/awm-release/test_audio /opt/awm/app/
   cd /opt/awm/app
   python3 -m venv /opt/awm/venv
   /opt/awm/venv/bin/pip install -U pip
   /opt/awm/venv/bin/pip install -r webapp/requirements.txt
   ```

4. 把 `deploy/awm-web.service` 配置为 systemd 服务并启动。该服务实际执行：

   ```text
   /opt/awm/venv/bin/python webapp/run.py --host 0.0.0.0 --port 8000
   ```

   ```bash
   sudo cp deploy/awm-web.service /etc/systemd/system/
   sudo systemctl daemon-reload
   sudo systemctl enable --now awm-web
   ```

5. 部署完成后，用 `http://1.92.91.222:8000/api/health` 确认服务返回 `{"ok": true}`，并在浏览器打开 <http://1.92.91.222:8000> 验证了嵌入、检测和攻击评测。

后续修改代码时，先把旧代码备份到 `/opt/awm/backups/`，上传并替换 `/opt/awm/app`，再执行 `sudo systemctl restart awm-web`，并用 `journalctl -u awm-web -n 100 --no-pager` 查看日志。
