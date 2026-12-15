# agent-manga-tools

[manga-pen](.agents/skills/manga-pen/SKILL.md) 是一套用代码控制 MyPaint 原生笔刷的漫画绘制技能。它从结构草稿开始，用程序模拟笔压、倾角与行笔节奏，支持黑白线稿、分层原稿、逐笔回放和逐帧动画制作。

## 在 Codex 中搭配 GPT-6.3 Astra 使用

用 Codex 打开仓库。如果模型列表中有 **GPT-6.3 Astra**，选中它后在对话里调用 `$manga-pen`。使用 Codex CLI 时，也可以在仓库根目录运行以下命令。

```sh
codex -m gpt-6.3-astra
```

建议让模型分阶段绘制。先写一组笔画，运行本地渲染器，再查看预览，按画面修正比例、遮挡和线条轻重。比如要检查一个握笔动作，可以这样说。

> 用 $manga-pen 从空白画布画一只握着铅笔的手。先画掌块、指节和笔杆，渲染后检查拇指和食指有没有压住笔杆。修正接触点后再画指甲。只交付 2B 草稿，辅助线单独分层。

模型负责规划笔路、写代码和观察返修。实际落笔由本地 MyPaint 引擎完成。技能没有绑定模型版本，已有的 `score.json` 可在安装好依赖后直接渲染，无需启动 Codex 或配置 OpenAI API 密钥。模型可用性见 [Codex 模型说明](https://developers.openai.com/codex/models)和 [GPT-6.3 Astra 指南](https://developers.openai.com/zh-Hans/api/docs/guides/latest-model)。

要在其他项目中使用，可将整个 [manga-pen 目录](.agents/skills/manga-pen/)复制到个人技能目录 `~/.codex/skills/`。已有同名技能时先核对版本。

## 逐笔绘制过程

两段 GIF 用原稿的笔画数据和 MyPaint 笔刷分段加速回放。蓝色 2B 草稿在落墨前淡出一部分，收笔后完全隐藏。压力、倾角和时序由程序模拟。点击动图可查看 2460 × 990 的高清成稿。

### 风起 · 双眼特写

[![《风起》绘制过程，从蓝色眼轴和眼球结构到睫根、虹膜与发丝](examples/gaze/process.gif)](examples/gaze/drawing.png)

先单看上下睑，再用两侧眼白定视线。缩图后收短虹膜下缘的排线，最后用白色丸笔从黑发里挑出几缕反光。[查看笔画源](examples/gaze/score.json)

### 线上的燕子 · 远近与留白

[![《线上的燕子》绘制过程，从身体体块和抓握支点到翅膀铺黑与远景](examples/wire/process.gif)](examples/wire/drawing.png)

先定两爪抓住电线的位置。翅膀顺着羽毛走向铺黑，靠几道白缝分开飞羽。远处的云线减细，留出天空。[查看笔画源](examples/wire/score.json)

安装下方对应平台的依赖后，在仓库根目录运行以下命令，即可重新生成两段 GIF。脚本在编码前逐像素核对清稿与原图，并检查 GIF 解码后的末帧。

```sh
uv run --no-project --python 3.12 --with numpy --with pillow python -B examples/replay.py
```

下方平台示例导出第一张的静态画稿和笔画事件。把 `examples/gaze/score.json` 换成 `examples/wire/score.json` 即可复现第二张。在 Krita 打开输出的 `drawing.ora`，可以单独显示隐藏的蓝色铅笔层。

## 在 macOS 上试运行

支持 Apple Silicon 和 Intel 两种库路径。安装 [Homebrew](https://brew.sh/) 后，在仓库根目录的终端运行以下命令。它会使用 [libmypaint](https://formulae.brew.sh/formula/libmypaint) 的原生画笔，无需安装 Krita。

```sh
brew install libmypaint uv
pen="$PWD/.agents/skills/manga-pen"
demo="$(mktemp -d)"
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" examples/gaze/score.json "$demo/out" --events
open "$demo/out"
```

若未自动找到库，先运行 `export MANGA_PEN_LIB="$(brew --prefix libmypaint)/lib/libmypaint.dylib"`，再重新运行渲染命令。若提示架构不兼容，用以下命令核对 Python 和动态库的架构。Apple Silicon 上通过 Rosetta 运行的 x86_64 Python 需要 x86_64 库。

```sh
uv run --no-project --python 3.12 python -c 'import platform; print(platform.machine())'
file -L "$(brew --prefix libmypaint)/lib/libmypaint.dylib"
```

## 在 Windows 上试运行

渲染需要 Python 3.12、NumPy、Pillow 和 Krita 附带的 `libmypaint.dll`。下方示例用 [uv](https://docs.astral.sh/uv/) 提供 Python 环境。若脚本找不到 Krita，可将环境变量 `MANGA_PEN_DLL` 设为该 DLL 的完整路径。

在仓库根目录打开 PowerShell，运行以下命令，在临时目录生成独立的测试稿。

```powershell
$pen = Resolve-Path '.agents/skills/manga-pen'
$demo = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("manga-pen-" + [guid]::NewGuid()))
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" examples/gaze/score.json "$demo/out" --events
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
