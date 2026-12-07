# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.6.0](https://img.shields.io/badge/version-0.6.0-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · **简体中文** · [更新日志](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md)

把钢琴独奏转写成双谱表钢琴谱。粘贴 YouTube 链接，或打开本地音频、视频或演奏 MIDI 文件，即可生成可用 A4 纸打印的 PDF、可编辑的 MusicXML，以及记录击键、力度和踏板动作的演奏 MIDI。

这份三页的示例乐谱是巴赫《哥德堡变奏曲》的第一变奏。Piano Scribe 根据 Kimiko Ishizaka 于 2012 年录制的演奏自动生成，参考了 Noctave 基于 OpenGoldberg 制作的乐谱版本。示例 PDF 按 CC BY 4.0 许可发布。[查看示例 PDF](docs/examples/goldberg-variation-1.pdf) · [录音、乐谱版本及署名](docs/examples/README.md)

## 安装

命令行工具支持搭载 Apple 芯片的 Mac、Linux（x86-64 和 ARM64）以及 64 位 Windows（x64）。下面的 YouTube 示例在 macOS 和 Debian 12 ARM64 上都生成了三页 PDF。Ubuntu 24.04 x86-64 和 Windows Server 2022 x64 的原生环境测试覆盖本地文件输入和 PDF 输出。[各平台测试](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

先安装对应操作系统所需的工具，再运行后面的通用命令。Git 用于获取项目，uv 负责配置 Python 3.11 环境。FFmpeg 用于解码录音，Deno 用于运行下载 YouTube 视频所需的 JavaScript。

**macOS · Apple 芯片**　用 Homebrew 安装命令行工具和 Cairo。[Homebrew](https://brew.sh/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux · Debian 或 Ubuntu，x86-64 或 ARM64**　安装 FFmpeg 和乐谱标题、署名所需的字体。以下命令也会为当前用户安装 uv 和 Deno。[uv 安装指南](https://docs.astral.sh/uv/getting-started/installation/) · [Deno 安装指南](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows · x64**　在 PowerShell 中运行以下命令，然后重新打开终端，让 PATH 的更改生效。中文标题可以使用微软雅黑等中文系统字体，韩文标题可以使用 Malgun Gothic 等韩文字体。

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
uv run --frozen piano-scribe 'https://youtu.be/T7J_MHLgRt4'
```

也可以直接转写本地录音。将 `recital.wav` 换成实际文件路径。

```sh
uv run --frozen piano-scribe 'recital.wav'
```

转换完成后，终端会显示 PDF 路径。乐谱默认保存在“音乐”文件夹下的 `Piano Scribe/<title>/`。用 `-o` 可以指定其他上级文件夹，用 `--open` 可以在转换完成后打开 PDF。再次转换同名作品时，程序会创建带编号的新文件夹。在 macOS 上，也可以在访达中双击 **Piano Scribe.command**。音频分析在本机完成。首次用到 DuET 时，会下载并缓存约 428 MB 的模型权重。读取 YouTube 输入和获取尚未缓存的公开乐谱也需要联网。

要离线检查安装结果，可以把项目附带的四音 MIDI 文件转换为一页 PDF。[用四个音符检查安装](docs/examples/README.md#four-note-installation-check)

## 转写演奏

```sh
# 从本地录音的 1 分 20 秒处开始，转写 30 秒。
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# 参考自己的乐谱版本，确定实际演奏的音符在谱面上的位置。
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# 用已知的拍号和固定的四分音符速度，将保存的 MIDI 重新制谱。
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

对于带有自由速度（rubato）的演奏，建议先试用默认设置。如果记出的音符时值普遍只有预期的一半或达到预期的两倍，可以对保存的 MIDI 使用 `--beat-scale 2` 或 `--beat-scale 1/2` 重新制谱。运行 `uv run --frozen piano-scribe --help` 可查看全部选项。

## 输出文件

| 文件 | 内容 |
| --- | --- |
| `score.pdf` | 按实际演奏顺序排版的 A4 全谱，含双谱表、小节和踏板记号。反复段落每次演奏的差异也会保留。 |
| `score.musicxml` | 可编辑的乐谱，可用于修正音高、节奏、声部、左右手分配或小节线。 |
| `performance.mid` | 记录按键与松键的时刻、力度和踏板动作，可用于尝试不同的记谱设置。 |
| `report.json` | 记录输入片段、选用的乐谱版本、转写方法、音符数、各阶段耗时，以及建议复核的段落。 |
| `practice.pdf`、`practice.musicxml` | 如果匹配的乐谱中有反复段落，且演奏者在反复时有所变化，程序会另行生成一份较短的练习谱，每个小节只保留首次演奏的内容。 |

## 匹配乐谱版本与录音

Transkun 检测钢琴击键，Piano Scribe 在本机将击键序列与收录了 3,735 个乐谱版本的目录进行比对。确认匹配后，程序参考该版本确定音符的拍点、时值和谱表归属，同时保留演奏者加上的装饰音和反复时的变化。如果找不到匹配版本，例如遇到原创或改编作品，程序会用 DuET 从演奏中推断节拍、声部和谱表归属。两个声部共用一个音时，一次击键在谱面上可以对应两个符头。[乐谱目录来源与使用条款](licenses/Score-catalogue.md) · [反复与跳回记号的处理](benchmarks/printed-returns.md)

| 用途 | 操作 |
| --- | --- |
| 使用自己的乐谱版本 | `--reference` 接受 MusicXML、MXL 或 Humdrum KERN 文件，也可以指定文件夹。将乐谱保存在“音乐”文件夹下的 `Piano Scribe References/`，程序就会自动尝试匹配。 |
| 完全根据演奏记谱 | 使用 `--no-reference` 可关闭公开乐谱目录和本地参考谱库。 |
| 比较同一次录音的不同发行版本 | `--timing-reference 'master.flac'` 会按片段比对波形，在报告中记录已确认的起点延迟、逐渐累积的时间偏差或局部剪辑。 |
| 用另一种模型从音频生成对照乐谱 | `--compare-rubato` 会生成 `rubato.pdf` 和 `rubato.musicxml`。首次使用此功能时会额外下载约 816 MB 的模型权重。 |

## 核对生成的乐谱

即使正确检测到了击键，音符也可能落在谱面上错误的拍点。建议对照录音检查快速的内声部、连音组（如三连音）以及速度自由伸缩的段落。如果照着 PDF 弹奏时，某段听起来与录音有出入，可以在 `score.musicxml` 中调整节奏或小节线。

演奏者可能会改变装饰音，或在反复时对乐句稍作变化。全谱按实际演奏顺序记谱，因此小节号可能和印刷版不同。基准测试分别衡量击键检测的准确度，以及生成的乐谱与参考谱的吻合程度。[评估方法与结果](benchmarks/README.md)

## 许可证与组件

Piano Scribe 的原创代码和配套文档按 **PolyForm Noncommercial 1.0.0** 许可提供，源码可供查阅。该许可允许按条款进行非商业使用、修改和再分发，并明确允许条款中列举的机构使用，不限其资金来源。将程序用于收费的制谱服务需要另行取得许可。每份生成乐谱的权利取决于乐曲及所使用的乐谱版本。[许可证全文](LICENSE) · [适用范围与第三方声明](licenses/Scope.md)

程序使用 yt-dlp 获取音频、FFmpeg 解码、Transkun 检测击键、DuET 和 music21 记谱，并由 Verovio 为乐谱排版。在 macOS 上，程序使用 Cairo 和 Quartz 生成 PDF；在 Linux 和 Windows 上使用随附的 Typst 引擎。[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** 的代码采用 MIT 许可证。2.0.1 发行包包含模型权重，未单独列出权重的许可证。[MIT 声明](licenses/Transkun.txt) · [上游发行包](https://pypi.org/project/transkun/2.0.1/)
- **DuET** 的代码采用 MIT 许可证。模型权重采用 **CC BY-NC 4.0**，商业使用需要另行取得许可。[代码许可证](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [模型许可证](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato** 是可选的对照模型。使用 `--compare-rubato` 可从音频生成第二份乐谱。首次使用时，uv 会在独立环境中安装指定版本的上游命令行工具，并下载约 816 MB 的模型权重。Rubato 的代码和模型权重文件采用 AGPL-3.0。默认安装不包含 Rubato。[Rubato 发行版](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [分发许可范围](licenses/Scope.md)
- **乐谱版本与标注**各有使用条款。从 ASAP 数据集派生的《水妖》（*Ondine*）节拍时间数据采用 CC BY-NC-SA 4.0。报告、MusicXML 和 PDF 的元数据中均记录了乐谱版本的署名信息。示例 PDF 及封面所用的乐谱节选按 CC BY 4.0 许可发布。[乐谱目录许可声明](licenses/Score-catalogue.md) · [示例署名](docs/examples/README.md)

运行 `uv run --frozen pytest -q` 即可执行回归测试。
