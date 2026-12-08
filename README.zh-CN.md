# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.6.0](https://img.shields.io/badge/version-0.6.0-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · **简体中文** · [繁體中文](README.zh-TW.md) · [更新日志](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md)

Piano Scribe 能把钢琴独奏转写成双行五线谱。输入 YouTube 链接或本地音频、视频、演奏 MIDI 文件，就能导出适合 A4 打印的 PDF、可编辑的 MusicXML，以及记录击键时刻、力度和踏板动作的演奏 MIDI。

![在本机运行的 Piano Scribe](docs/assets/gui-preview.png)

[观看从文件到 PDF 的演示](docs/assets/gui-demo.gif) · [下载项目 ZIP](https://github.com/CODe5753/piano-scribe/archive/refs/heads/main.zip)

## 在浏览器中生成乐谱

先按下方说明安装系统所需的工具，再解压 ZIP 并打开启动文件。首次启动需要联网下载转写所需的软件。

在 macOS 上双击 `Open Piano Scribe.command`，在 Windows 上双击 `Open Piano Scribe.cmd`。在 Linux 上，从解压后的目录运行 `sh "Open Piano Scribe.sh"`。

粘贴 YouTube 链接或选择录音文件。转写期间请保持启动窗口打开，完成后即可查看 PDF 或保存可编辑的 MusicXML。想先试一段短录音，可以选择解压目录中的 `docs/examples/promises-to-keep.mp3`。

示例曲目是巴赫《哥德堡变奏曲》第一变奏。Piano Scribe 根据 Kimiko Ishizaka 2012 年的录音，参照 Noctave 以 OpenGoldberg 为底本编订的乐谱，自动生成了这份三页的 PDF。示例采用 CC BY 4.0 许可。[查看示例乐谱](docs/examples/goldberg-variation-1.pdf) · [录音、谱本与署名](docs/examples/README.md)

想看看没有参考谱时的效果，可以听听 Kevin MacLeod 的《Promises to Keep》开头 40 秒，再对照程序仅凭这段录音生成的乐谱。[试听片段](docs/examples/promises-to-keep.mp3?raw=true) · [查看未经人工修改的乐谱](docs/examples/promises-to-keep.pdf) · [录音来源与复现步骤](docs/examples/README.md#promises-to-keep)

## 安装

命令行工具支持 Apple 芯片 Mac、Linux（x86-64、ARM64）和 Windows x64。这段巴赫录音的 YouTube 版本在 macOS 和 Debian 12 ARM64 上都生成了三页 PDF。Ubuntu 24.04 x86-64 和 Windows Server 2022 x64 已在原生环境中验证了从本地文件生成 PDF 的流程。[各平台测试](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

先按操作系统安装所需工具，再按下文步骤生成第一份乐谱。用 Git 获取项目代码，uv 配置 Python 3.11 环境，FFmpeg 解码音频。下载 YouTube 音频时还需要 Deno 运行 JavaScript。

**macOS · Apple 芯片**　用 Homebrew 安装命令行工具和 Cairo。[Homebrew](https://brew.sh/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux · Debian 或 Ubuntu，x86-64 或 ARM64**　以下命令会安装 FFmpeg 和排印曲名、署名所需的字体，并为当前用户安装 uv 和 Deno。[uv 安装指南](https://docs.astral.sh/uv/getting-started/installation/) · [Deno 安装指南](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows · x64**　在 PowerShell 中运行以下命令，然后重新打开终端，让新的 PATH 生效。曲名含有中、韩文时，请安装相应的系统字体，例如中文用微软雅黑，韩文用 Malgun Gothic。

```powershell
winget install -e --id Git.Git
winget install -e --id astral-sh.uv
winget install -e --id Gyan.FFmpeg
winget install -e --id DenoLand.Deno
```

### 生成第一份乐谱

```sh
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
```

下载第一变奏的 FLAC 文件，以 `goldberg-variation-1.flac` 为名保存到刚克隆的目录中。演奏者 Kimiko Ishizaka 已将这份录音贡献给公有领域。[下载 FLAC](https://archive.org/download/OpenGoldbergVariations/Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2002%20Variatio%201%20a%201%20Clav..flac) · [在 YouTube 试听](https://youtu.be/T7J_MHLgRt4) · [录音项目](https://opengoldbergvariations.org/)

```sh
uv run --frozen piano-scribe 'goldberg-variation-1.flac'
```

要转写 YouTube 视频，请将 `YOUTUBE_URL` 换成视频链接。下载前请确认平台条款和权利人的使用条件允许下载音频并按你的用途使用。[YouTube 服务条款](https://www.youtube.com/static?template=terms&hl=zh-CN)

```sh
uv run --frozen piano-scribe 'YOUTUBE_URL'
```

转换完成后，终端会显示 PDF 的路径。默认保存位置是系统“音乐”文件夹下的 `Piano Scribe/<title>/`。用 `-o` 可另选输出目录，加上 `--open` 可自动打开 PDF。同一标题再次转换时，新的输出文件夹会自动编号。Mac 用户也可以在访达中双击 **Piano Scribe.command** 启动程序。

音频分析在本机完成。首次使用 DuET 时需要下载约 428 MB 的模型权重，之后可从缓存读取。获取 YouTube 音频或尚未缓存的公开谱本也需要联网。

想离线确认安装是否成功，可以把项目附带的 MIDI 示例转成 PDF。示例只有四个音符，生成的乐谱应为一页。[离线测试步骤](docs/examples/README.md#four-note-installation-check)

## 常用转谱方式

```sh
# 从本地录音的 1:20 处开始，转写 30 秒。
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# 指定自己的参考谱，按谱面位置记下实际弹奏的音。
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# 根据已知拍号和固定速度（以四分音符为一拍），将保存的 MIDI 重新制谱。
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

遇到速度有伸缩（rubato）的演奏，先用默认设置。如果整段音符的时值都缩短为应有的一半，或都延长为两倍，可用保存的 MIDI 加上 `--beat-scale 2` 或 `--beat-scale 1/2` 重新制谱。运行 `uv run --frozen piano-scribe --help` 可查看全部选项。

## 输出文件

| 文件 | 内容 |
| --- | --- |
| `score.pdf` | 完整演奏的 A4 钢琴谱，采用大谱表，标有小节线和踏板记号。反复段落每一遍的变化都会保留。 |
| `score.musicxml` | 用乐谱编辑软件打开，可调整音高、节奏、声部、左右手分配和小节线。 |
| `performance.mid` | 记录按键和松键的时刻、击键力度与踏板动作。可用它尝试不同的记谱设置。 |
| `report.json` | 列出所选录音片段、参考谱本、转写方法、音符数、各阶段耗时，以及需要复核的段落。 |
| `practice.pdf`、`practice.musicxml` | 如果参考谱含有反复段落，而且每遍奏法有所不同，程序会另存一份较短的练习谱，每小节只取首次演奏的内容。 |

## 匹配谱本与录音

Transkun 识别演奏中的击键，Piano Scribe 按击键顺序在本机的谱库索引中查找匹配的版本。索引收录了 3,735 份谱本。确认匹配后，程序按谱本确定每个音记在哪一拍、时值多长、写在哪一行谱表上，同时保留演奏者加的装饰音和反复时的变化。遇到没有匹配谱本的作品（例如原创曲或改编曲），则由 DuET 根据演奏推断节拍、声部和谱表分配。两个声部共用同一个音时，一次击键也可能记成两个符头。[谱本来源与使用条款](licenses/Score-catalogue.md) · [程序如何处理反复与跳回记号](benchmarks/printed-returns.md)

| 用途 | 操作 |
| --- | --- |
| 使用自己的谱本 | 用 `--reference` 指定 MusicXML、MXL、Humdrum KERN 文件或整个文件夹。放在系统“音乐”文件夹下 `Piano Scribe References/` 中的谱本会自动参与匹配。 |
| 只按演奏记谱 | `--no-reference` 会同时关闭公开谱库和本地参考谱库。 |
| 比较同一次录音的不同发行版本 | `--timing-reference 'master.flac'` 会逐段比对波形，并在报告中记录可确认的时间差异，如开头延迟、随时间累积的偏移或局部剪辑。 |
| 用另一种模型从音频生成对照谱 | 加上 `--compare-rubato` 可得到 `rubato.pdf` 和 `rubato.musicxml`。首次使用时会额外下载约 816 MB 的模型权重。 |

## 校对乐谱

快速乐句可能会漏记音符。遇到连音符或速度伸缩明显的乐句，音符也可能落在错误的拍点上。对照录音核对这些小节，再在 `score.musicxml` 中调整音高、节奏或小节线。

演奏者可能会改变装饰音，或在反复时略改乐句。完整乐谱按实际演奏顺序展开，因此小节号有时与印刷版不同。基准测试分别考察击键识别是否准确、生成的乐谱与参考谱有多吻合。[评估方法与结果](benchmarks/README.md)

## 许可证与组件

Piano Scribe 的原创代码可供查阅，代码及配套文档均采用 **PolyForm Noncommercial 1.0.0** 许可证。根据条款，可以出于非商业目的使用、修改和再分发。许可证列明的机构无论经费来源如何，均可使用。用本程序提供收费制谱服务须另行获得授权。分享生成的乐谱前，请确认曲目及所用谱本的许可条件。[许可证全文](LICENSE) · [适用范围与第三方声明](licenses/Scope.md)

yt-dlp 获取音频，FFmpeg 解码，Transkun 识别击键，DuET 和 music21 负责记谱，再由 Verovio 排版。生成 PDF 时，macOS 使用 Cairo 和 Quartz，Linux 和 Windows 使用随附的 Typst 引擎。[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** 的代码采用 MIT 许可证。2.0.1 发行包附带模型权重，未为权重单列许可证。[MIT 声明](licenses/Transkun.txt) · [上游发行包](https://pypi.org/project/transkun/2.0.1/)
- **DuET** 的代码采用 MIT 许可证，模型权重采用 **CC BY-NC 4.0**。如需将权重用于商业用途，须另行取得许可。[代码许可证](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [模型许可证](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato** 是可选组件。使用 `--compare-rubato` 可从同一段音频生成一份对照谱。首次使用时，uv 会在独立环境中安装指定版本的上游命令行工具，并下载约 816 MB 的模型权重。代码和模型权重均采用 AGPL-3.0。默认安装不含 Rubato。[Rubato 发行版](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [分发许可范围](licenses/Scope.md)
- **谱本与标注**各有使用条款。源自 ASAP 的《水妖》（*Ondine*）节拍时间标注采用 CC BY-NC-SA 4.0。报告以及 MusicXML、PDF 的元数据均记录了参考谱本的署名。《哥德堡变奏曲》示例 PDF 和封面中的乐谱节选采用 CC BY 4.0 许可。[谱本许可声明](licenses/Score-catalogue.md) · [示例署名](docs/examples/README.md)

运行 `uv run --frozen pytest -q` 即可执行回归测试。
