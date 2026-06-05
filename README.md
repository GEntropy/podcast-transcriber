# podcast-transcriber

> 把播客转录成 Obsidian 友好的 Markdown，本地跑，不花 API 钱。
> Transcribe podcasts into Obsidian-friendly Markdown, locally — no API fees.

[中文](#中文) · [English](#english)

---

## 中文

一个**给 AI agent 用的 skill**，也可以**当作纯命令行工具**。

把 Apple Podcasts 链接（或本地音频）丢进来，输出一份带 frontmatter、每 5 分钟一个时间戳的 Markdown，直接放进任何 Obsidian / Logseq / 笔记仓库即可。

### 它做什么

- ✅ 解析 Apple Podcasts 链接（`podcasts.apple.com/...`）→ 自动找音频
- ✅ 本地音频文件（`.mp3` / `.m4a` / `.wav` / `.aac` / `.flac`）
- ✅ 直链音频 URL
- ✅ `mlx-whisper` 本地转录（Apple Silicon 优化，免费）
- ✅ 中文 / 英文（`--language zh|en`）
- ✅ 输出 Obsidian 风格 Markdown：YAML frontmatter + 5 分钟时间戳锚点

### 适用环境

- **macOS Apple Silicon**（M1/M2/M3/M4）— mlx-whisper 在 Apple GPU 上有最佳加速
- 也能跑在 Intel Mac / Linux，但会回退到 CPU，速度慢很多
- 需要 Python 3.10+ 和 ffmpeg

### 安装

#### 方式 A：让 AI agent 帮你装（推荐）

把这段话发给 Claude Code / Codex / Cursor / 任意能执行命令的 agent：

> 帮我安装这个 skill：https://github.com/GEntropy/podcast-transcriber
>
> 步骤：
> 1. `git clone` 到 `~/.claude/skills/podcast-transcriber`（如果是 Claude Code）或合适的位置
> 2. `pip3 install -r ~/.claude/skills/podcast-transcriber/requirements.txt`
> 3. 确认 ffmpeg 已安装（`which ffmpeg`，没有就 `brew install ffmpeg`）
> 4. 装完告诉我

agent 装完后，直接说 *"用这个 skill 转录 [Apple Podcasts 链接]"* 即可。**首次使用会问你想把转录文件保存到哪里**，回答一次后就记住了。

#### 方式 B：手动安装

```bash
# 1. clone 到任意位置（Claude Code 用户建议放 ~/.claude/skills/）
git clone https://github.com/GEntropy/podcast-transcriber.git ~/.claude/skills/podcast-transcriber

# 2. 安装 Python 依赖
pip3 install -r ~/.claude/skills/podcast-transcriber/requirements.txt

# 3. 装 ffmpeg
brew install ffmpeg          # macOS
# sudo apt install ffmpeg    # Ubuntu/Debian

# 4. 配置输出目录（首次）
python3 ~/.claude/skills/podcast-transcriber/scripts/transcribe.py \
  --set-output-dir ~/Documents/Podcasts
```

### 使用

**给 agent**：直接发链接或说明用途，agent 会按 `SKILL.md` 流程执行。

**直接命令行**：

```bash
TRANSCRIBE=~/.claude/skills/podcast-transcriber/scripts/transcribe.py

# 中文播客（默认）
python3 $TRANSCRIBE 'https://podcasts.apple.com/cn/podcast/.../id123?i=456'

# 英文播客
python3 $TRANSCRIBE 'https://podcasts.apple.com/...' --language en

# 本地音频
python3 $TRANSCRIBE ./episode.mp3

# 直链（Apple Podcasts 解析失败时的后备方案）
python3 $TRANSCRIBE 'placeholder' --audio-url 'https://example.com/episode.mp3'

# 临时换输出目录（不写入配置）
python3 $TRANSCRIBE ./episode.mp3 --output-dir ~/Notes/Inbox

# 看当前配置
python3 $TRANSCRIBE --show-config
```

首次转录会自动下载 Whisper 模型（~1.5GB），后续复用。

### 输出格式

```markdown
---
type: source
url: "https://podcasts.apple.com/..."
title: "..."
author: "节目名"
published: 2025-XX-XX
date_fetched: 2026-XX-XX
keywords: [podcast, zh]
duration: "1小时23分钟"
---

# 标题

**节目**: 节目名 | **时长**: 1小时23分钟
**原始链接**: [Apple Podcasts](...)

---

## 转录全文


**[00:00:00]**

第一段内容……

**[00:05:00]**

第五分钟开始的内容……
```

文件名：`{YYYY-MM-DD}-{标题-slug}.md`，落到你配置的输出目录。

### 配置

配置文件在 `~/.config/podcast-transcriber/config.json`：

```json
{
  "output_dir": "/Users/you/Documents/Podcasts"
}
```

修改：直接编辑文件，或运行 `transcribe.py --set-output-dir <新路径>`，或删掉文件让 agent 重新询问。

### 性能参考

- 90 分钟中文播客，M2 Pro：约 15-20 分钟转录完
- 下载 + ffmpeg 转换：约 30 秒-2 分钟（取决于音频大小和网速）
- 首次运行：额外下载模型 ~1.5GB（一次性）

### 已知现象：末尾幻觉（whisper 模型本身的局限）

播客的片尾音乐 / 静音段，whisper 有时会**自我重复**或**生成训练数据里的常见短语**（典型例子："优优独播剧场——YoYo Television Series Exclusive"、反复重复同一个词等）。这是 OpenAI Whisper 系列模型的已知问题，所有基于它的工具都会有，**不是本 skill 的 bug**。

**识别方式**：通常在转录文件**最末尾几行**，明显与节目内容无关。

**手动清理**：直接打开生成的 md，删掉末尾那几行杂音即可，正文不会被污染。

**后续计划**：可能会加一个简单的后处理过滤（连续重复检测 + 已知幻觉短语黑名单）。欢迎提 issue/PR。

### 故障排查

| 问题 | 解决 |
|---|---|
| Apple Podcasts URL 解析失败 | 用 `--audio-url <直链>` 兜底 |
| 转录质量差 | 检查 `--language` 是否正确（`zh` / `en`） |
| 内存不足 | 编辑 `scripts/transcribe.py` 把 `MODEL` 改为 `mlx-community/whisper-medium-mlx` |
| ffmpeg 找不到 | `brew install ffmpeg`（macOS）/ `apt install ffmpeg`（Linux） |
| 想换输出目录 | `transcribe.py --set-output-dir <新路径>`，或编辑 `~/.config/podcast-transcriber/config.json` |

### 它不做什么

- ❌ 不上传任何数据到云端，全本地
- ❌ 不分说话人（speaker diarization）— 想要的话可以接 `pyannote-audio`
- ❌ 不做摘要 / 提炼 — 那是 agent 拿到 Markdown 之后该干的活
- ❌ 不实时转录 — 离线批量

---

## English

A **skill for AI agents**, also usable as a **plain CLI**.

Drop in an Apple Podcasts link (or local audio), get a Markdown file with frontmatter and 5-minute timestamp anchors. Drop it straight into any Obsidian / Logseq / notes vault.

### What it does

- ✅ Resolves Apple Podcasts URLs → finds the audio automatically
- ✅ Local audio files (`.mp3` / `.m4a` / `.wav` / `.aac` / `.flac`)
- ✅ Direct audio URLs
- ✅ Local transcription via `mlx-whisper` (Apple Silicon optimized, free)
- ✅ Chinese / English (`--language zh|en`)
- ✅ Obsidian-style Markdown output: YAML frontmatter + 5-minute timestamp anchors

### Requirements

- **macOS Apple Silicon** (M1/M2/M3/M4) — best speed via mlx-whisper on Apple GPU
- Also works on Intel Mac / Linux but falls back to CPU (much slower)
- Python 3.10+ and ffmpeg

### Install

#### Option A: let your AI agent install it

Send this to Claude Code / Codex / Cursor / any agent that can run shell:

> Install this skill: https://github.com/GEntropy/podcast-transcriber
>
> 1. `git clone` to `~/.claude/skills/podcast-transcriber` (Claude Code) or wherever fits
> 2. `pip3 install -r <path>/requirements.txt`
> 3. Confirm ffmpeg is installed (`which ffmpeg`, else `brew install ffmpeg`)
> 4. Confirm when done

After install, just say *"transcribe this podcast: [Apple Podcasts URL]"*. The skill will ask you on first use where to save the markdown files.

#### Option B: manual install

```bash
git clone https://github.com/GEntropy/podcast-transcriber.git ~/.claude/skills/podcast-transcriber
pip3 install -r ~/.claude/skills/podcast-transcriber/requirements.txt
brew install ffmpeg   # or: apt install ffmpeg

python3 ~/.claude/skills/podcast-transcriber/scripts/transcribe.py \
  --set-output-dir ~/Documents/Podcasts
```

### Usage

```bash
TRANSCRIBE=~/.claude/skills/podcast-transcriber/scripts/transcribe.py

# Chinese podcast (default)
python3 $TRANSCRIBE 'https://podcasts.apple.com/...'

# English podcast
python3 $TRANSCRIBE 'https://podcasts.apple.com/...' --language en

# Local audio
python3 $TRANSCRIBE ./episode.mp3

# Direct audio URL fallback
python3 $TRANSCRIBE 'placeholder' --audio-url 'https://example.com/episode.mp3'

# One-off output directory
python3 $TRANSCRIBE ./episode.mp3 --output-dir ~/Notes/Inbox

# Inspect current config
python3 $TRANSCRIBE --show-config
```

First run downloads the Whisper model (~1.5GB, cached afterwards).

### Configuration

Config file: `~/.config/podcast-transcriber/config.json`

```json
{
  "output_dir": "/Users/you/Documents/Podcasts"
}
```

To change: edit the file, or run `transcribe.py --set-output-dir <new-path>`, or delete the file and let the agent ask again.

### Performance

- 90-minute Chinese podcast on M2 Pro: ~15-20 minutes
- Download + ffmpeg: ~30s-2min depending on size and network
- First run: extra ~1.5GB model download (one-time)

### Known issue: end-of-file hallucinations (Whisper limitation)

During podcast outros (music / silence), Whisper sometimes **repeats itself** or **emits common phrases from its training data** (typical examples: a Chinese pirate-streaming watermark "优优独播剧场——YoYo Television Series Exclusive", or one word repeating dozens of times). This is a known issue with all OpenAI Whisper models — **not a bug in this tool**.

**Spotting it**: usually the **last few lines** of the transcript, obviously unrelated to the episode content.

**Manual cleanup**: open the generated `.md`, delete the trailing nonsense lines. The body of the transcript is not affected.

**Planned**: a simple post-process filter (consecutive-repeat detection + known-hallucination phrase blocklist). Issues / PRs welcome.

### What it doesn't do

- ❌ No cloud uploads — fully local
- ❌ No speaker diarization (use `pyannote-audio` if you need it)
- ❌ No summarization — that's what your agent does after with the Markdown
- ❌ No real-time transcription — offline batch only

---

## License

MIT — see [LICENSE](LICENSE).

## Credits

Built on [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) by Apple.
