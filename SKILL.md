---
name: podcast-transcriber
description: >
  将中文/英文播客转录为 Obsidian 友好的 Markdown 文件。支持 Apple Podcasts 链接、本地音频文件、直链音频。
  使用 mlx-whisper 本地转录（Apple Silicon 优化），输出带时间戳分段的 markdown 与 frontmatter，
  适合直接放入任何 Obsidian/笔记仓库。首次使用会询问保存路径并记住。
triggers:
  - "播客转录"
  - "transcribe podcast"
  - "podcast 转 md"
  - 用户发送了 Apple Podcasts 链接 (podcasts.apple.com)
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - AskUserQuestion
---

# podcast-transcriber — 播客转录为 Markdown

将播客转录为 Obsidian/Logseq/任何 Markdown 笔记系统都能直接使用的文件，带 frontmatter 元数据和每 5 分钟一个时间戳锚点。

## 本 Skill 的工作流

### Step 0：环境检查（仅首次）

如果是首次运行，先检查依赖：

```bash
python3 -c "import mlx_whisper, feedparser, requests" 2>&1
which ffmpeg
```

任一缺失则提示用户安装：

```bash
pip3 install -r <SKILL_DIR>/requirements.txt
brew install ffmpeg   # macOS
```

`<SKILL_DIR>` 是本 SKILL.md 所在目录。

### Step 1：确认输出路径（仅首次）

读取配置：

```bash
cat ~/.config/podcast-transcriber/config.json 2>/dev/null
```

**如果文件不存在或没有 `output_dir` 字段**：使用 `AskUserQuestion` 询问用户希望把转录的 Markdown 保存到哪里。给出 3-4 个常见选项，例如：

- `~/Documents/Podcasts`（系统文档目录，通用）
- `~/Obsidian/Inbox` 或类似 Obsidian vault 路径（如果用户用 Obsidian）
- `~/Notes/podcasts`
- 让用户自定义

询问完后，写入配置文件（如目录不存在则创建，输出目录也提前 mkdir -p）：

```json
{
  "output_dir": "<用户选择的绝对路径>"
}
```

之后所有转录结果都写到这个目录，不再询问。

### Step 2：识别输入

| 输入类型 | 处理 |
|---|---|
| Apple Podcasts URL（`podcasts.apple.com/...`） | 自动解析 → 下载 → 转录 |
| 本地音频路径（`.mp3`/`.m4a`/`.wav`/`.aac`/`.flac`） | 直接转录 |
| 直链音频 URL + `--audio-url` 参数 | 跳过解析，直接下载 → 转录 |

### Step 3：执行转录

```bash
python3 <SKILL_DIR>/scripts/transcribe.py "<input>" [--language zh|en]
```

可选参数：

- `--language zh`（默认）/ `--language en`
- `--audio-url <direct_url>`：跳过 Apple Podcasts 解析
- `--output <path>`：本次单独指定输出文件路径（覆盖配置）
- `--output-dir <dir>`：本次单独指定输出目录（覆盖配置）

脚本会：

1. 解析 Apple Podcasts URL（如适用）→ 拿到音频地址 + 元数据
2. 流式下载音频，进度显示
3. ffmpeg 转 16kHz mono WAV
4. mlx-whisper（large-v3-turbo 模型）本地转录
5. 输出带 frontmatter + 5 分钟时间戳锚点的 Markdown 到配置的输出目录

**耗时参考**：90 分钟音频约 15-20 分钟（Apple Silicon）。运行时打印进度。

### Step 4：确认输出

转录完成后：

1. 读取生成的 Markdown 文件
2. 向用户展示：标题、节目名、时长、前几段内容预览、文件路径
3. 提示用户可以在 Obsidian/笔记系统中查看

## 输出 Markdown 格式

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

第一段内容...

**[00:05:00]**

第五分钟内容...
```

## 故障处理

| 问题 | 解决 |
|---|---|
| Apple Podcasts URL 解析失败 | 用 `--audio-url` 提供直链 |
| 转录质量差 | 检查 `--language` 参数是否正确 |
| 内存不足 | 编辑 `scripts/transcribe.py` 把 `MODEL` 改为 `mlx-community/whisper-medium-mlx` |
| ffmpeg 未安装 | `brew install ffmpeg` (macOS) / `apt install ffmpeg` (Linux) |
| 想换输出目录 | 编辑 `~/.config/podcast-transcriber/config.json` 中的 `output_dir` |

## 修改输出目录

直接编辑配置文件即可：

```bash
$EDITOR ~/.config/podcast-transcriber/config.json
```

或删除配置文件，下次运行会重新询问。
