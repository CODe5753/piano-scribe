# ![Piano Scribe](docs/assets/cover.png)

[![버전 0.6.0](https://img.shields.io/badge/version-0.6.0-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

[English](README.md) · **한국어** · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [변경 이력](CHANGELOG.md) · [기여 안내](CONTRIBUTING.md)

피아노 독주를 **인쇄용 양손 악보(A4 PDF)**로 옮겨 주는 프로그램입니다. YouTube 링크나 컴퓨터에 저장한 음원·영상·연주 MIDI를 입력하세요. 같은 폴더에 편집용 MusicXML과 타건 시점·세기, 페달 움직임을 담은 MIDI도 저장합니다.

![내 컴퓨터에서 실행한 Piano Scribe 화면](docs/assets/gui-preview.png)

[파일을 PDF로 만드는 과정 보기](docs/assets/gui-demo.gif) · [프로젝트 ZIP 다운로드](https://github.com/CODe5753/piano-scribe/archive/refs/heads/main.zip)

## 브라우저에서 악보 만들기

아래에서 운영체제에 맞는 도구를 설치하고 ZIP 압축을 푼 뒤 실행 파일을 여세요. 처음 실행할 때는 채보에 필요한 프로그램을 내려받으므로 인터넷 연결이 필요합니다.

macOS에서는 `Open Piano Scribe.command`, Windows에서는 `Open Piano Scribe.cmd`를 더블 클릭하세요. Linux에서는 압축을 푼 폴더에서 `sh "Open Piano Scribe.sh"`를 실행하세요.

브라우저에 YouTube 링크를 붙여 넣거나 연주 파일을 선택하세요. 채보가 끝날 때까지 실행 창을 열어 두면 PDF를 열거나 편집용 MusicXML을 저장할 수 있습니다. 먼저 들어 보고 시험하려면 압축을 푼 폴더에서 `docs/examples/promises-to-keep.mp3`를 선택하세요.

예시 악보는 바흐 〈골드베르크 변주곡〉 제1변주입니다. 키미코 이시자카의 2012년 녹음을 Noctave의 OpenGoldberg 기반 판본과 대조해 세 쪽으로 채보했습니다. 이 악보는 CC BY 4.0으로 배포합니다. [예시 PDF](docs/examples/goldberg-variation-1.pdf) · [녹음·악보 출처와 이용 조건](docs/examples/README.md)

참고 악보가 없을 때의 결과도 들어 보고 비교해 보세요. 케빈 매클라우드의 〈Promises to Keep〉 첫 40초를 음원만으로 채보했습니다. [40초 듣기](docs/examples/promises-to-keep.mp3?raw=true) · [수정 전 악보 PDF](docs/examples/promises-to-keep.pdf) · [출처와 재현 방법](docs/examples/README.md#promises-to-keep)

## 설치

Apple Silicon Mac, Linux(x86-64·ARM64), Windows x64에서 사용할 수 있습니다. 바흐 예제 녹음의 YouTube 버전으로 macOS와 Debian 12 ARM64에서 각각 세 쪽짜리 PDF를 만들었습니다. Ubuntu 24.04 x86-64와 Windows Server 2022 x64에서는 로컬 파일을 PDF로 변환하는 과정을 자동으로 검사합니다. [플랫폼별 검사](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

사용하는 운영체제에 맞게 도구를 설치한 뒤 ‘첫 악보 만들기’로 넘어가세요. Git으로 프로그램을 내려받고 uv로 Python 3.11 환경을 준비합니다. FFmpeg는 연주 파일에서 소리를 읽고, Deno는 YouTube 다운로드에 필요한 자바스크립트를 실행합니다.

**macOS(Apple Silicon)**에서는 Homebrew로 명령줄 도구와 Cairo를 설치하세요. [Homebrew](https://brew.sh/ko/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux(Debian·Ubuntu, x86-64·ARM64)**에서는 FFmpeg와 악보 제목·출처를 표시할 글꼴을 설치합니다. uv와 Deno는 현재 사용자 계정에 설치됩니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/) · [Deno 설치 안내](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows x64**에서는 PowerShell에서 아래 명령을 실행한 뒤 터미널을 새로 열어 PATH를 적용하세요. 악보 제목에 한글을 쓰려면 맑은 고딕 같은 한글 글꼴도 설치하세요.

```powershell
winget install -e --id Git.Git
winget install -e --id astral-sh.uv
winget install -e --id Gyan.FFmpeg
winget install -e --id DenoLand.Deno
```

### 첫 악보 만들기

```sh
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
```

아래 FLAC 파일을 방금 복제한 폴더에 `goldberg-variation-1.flac`이라는 이름으로 저장하세요. 키미코 이시자카가 퍼블릭 도메인으로 공개한 제1변주 녹음입니다. [FLAC 내려받기](https://archive.org/download/OpenGoldbergVariations/Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2002%20Variatio%201%20a%201%20Clav..flac) · [YouTube에서 듣기](https://youtu.be/T7J_MHLgRt4) · [녹음 프로젝트](https://opengoldbergvariations.org/)

```sh
uv run --frozen piano-scribe 'goldberg-variation-1.flac'
```

YouTube 영상을 채보하려면 `YOUTUBE_URL` 자리에 영상 링크를 넣으세요. 플랫폼 약관과 권리자가 정한 이용 조건이 음원 다운로드와 사용을 허용하는지 확인하세요. [YouTube 이용약관](https://www.youtube.com/static?template=terms&hl=ko)

```sh
uv run --frozen piano-scribe 'YOUTUBE_URL'
```

악보는 기본적으로 음악 폴더의 `Piano Scribe/<title>/`에 저장되고, 터미널에 PDF 경로가 표시됩니다. `-o`로 저장할 상위 폴더를 지정할 수 있고, `--open`을 붙이면 완성된 PDF가 열립니다. 같은 제목으로 다시 실행하면 번호가 붙은 새 폴더에 저장합니다. macOS에서는 Finder에서 **Piano Scribe.command**를 더블클릭해 시작할 수도 있습니다.

연주는 내 컴퓨터에서 분석합니다. DuET가 처음 필요한 경우에는 모델 가중치(약 428 MB)를 내려받아 보관합니다. YouTube 음원이나 아직 보관하지 않은 공개 판본을 받을 때도 인터넷 연결이 필요합니다.

설치를 확인하려면 함께 제공하는 네 음짜리 MIDI를 변환해 보세요. 인터넷 연결 없이 한 쪽짜리 PDF를 만들 수 있습니다. [네 음으로 설치 확인하기](docs/examples/README.md#four-note-installation-check)

## 연주 파일로 채보하기

```sh
# 녹음의 1분 20초 지점부터 30초만 채보
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# 내 악보를 기준으로 녹음을 채보
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# 저장한 MIDI를 3/4박자, 4분음표 기준 분당 110박으로 다시 기보
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

루바토가 있는 연주는 먼저 기본 설정으로 채보해 보세요. 곡 전체에서 음가가 의도한 길이의 절반이나 두 배로 적혔다면, 저장한 MIDI에 `--beat-scale 2` 또는 `--beat-scale 1/2`를 적용해 다시 기보할 수 있습니다. 전체 옵션은 `uv run --frozen piano-scribe --help`로 확인하세요.

## 결과 파일

| 파일 | 용도 |
| --- | --- |
| `score.pdf` | 양손 보표와 마디선, 페달 기호를 갖춘 인쇄용 A4 전곡 악보. 반복할 때 달라진 음도 연주한 순서대로 표시 |
| `score.musicxml` | 음높이, 음가, 성부, 양손의 음 배분, 마디선을 고칠 수 있는 악보 |
| `performance.mid` | 건반을 누르고 뗀 시점, 타건 세기, 페달 움직임을 기록한 MIDI. 연주를 들어 보거나 기보 설정을 바꿔 다시 채보할 때 사용 |
| `report.json` | 입력 구간, 사용한 판본과 엔진, 음표 수, 단계별 소요 시간, 검토가 필요한 구간 |
| `practice.pdf` · `practice.musicxml` | 연주자가 판본의 반복 구간을 다르게 쳤을 때, 각 마디에서 처음 연주한 내용만 담은 연습용 악보 |

## 판본과 녹음 대조

기본 설정에서는 Transkun이 녹음에서 타건을 찾아냅니다. 프로그램은 그 음들이 나오는 순서를 컴퓨터에서 공개 판본 3,735개의 색인과 대조합니다. 연주와 맞는 판본을 찾으면 실제로 친 음을 그 판본의 박 위치와 음가에 맞춰 해당 보표에 적습니다. 연주자가 덧붙인 꾸밈음이나 반복하면서 바꾼 음도 살립니다.

자작곡이나 편곡처럼 맞는 판본이 없으면 DuET가 연주에서 박과 성부를 추정하고 각 음을 보표에 배치합니다. 두 성부가 동시에 같은 음을 내는 곳에서는 건반을 한 번만 눌러도 음표 머리가 둘로 보일 수 있습니다. [판본의 출처·라이선스](licenses/Score-catalogue.md) · [도돌이표와 다 카포·달 세뇨 처리](benchmarks/printed-returns.md)

| 상황 | 사용할 기능 |
| --- | --- |
| 내 악보에 맞춰 채보하기 | `--reference`에 MusicXML·MXL·Humdrum KERN 파일이나 폴더 경로를 지정합니다. 음악 폴더 안의 `Piano Scribe References/`에 판본을 두면 자동으로 검색합니다. |
| 판본 없이 채보하기 | `--no-reference`를 붙이면 공개 판본과 직접 보관한 판본을 모두 건너뛰고 연주만으로 채보합니다. |
| 같은 녹음의 서로 다른 발매본 비교하기 | `--timing-reference 'master.flac'`로 구간별 파형을 대조합니다. 시작 시점의 차이, 재생 중 누적되는 시차, 일부 구간의 편집이 확인되면 보고서에 기록합니다. |
| 다른 모델의 채보 결과와 비교하기 | 음원 입력에 `--compare-rubato`를 붙이면 `rubato.pdf`와 `rubato.musicxml`도 생성합니다. 처음 사용할 때 모델 가중치 약 816 MB를 내려받습니다. |

## 생성된 악보 검토하기

속주에서는 음이 빠질 수 있고, 잇단음표나 루바토가 있는 대목에서는 음표가 다른 박에 놓일 수 있습니다. 해당 마디를 녹음과 대조해 보고 `score.musicxml`에서 음높이, 리듬, 마디선을 고치세요.

연주자는 같은 구절이 돌아왔을 때 꾸밈음이나 몇몇 음을 바꿔 치기도 합니다. 전곡 악보에는 반복한 구간을 연주 순서대로 풀어 적으므로 인쇄 판본과 마디 번호가 다를 수 있습니다. 평가에서는 타건을 얼마나 잘 찾아냈는지와 채보 결과가 기준 판본과 얼마나 일치하는지를 따로 측정합니다. [평가 방법과 결과](benchmarks/README.md)

## 라이선스와 구성 요소

이 프로젝트에서 직접 작성한 코드와 문서는 **PolyForm Noncommercial 1.0.0** 조건으로 제공합니다. 약관에 따라 비상업적으로 사용·수정·재배포할 수 있으며, 약관에 명시된 기관은 재원에 관계없이 사용할 수 있습니다. 유료 채보 서비스에 쓰려면 별도 허락이 필요합니다. 완성된 악보를 공유할 때는 곡과 채보에 쓴 판본의 이용 조건을 확인하세요. [라이선스 전문](LICENSE) · [적용 범위와 외부 권리 고지](licenses/Scope.md)

YouTube 음원은 yt-dlp로 내려받고 FFmpeg로 디코딩합니다. Transkun이 타건을 검출하고, DuET와 music21이 기보를 맡습니다. Verovio로 악보를 조판한 뒤 macOS에서는 Cairo와 Quartz로, Linux와 Windows에서는 함께 설치되는 Typst로 PDF를 만듭니다. [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** 코드에는 MIT 라이선스가 적용됩니다. 2.0.1 배포본에는 모델 가중치가 들어 있으며 가중치 전용 라이선스는 명시돼 있지 않습니다. [MIT 고지](licenses/Transkun.txt) · [배포본](https://pypi.org/project/transkun/2.0.1/)
- **DuET** 코드는 MIT, 모델 가중치는 **CC BY-NC 4.0**입니다. 가중치를 상업적으로 쓰려면 별도 허락을 받아야 합니다. [코드 라이선스](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [모델 라이선스](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato**는 비교용 악보를 만드는 선택 기능입니다. `--compare-rubato`를 처음 쓸 때 uv가 지정된 버전의 공식 CLI를 별도 환경에 설치하고 모델 가중치를 내려받습니다. 코드와 가중치에는 AGPL-3.0이 적용됩니다. [Rubato 배포 조건](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [배포 조건의 범위](licenses/Scope.md)
- **판본과 주석**은 자료마다 이용 조건이 다릅니다. ASAP 자료에서 파생한 라벨 〈물의 요정〉의 박 위치 정보에는 CC BY-NC-SA 4.0이 적용됩니다. 사용한 판본의 출처는 보고서와 MusicXML·PDF 문서 속성에 기록합니다. 골드베르크 변주곡 PDF와 표지에 실린 악보 발췌는 CC BY 4.0입니다. [판본별 고지](licenses/Score-catalogue.md) · [예시 악보 출처](docs/examples/README.md)

전체 회귀 검사는 `uv run --frozen pytest -q`로 실행하세요.
