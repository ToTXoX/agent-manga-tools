# agent-manga-tools

[manga-pen](.agents/skills/manga-pen/SKILL.md) 是一套用代码控制 MyPaint 原生笔刷的漫画绘制技能。它从结构草稿开始，用程序模拟笔压、倾角与行笔节奏，支持黑白线稿、分层原稿、逐笔回放和逐帧动画制作。

## 在 Codex 中使用

用 Codex 打开仓库，在对话中调用 `$manga-pen`。例如可以这样开始一张新稿。

> 用 $manga-pen 从空白画布画一只握着铅笔的手。先画掌块、指节和笔杆，检查指腹接触点。只交付 2B 草稿，辅助线单独分层。

要在其他项目中使用，可将整个 [manga-pen 目录](.agents/skills/manga-pen/)复制到个人技能目录 `~/.codex/skills/`。已有同名技能时先核对版本。

## 在 Windows 上试运行

渲染需要 Python 3.12、NumPy、Pillow 和 Krita 附带的 `libmypaint.dll`。下方示例用 [uv](https://docs.astral.sh/uv/) 提供 Python 环境。若脚本找不到 Krita，可将环境变量 `MANGA_PEN_DLL` 设为该 DLL 的完整路径。

在仓库根目录打开 PowerShell，运行以下命令。它从技能文档中读取示例笔画，在临时目录生成一次独立的测试稿。

```powershell
$pen = Resolve-Path '.agents/skills/manga-pen'
$demo = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("manga-pen-" + [guid]::NewGuid()))
$doc = Get-Content -LiteralPath "$pen/references/engine.md" -Encoding UTF8 -Raw
($doc -split '~~~json', 2)[1].Split('~')[0].Trim() | Set-Content -LiteralPath "$demo/score.json" -Encoding UTF8
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" "$demo/score.json" "$demo/out" --events
Get-ChildItem -LiteralPath "$demo/out"
```

输出包括预览图、高清 PNG、可在 Krita 编辑的 ORA、笔画源和采样事件。需要作画过程视频时，在 `python` 前增加 `--with imageio-ffmpeg`，在命令末尾加 `--video`，并确保系统已安装微软雅黑。每次渲染请使用新目录或空目录。

## 绘制指南

- [构图、五官、手部与衣褶](.agents/skills/manga-pen/references/drawing.md) · [眼型与视线](.agents/skills/manga-pen/references/eye-shape.md)
- [对照指定原稿重绘](.agents/skills/manga-pen/references/underlay.md) · [原画、过渡姿势与中间画](.agents/skills/manga-pen/references/inbetweening.md)
- [笔画格式、笔刷选择与回放](.agents/skills/manga-pen/references/engine.md)

仓库包含 6 支基础笔刷和 3 支针管笔预设。2B 铅笔来自 David Revoy 的 Brushkit，原始预设内保留出处与 CC0 声明。
