# 代码运笔和逐笔回放

## 在 macOS 和 Windows 运行

从当前技能的 scripts 目录加载工具。示例用个人技能库默认路径，仓库内的技能位于 .agents/skills/manga-pen。按实际加载位置调整路径，在本次作品目录运行。新画先设置下方路径，接着按[从第一笔记录动作](#从第一笔记录动作)起稿。已有 score.json 时可直接运行 render.py。需要 Python 3.12、NumPy、Pillow 和原生 libmypaint。逐层 MP4 演示另用 imageio-ffmpeg 和中文字体。

### macOS

使用 Homebrew 安装原生库和 uv。脚本按 Python 的架构优先查找 Apple Silicon 或 Intel 的 Homebrew 安装，也检查 HOMEBREW_PREFIX 和 Krita.app 的 Contents/Frameworks。使用 Homebrew 的 libmypaint 时无需安装 Krita。

~~~sh
brew install libmypaint uv
pen="$HOME/.codex/skills/manga-pen"
export PYTHONPATH="$pen/scripts${PYTHONPATH:+:$PYTHONPATH}"
~~~

找不到库时，设置 `export MANGA_PEN_LIB="$(brew --prefix libmypaint)/lib/libmypaint.dylib"`。若报架构不兼容，检查 Python 和动态库是否同为 arm64 或同为 x86_64。运行时以 Python 进程架构为准。

### Windows

~~~powershell
$pen = Join-Path $HOME '.codex/skills/manga-pen'
$env:PYTHONPATH = "$pen/scripts;$env:PYTHONPATH"
~~~

实测 Windows x64 与 Krita 5.3.5。自动查找本机个人 Programs 和 Program Files 下的 Krita。兼容原有环境变量 MANGA_PEN_DLL，值为同架构 libmypaint.dll 完整路径。两平台均优先使用 MANGA_PEN_LIB，手动指定时请确保路径有效。不要把其他渲染器输出误称 MyPaint 笔迹。

### 回放字体与笔刷

macOS 优先使用苹方简体，并尝试华文黑体等系统字体。Windows 默认使用微软雅黑。可将 MANGA_PEN_FONT 设为支持中文的字体文件路径，MANGA_PEN_FONT_BOLD 可另设粗体。只提供常规字体时两种字重共用该文件。自定义字体集合使用第一个字面。仅导出 PNG、ORA 和笔画数据时无需字体。

六支预设从 assets/brushes 读取，无需改用户笔刷库。五支墨笔是按用途配置的模拟笔尖。2B 来自 David Revoy 的 Brushkit，原始 .myb 文件含 CC0 声明和出处。

## 从第一笔记录动作

新画用 `PenLog`。把技能的 scripts 目录加入 Python 的模块搜索路径，在作品目录运行。每个动作执行时立即追加到 `actions.jsonl`。一条路径里的 `|` 会拆成独立笔画。开新画布时传尺寸，已有同名文件会拒绝覆盖。

~~~python
from pen_log import PenLog

book = PenLog("actions.jsonl", (360, 220))
book.layer("草稿", "P", w=3)
book.stroke("30 180 Q148 15 330 110")
book.drawing().save("draft.png")
~~~

打开预览，观察后续画。新进程用同一路径恢复，不再传尺寸。下面示范如何收回当前层最后一笔，重新落笔，再临时单看墨线。根据实际观察决定是否改线。

~~~python
from pen_log import PenLog

book = PenLog("actions.jsonl")
book.layer("墨线", "G", w=4)
book.stroke("30 180 Q148 15 330 110")
book.pause(600)
book.undo()
book.stroke("30 180 C92 86 180 36 298 92")
book.preview(only="墨线").save("ink.png")
~~~

只交付画稿时可用 `json.dumps(book.scene, ensure_ascii=False)` 将当前状态写入 UTF-8 的 score.json。按需运行以下命令导出分层稿和采样事件。

~~~sh
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/render.py" ./score.json ./draft-v1 --events
~~~

用前文的 `$pen` 路径执行以下命令。输出目录须为空或不存在。GIF 无需字体或 FFmpeg。

~~~sh
uv run --no-project --python 3.12 --with numpy --with pillow python -B "$pen/scripts/pen_log.py" ./actions.jsonl ./replay
~~~

- 保留 `actions.jsonl` 和输出的 `process.gif`、`drawing.png`、`score.json`。用终稿的 score.json 可继续导出 ORA。回放按笔画路径、压力参数、固定种子和笔刷重新生成采样，保留被撤销的笔画。播放有变速，`pause` 用毫秒。
- 各层用不同的名字。新层默认可见。每层至少留一笔再开下一层。要局部修整墨线，可以新建白笔层并实际画出覆盖笔迹。只记录通过此接口执行的动作，不监听外部软件。
- 如果只有旧版 `score.json`，可用 `render.py` 静态渲染。旧的 `--history` 只保存各版快照，`--video` 和 `--events` 只包含当次笔画源。它们都无法还原未记录的撤笔。

## 保存造型稿

画完大形，按实际层名指定结构层和轮廓层。两组都要有内容且互不重叠。只选造型所需的层。下面用前例的层名演示。

~~~python
book.save_shape("shape-01", guides=["草稿"], lines=["墨线"])
~~~

新目录内的 `line.png` 只显示轮廓，`structure.png` 同时显示底稿和轮廓。两张图保持原尺寸和图层顺序。选层不改原稿显隐，也不会往回放里添加动作。目录已存在时换新版本名。

同目录的 `actions.jsonl` 保存当时的全部图层和动作。续画时把该文件复制到新工作目录，用 `PenLog` 打开副本，保留原版。需要分层稿时从副本导出 `score.json`，交给 `render.py`。

## 检查和局部返修

用当前作品的 `PenLog` 临时选层。以下名称和坐标按当前画稿替换。打开生成的检查图再判断哪里需要重画。预览不改图层状态，不进入 GIF。

~~~python
book.preview(only=["动势", "胸腔", "骨盆"], limit=320).save("structure.png")
book.preview(hide=["头发", "排线"], mirror=True).save("mirror.png")
book.preview(box=(15, 20, 135, 160), limit=500).save("joint.png")
~~~

`only` 可单看已隐藏的层。省略它就从当前可见层中扣除 `hide`。裁切框按原画布逻辑坐标给左、上、右、下，先裁后镜像。`limit` 限制最长边的像素数。

确认问题出在早先图层时，可以定点改一笔。用 `book.scene["layers"]` 查看层名和该层的 `strokes`，从 0 数，原始路径的每个 `|` 都会另占一笔。

~~~python
book.replace("轮廓", 2, "34 62 Q59 49 82 51", w=2.8)
book.erase("轮廓", 4)
~~~

替换保留该笔未指定的设置。删除留下空位，后续编号与种子保持不变。可以向空位重新写入一笔。整层只剩一笔时用 `visible` 隐藏整层或直接换笔。`undo()` 仍只撤掉最新层的最后一笔。每次定点修改都写进动作记录，回放直接切换到修正结果。当前作画层保持不变。局部改动后复看遮挡、接点和最终尺寸。

## 设计笔画源

画人物时按主规范选择身体、头像或局部流程，边画边检查。结构辅助线、可见草稿、头发分别设层。造型阶段将相关 P 层设为 visible=true，渲染并打开当前画布检查，再写下一阶段。整理草稿时用 preview 临时选层。自写动画脚本也要能单看结构、无发脸型和整理后的草稿，不能只在整段写完后看抽帧。

在工作区建立一个 UTF-8 JSON 文件，也可以编写独立脚本生成它。以下只说明数据结构。新图按当前构思独立编写笔画。

~~~json
{
  "size":[360,220],"scale":3,"seed":11,
  "layers":[
    {"name":"体块","pen":"P","w":3.4,"strokes":[{"d":"26 168 Q161 27 332 83|80 117 L148 164"}]},
    {"name":"长弧","pen":"G","seconds":3,"note":"起笔轻，弧线中段加压，再向末端提笔。","focus":[170,97,215],
     "strokes":[{"d":"30 169 C111 92 206 45 330 83","w":4,"p":[0.1,0.42,0.68,0.54,0.08]}]},
    {"name":"收笔","pen":"M","strokes":[{"d":[[259,82],[286,79],[327,84]],"w":1.8,"kind":"flick"}]}
  ]
}
~~~

- size 是逻辑宽高，左上原点，向右和向下为正。scale 默认 3 倍，线宽和坐标同步放大，定稿在原始大画布二值化。seed 固定后可复现运笔变化。插入图层或笔画会影响其后笔迹的种子。严格做消融对照时先保留原事件，再逐项换预设或删线。
- layers 按作画顺序从底向上。每层一种 pen。P 是 2B，G 主轮廓，M 丸笔，S 镝笔，H 排线，B 铺黑。静态笔画源的 P 层默认灰色且隐藏，画草稿时设 visible 为 true。PenLog 新建的层默认可见，导出清稿时可在副本中隐藏辅助层。其他笔默认黑色，白笔层用 color="white" 留出高光。P 的 gain 默认 3，墨线的 threshold 默认 154。验收黑白清稿时检查高清 drawing.png 仅含黑白两色，缩略图和 GIF 可有抗锯齿灰阶。
- d 使用绝对坐标。开头是 x y，用 L 接折线，Q 后跟控制点、终点，C 后跟两个控制点、终点，最后可用 Z 闭合。竖线 | 表示提笔后另起一笔。也可直接给一串二维点。一条路径只落线，闭合不会填色，黑面用成组铺墨笔和边界收口。点状笔触给一个很短的非零位移。
- w 是基础直径，kind 选择 arc、slow、flick、shade 或 load。rough 是沿法向的低频偏移强度。三者可设在层或单笔。单笔 p 是至少两个 0 到 1 的压力值，沿弧长平滑插值。tempo 默认 1，较大时缩短笔刷采样间隔。tempo 在单笔设置，层的 seconds 只控制回放速度，和模拟速度分开。
- 每层 note 最好一句，中文不超过 34 字，name 不超过 10 字。可选 focus 为局部放大的中心 x、y 和可视宽度，窗口高为宽度的 0.3 倍。让焦点位于该层最重要的转折。若两处重点相隔较远，把笔画分成两层。
- 用新输出目录，先不带 --video 试画。输出 score.json、preview.png、drawing.png 和 drawing.ora。需要视频再传 --video，得到 1080p、30 fps 的无声 replay.mp4。--events 额外保存 events.json，顺序为 x、y、压力、倾角 x、倾角 y、采样间隔秒数。第一行的零压是移动到落笔点，不计入笔画时长。重绘用 score.json，事件文件适合对照和自定义播放器。

## 笔触与选笔

以宽 600 左右的逻辑画布为起点，试 G 笔 3 至 4、丸笔 1.4 至 2、排线 1.1 至 1.7、铅笔 2 至 4。笔宽按画面缩放和用途判断。铺墨用多条有明确走向的宽笔，避免无意糊住负形。

按希望纸上留下的痕迹选笔。下表针对本技能的 MyPaint 预设。基础笔径相同时，G 随压力变化的幅度大，镝笔较稳，丸笔居中。细线还要主动选小笔径。

| 想留下的痕迹 | 可先试 | 怎么走笔 |
| --- | --- | --- |
| 方向已定，边缘还在找 | 2B 铅笔 P | 轻压跨过小起伏，找到转向再压实一小段。修形时只重找偏掉的那段，保留走得顺的长势。 |
| 平缓延伸，轮廓要稳而轻 | 镝笔 S，arc | 如肩线，从颈根顺坡带到袖山，让直段接住弧段。想让远端隐去就提前卸力，仍太实可缩短或减小笔径。 |
| 局部需要鲜明的轻重差 | G 笔，arc 或 slow | 如上睑盖住眼球、袖口压住手腕。把压力峰放在压住的那一侧，过了转折即提。只需一小段重音时，可局部短复笔。 |
| 小而准的转折，或一端消失的细线 | 小笔径丸笔 M | 眼角、指尖相接处用短弧稳稳落准。褶尾或发梢可从根部向外用 flick 掠出，留出末端的纸白。 |
| 要组织成片的明暗 | 排线 H 或铺墨 B | 暗面仍透光时顺面用 shade，长短随面转。实黑用 load 顺形铺，边缘留出该透的缝。先确认暗面有助于读形。 |

**把草稿的提按转成墨线。** 2B 轻提时灰度会变浅，墨笔输出经过二值化。需要相似的消退感时，先让实线变细，再在仍能读出方向的地方停笔。用实际展示尺寸检查收尾，避免整条边缘碎成点。

**分清线形、压力和速度。** 走向由路径决定。默认 arc 的压力峰接近中段，若支点偏在一头，用 p 沿弧长安排重音。flick 会额外削弱尾压，短线消失时先试 arc。slow 放慢整笔，只想在局部停一下时可在那里提笔再接。rough 仅控制横向偏移，想要松弛先调长短、转向和提笔位置。对照时一次只换其中一项。

### 针管笔的提锋与两端加重

先判断一笔的两端各接什么。两端都压在形体交接处，可落笔稍重，中段放松，末端短按再离纸。只有一端受力、另一端消失在亮面时，从受力点向外提锋。同一束线中交替使用，按受力和遮挡分配。相邻帧沿用同一角色、同一部位的选择，避免按笔序轮换，避免每帧抽签。

| 用途 | 可先试的走法 |
| --- | --- |
| 上睑、指腹和下颌 | 两个接点之间试轻档两端加重。眼角、指缝末端和亮面轮廓用提锋。睫根有复笔时，主线提锋，较细的辅线轻压两端，防止叠出黑点。 |
| 肩线、袖口和褶皱 | 长轮廓适中提按，袖口受力弧、夹在两个支点间的布褶可试强档两端加重。自由褶尾扫出，短褶减压。 |
| 细长硬物、建筑与远景 | 用较匀的细线。按景深、材质和显示尺寸调整笔径，退远时可减细。缩图检查细线是否连续、平行边是否粘连、交点是否积墨。 |
| 头发 | 毛笔沿发流铺黑，针管笔提锋理发梢，保留发束之间的白隙。 |

针管笔通过 Python 单独调用，不能直接用作 score.json 的 pen 编号。配套的 `scripts/fineliner.py` 与 `assets/fineliners/` 用于 MyPaint 原生事件回放。对新画稿只调用通用笔法。先创建普通墨笔 Page，对每支笔使用前调用 `select(pg, style)`，然后以 `make_events` 生成事件。保持同一 Page 专用于本模块。匀线用 `even`，适中提按用 `soft`，加强提锋用 `accent`。两端加重时选 `accent`，在 `pg.segment(ev, width, True)` 前调用 `weight_ends(ev, 'light')` 或 `weight_ends(ev, 'strong')`。这两个模式仅改变模拟笔压与行笔时间，保留位置和倾角。不要在端点另画圆点。检查缩图和连播，端点积墨时先减小局部笔径，短线过碎时减少提按幅度。

## 输出核对

脚本会比对 ORA 可见层合成与 PNG，回放时检查可见层及编码前末帧。检查真实渲染结果，尤其是相交处、笔尖起落和缩图层级。用视频解码抽查首、中、尾帧及关键局部，确认字幕与对应笔画同步。编码前像素一致不代表有损压缩后逐像素相同。若遇到大画布回放慢，先缩小测试，再按定稿尺寸生成并复核。明确回放指定作品时使用该作品的事件流与蒙版。创作新图时只复用通用渲染逻辑，独立构建本图的笔画和遮挡。
