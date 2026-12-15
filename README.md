# agent-manga-tools

[manga-pen](.agents/skills/manga-pen/SKILL.md) 是一套用代码控制 MyPaint 原生笔刷的漫画绘制技能。它从结构草稿开始，用程序模拟笔压、倾角与行笔节奏，支持黑白线稿、分层原稿、逐笔回放和逐帧动画制作。

## 在 Codex 中使用

用 Codex 打开仓库，在对话中调用 `$manga-pen`。例如可以这样开始一张新稿。

> 用 $manga-pen 从空白画布画一只握着铅笔的手。先画掌块、指节和笔杆，检查指腹接触点。只交付 2B 草稿，辅助线单独分层。

要在其他项目中使用，可将整个 [manga-pen 目录](.agents/skills/manga-pen/)复制到个人技能目录 `~/.codex/skills/`。已有同名技能时先核对版本。

## 在 macOS 上试运行

支持 Apple Silicon 和 Intel 两种库路径。安装 [Homebrew](https://brew.sh/) 后，在仓库根目录的终端运行以下命令。它会使用 [libmypaint](https://formulae.brew.sh/formula/libmypaint) 的原生画笔，无需安装 Krita。

```sh
brew install libmypaint uv
pen="$PWD/.agents/skills/manga-pen"
demo="$(mktemp -d)"
sed -n '/^~~~json$/,/^~~~$/p' "$pen/references/engine.md" | sed '1d;$d' > "$demo/score.json"
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" "$demo/score.json" "$demo/out" --events
open "$demo/out"
```

若未自动找到库，先运行 `export MANGA_PEN_LIB="$(brew --prefix libmypaint)/lib/libmypaint.dylib"`，再重新运行渲染命令。若提示架构不兼容，用以下命令核对 Python 和动态库的架构。Apple Silicon 上通过 Rosetta 运行的 x86_64 Python 需要 x86_64 库。

```sh
uv run --no-project --python 3.12 python -c 'import platform; print(platform.machine())'
file -L "$(brew --prefix libmypaint)/lib/libmypaint.dylib"
```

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

## 输出与验证

两个平台均输出预览图、高清 PNG、可在 Krita 编辑的 ORA、笔画源和采样事件。每次渲染请使用新目录或空目录。

需要作画过程视频时，在渲染命令的 `python -B` 前增加 `--with imageio-ffmpeg`，末尾加 `--video`。macOS 优先使用苹方简体，Windows 默认使用微软雅黑。也可设置 `MANGA_PEN_FONT` 和 `MANGA_PEN_FONT_BOLD`，分别指向支持中文的常规和粗体字体文件。

安装上述原生依赖后，在仓库根目录运行下列命令，可测试动态库查找、9 支笔刷、分层稿合成和回放视频解码。

```sh
uv run --no-project --python 3.12 --with numpy --with pillow --with imageio-ffmpeg python -B -m unittest discover -s tests -v
```

## 绘制指南

- [构图、五官、手部与衣褶](.agents/skills/manga-pen/references/drawing.md) · [眼型与视线](.agents/skills/manga-pen/references/eye-shape.md)
- [对照指定原稿重绘](.agents/skills/manga-pen/references/underlay.md) · [原画、过渡姿势与中间画](.agents/skills/manga-pen/references/inbetweening.md)
- [笔画格式、笔刷选择与回放](.agents/skills/manga-pen/references/engine.md)

仓库包含 6 支基础笔刷和 3 支针管笔预设。2B 铅笔来自 David Revoy 的 Brushkit，原始预设内保留出处与 CC0 声明。
