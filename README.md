# agent-manga-tools

[manga-pen](.agents/skills/manga-pen/SKILL.md) 是一套用代码控制 MyPaint 原生笔刷的漫画绘制技能。它从结构草稿开始，用程序模拟笔压、倾角与行笔节奏，支持黑白线稿、分层原稿、逐笔回放和逐帧动画制作。

## 在 Codex 中使用

用 Codex 打开仓库，在对话里调用 `$manga-pen`。建议使用 **GPT-6.3 Astra**，也可以选择其他支持该技能的模型。

人物造型默认先看**纯线稿和底稿叠图**。例如画头像时，先核对颅顶、发际线和耳根，再看头发是否贴合头型。确认造型后从[保存的版本](.agents/skills/manga-pen/references/engine.md#保存造型稿)继续画，细节另开层，原底稿保留。也可以指定只画铅笔稿或一次完成成稿。

抓握、提拉、托举或倚靠时，技能会按[物体交互造型流程](.agents/skills/manga-pen/references/interaction.md)分层画出身体和物体，放大检查接触与遮挡，再缩小看整体受力。比如要检查一个握笔动作，可以这样说。

> 用 $manga-pen 从空白画布画一只握着铅笔的手。先画掌块、指节和笔杆，渲染后检查拇指和食指有没有压住笔杆。修正接触点后再画指甲。只交付 2B 草稿，辅助线单独分层。

模型负责规划笔路、写代码和观察返修。实际落笔由本地 MyPaint 引擎完成。安装好依赖后，可直接渲染已有的 `score.json`，无需启动 Codex 或配置 OpenAI API 密钥。

要在其他项目中使用，可将整个 [manga-pen 目录](.agents/skills/manga-pen/)复制到个人技能目录 `~/.codex/skills/`。已有同名技能时先核对版本。

## 黑白人物造型 · 片刻

[![从坐姿骨架、胸腔和骨盆到握杯、撑手与衣褶的绘制过程](examples/pause/process.gif)](examples/pause/drawing.png)

[逐步动作记录](examples/pause/actions.jsonl) · [高清成稿](examples/pause/drawing.png) · [终稿笔画源](examples/pause/score.json)

全身练习先定比例、支点、胸腔与骨盆的朝向，再画四肢和衣物。头像单独推敲头部转面、眼窝和下颌。新稿用灰色铅笔起形，清稿只用黑墨和纸白。已有案例保留原来的辅助线颜色。

这张练习里，手掌撑在凳面上，另一只手握着杯子。画到后期仍可以回到原图层改掉穿过手掌的凳面线。镜像、选层和局部检查只用于作画，回放里保留实际修改。

[人体比例、透视与受力](.agents/skills/manga-pen/references/figure.md) · [检查和局部返修](.agents/skills/manga-pen/references/engine.md#检查和局部返修)

## 绘制过程 · 扑蝶

[![从空白画布起稿，画一只伸爪扑蝶的小猫](examples/pounce/process.gif)](examples/pounce/drawing.png)

[逐步动作记录](examples/pounce/actions.jsonl) · [高清成稿](examples/pounce/drawing.png) · [终稿笔画源](examples/pounce/score.json)

从第一笔开始记录。试线、撤笔、重画和草稿层的开关按发生顺序在同一张画布上回放。笔压、倾角和速度由程序模拟，停顿按观看节奏调整。

安装下方对应平台的依赖后，在仓库根目录运行以下命令，就能从动作记录重新生成 GIF、PNG 和终稿笔画源。要重放上面的坐姿练习，把命令中的 `pounce` 换成 `pause`。输出目录请用新目录或空目录。

```sh
uv run --no-project --python 3.12 --with numpy --with pillow python -B .agents/skills/manga-pen/scripts/pen_log.py examples/pounce/actions.jsonl ./pounce-replay
```

[给自己的画记录每一步](.agents/skills/manga-pen/references/engine.md#从第一笔记录动作)

## 全身动态练习

| 男性 · 短跑起步 | 女性 · 腾空扣球 |
| :---: | :---: |
| [![短跑起步绘制过程](examples/sprint/process.gif)](examples/sprint/drawing.png) | [![腾空扣球绘制过程](examples/spike/process.gif)](examples/spike/drawing.png) |
| [动作记录](examples/sprint/actions.jsonl) · [终稿笔画](examples/sprint/score.json) | [动作记录](examples/spike/actions.jsonl) · [终稿笔画](examples/spike/score.json) |

点击动图查看高清线稿。要重新生成绘制过程，把上方命令里的 `pounce` 换成 `sprint` 或 `spike`。

## 手部练习

| 张掌 | 握拳 | 握笔 |
| :---: | :---: | :---: |
| [![张掌绘制过程](examples/palm/process.gif)](examples/palm/drawing.png) | [![握拳绘制过程](examples/fist/process.gif)](examples/fist/drawing.png) | [![握笔绘制过程](examples/writing/process.gif)](examples/writing/drawing.png) |
| [动作记录](examples/palm/actions.jsonl) · [终稿笔画](examples/palm/score.json) | [动作记录](examples/fist/actions.jsonl) · [终稿笔画](examples/fist/score.json) | [动作记录](examples/writing/actions.jsonl) · [终稿笔画](examples/writing/score.json) |

点击动图查看高清线稿。要重放其中一张，把上方命令里的 `pounce` 换成 `palm`、`fist` 或 `writing`。

## 在 macOS 上试运行

支持 Apple Silicon 和 Intel 两种库路径。安装 [Homebrew](https://brew.sh/) 后，在仓库根目录的终端运行以下命令。它会使用 [libmypaint](https://formulae.brew.sh/formula/libmypaint) 的原生画笔，无需安装 Krita。

```sh
brew install libmypaint uv
pen="$PWD/.agents/skills/manga-pen"
demo="$(mktemp -d)"
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" examples/pounce/score.json "$demo/out" --events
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
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" examples/pounce/score.json "$demo/out" --events
Get-ChildItem -LiteralPath "$demo/out"
```

## 输出与验证

两个平台均输出预览图、高清 PNG、可在 Krita 编辑的 ORA、笔画源和采样事件。每次渲染请使用新目录或空目录。

只需要终稿的逐层演示视频时，在渲染命令的 `python -B` 前增加 `--with imageio-ffmpeg`，末尾加 `--video`。macOS 优先使用苹方简体，Windows 默认使用微软雅黑。也可设置 `MANGA_PEN_FONT` 和 `MANGA_PEN_FONT_BOLD`，分别指向支持中文的常规和粗体字体文件。

安装上述原生依赖后，在仓库根目录运行下列命令，可测试动态库查找、9 支笔刷、分层稿合成和回放视频解码。

```sh
uv run --no-project --python 3.12 --with numpy --with pillow --with imageio-ffmpeg python -B -m unittest discover -s tests -v
```

## 绘制指南

- [构图、五官、手部与衣褶](.agents/skills/manga-pen/references/drawing.md) · [眼型与视线](.agents/skills/manga-pen/references/eye-shape.md)
- [对照指定原稿重绘](.agents/skills/manga-pen/references/underlay.md) · [原画、过渡姿势与中间画](.agents/skills/manga-pen/references/inbetweening.md)
- [笔画格式、笔刷选择与回放](.agents/skills/manga-pen/references/engine.md)

仓库包含 6 支基础笔刷和 3 支针管笔预设。2B 铅笔来自 David Revoy 的 Brushkit，原始预设内保留出处与 CC0 声明。
