# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.5.2](https://img.shields.io/badge/version-0.5.2-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![macOS on Apple Silicon](https://img.shields.io/badge/macOS-Apple%20Silicon-24292F?logo=apple&logoColor=white)](pyproject.toml) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

[English](README.md) · **한국어**

YouTube 피아노 독주 링크를 넣으면 Mac에서 연주를 분석해 **양손 피아노 악보를 A4 PDF로 만듭니다**. 같은 폴더에 악보 편집용 MusicXML과 타건·세기·페달을 담은 MIDI를 저장합니다. 가지고 있는 녹음, 영상, 연주 MIDI도 입력할 수 있습니다.

**실제 결과 보기** · 바흐 〈골드베르크 변주곡〉 제1변주, 3쪽. 키미코 이시자카의 2012년 녹음을 Noctave의 OpenGoldberg 기반 판본과 대조해 자동 생성했습니다. 이 예시 악보는 CC BY 4.0으로 배포합니다. [샘플 PDF](docs/examples/goldberg-variation-1.pdf) · [녹음·악보 출처와 이용 조건](docs/examples/README.md)

## Mac에서 첫 악보 만들기

Apple Silicon Mac이 필요합니다. Apple M4, 메모리 16GB, macOS 26.2에서 검증했습니다. Homebrew가 설치된 터미널에서 아래 명령을 실행하면 `uv`가 Python 3.11과 고정된 의존성을 준비합니다. [Homebrew 설치 안내](https://brew.sh/ko/)

```sh
brew install uv ffmpeg deno cairo
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
uv run --frozen piano-scribe 'https://youtu.be/T7J_MHLgRt4' --open
```

완료하면 PDF가 열립니다. 기본 저장 위치는 `~/Music/Piano Scribe/<title>/`이며 `-o`로 상위 폴더를 지정할 수 있습니다. 같은 제목을 다시 변환하면 새 폴더에 번호가 붙습니다. 다음부터는 Finder에서 **Piano Scribe.command**를 더블클릭해 링크를 붙여 넣고 Return을 눌러도 됩니다. 음향 분석은 Mac에서 진행합니다. 처음 DuET로 기보할 때는 모델 가중치 약 428MB를 내려받아 캐시합니다. YouTube 음원과 아직 캐시되지 않은 공개 판본을 받으려면 인터넷에 연결해야 합니다.

## 연주 파일로 채보하기

```sh
# 로컬 녹음의 1분 20초부터 30초만 변환
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# 가진 악보를 해당 연주의 기보 기준으로 사용
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# 저장해 둔 타건으로 고정 템포와 박자표를 지정해 다시 기보
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

루바토가 있는 연주는 기본 설정에서 시작하세요. 음가가 전체적으로 절반 또는 두 배로 적혔다면 저장한 MIDI에 `--beat-scale 2` 또는 `--beat-scale 1/2`를 적용해 재기보할 수 있습니다. 전체 옵션은 `uv run --frozen piano-scribe --help`에서 확인할 수 있습니다.

## 결과 파일

| 파일 | 용도 |
| --- | --- |
| `score.pdf` | 양손 보표, 마디, 페달 기호가 있는 인쇄용 A4 전곡 악보. 반복할 때 달라진 연주도 포함 |
| `score.musicxml` | 음높이·음가·성부·손 배치와 마디선을 편집할 악보 |
| `performance.mid` | 검출한 타건의 시각·세기·건반 해제와 페달을 재생하거나 다시 기보할 MIDI |
| `report.json` | 입력 구간, 사용한 판본과 엔진, 음표 수, 각 단계의 소요 시간, 검토할 구간 |
| `practice.pdf` · `practice.musicxml` | 일치한 판본의 반복 구간에서 연주가 달라진 경우, 각 마디를 처음 연주한 부분만 모아 만든 연습보 |

## 판본과 녹음 대조

기본 설정은 Transkun으로 타건을 검출하고, Mac에서 건반의 순서를 3,735개 공개 판본의 색인과 대조합니다. 일치하는 판본을 찾으면 실제 연주에서 확인된 음에 그 판본의 박·음가·보표를 적용합니다. 덧붙인 꾸밈음이나 반복할 때 달라진 음은 연주대로 적습니다. 자작곡이나 편곡처럼 일치하는 판본이 없으면 DuET로 연주에서 박·성부·보표 배치를 추정합니다. 두 성부가 한 건반을 공유하면 타건 한 번에 음머리 두 개가 인쇄되기도 합니다. [판본의 출처·라이선스](licenses/Score-catalogue.md) · [반복과 귀환의 처리](benchmarks/printed-returns.md)

| 상황 | 사용할 기능 |
| --- | --- |
| 특정 판본으로 연습할 때 | `--reference`로 MusicXML·MXL·Humdrum KERN 파일이나 폴더 지정. `~/Music/Piano Scribe References/`에 보관하면 자동 검색 |
| 공개 판본과 로컬 보관함을 끌 때 | `--no-reference`로 연주에서 직접 기보 |
| 같은 테이크의 다른 발매본과 시각을 비교할 때 | `--timing-reference 'master.flac'`로 구간별 파형을 대조. 확인된 시작 지연·누적 차이·국소 편집을 보고서에 기록 |
| 다른 모델의 해석을 볼 때 | 오디오에 `--compare-rubato`를 추가해 `rubato.pdf`와 `rubato.musicxml` 생성. 첫 실행 때 가중치 약 816MB 다운로드 |

## 정확도와 검토할 구간

0.5.1에서 실제 전곡 28개 녹음, 26작품을 검증해 주 PDF 28개, 189쪽을 확인했습니다. 아래는 독립 채점판의 같은 건반·시작박과 일치한 음표의 F1입니다. 첫 음을 맞춘 뒤 4분음표의 ±1/16을 허용하고 작품마다 같은 비중을 줬습니다. 두 수치는 같은 기본 악보를 서로 다른 도구로 읽은 결과입니다. [평가 방법과 결과](benchmarks/release-051.md) · [곡별 분자·분모와 파일 해시](benchmarks/release-051-results.json)

| 기보 시작박을 읽은 도구 | 0.4.1 평균 | 0.5.1 평균 | 0.5.1에서 99% 이상 |
| --- | ---: | ---: | ---: |
| music21 · 내보낸 MusicXML | 57.97% | 66.41% | 3/26작품 |
| Verovio · PDF 조판기의 타임맵 | 36.57% | 43.29% | 2/26작품 |

Disklavier 건반 센서가 있는 14개 녹음에서 검출한 음높이와 타건 시각(±50ms)의 F1은 **99.01%**였습니다. 건반을 뗀 시각까지 평가하면 **75.69%**였습니다. 이 타건을 악보의 리듬으로 옮기는 단계에서 정확도가 더 낮아집니다. [센서 타건 대조 결과](benchmarks/broader_notation.md) · [코덱·패킷 누락·채널 위상 실험](benchmarks/input-stress.md)

연주자는 인쇄 악보와 다르게 반복하거나 꾸밈음·프레이징을 바꿀 수 있습니다. 바흐 골드베르크 제1변주는 같은 테이크의 스튜디오 FLAC와 유튜브판을 같은 판본으로 채점했을 때 모두 99.91%였습니다. 조플린 〈Maple Leaf Rag〉는 같은 생성 악보를 원전의 인쇄 순서로 채점하면 21.35%, 원전의 반복을 실제 연주 순서로 펼쳐 채점하면 98.91%였습니다. 모차르트 K.265에서는 녹음에서 검출한 타건을 실제 센서 MIDI로 교체해도 전곡 악보와 인쇄판의 일치도는 6.28%에서 6.30%로 바뀌었습니다. 각 마디의 첫 연주만 담은 연습보로 비교하면 각각 91.02%, 91.20%였습니다. [같은 연주의 센서 대조](benchmarks/mozart265-sensor-control.json)

프로그램 자체도 음을 마디 안의 잘못된 박에 놓거나 한 박을 잘못 나눌 수 있습니다. PDF로 곡을 익히기 전에는 이런 구간을 녹음과 대조하세요. [음원·반복 통제 실험](benchmarks/field-inputs.md) · [〈ICARUS〉 공식 미리보기와 리듬 대조](benchmarks/icarus-preview.md)

라벨 〈물의 요정〉 세 녹음은 모두 95마디·16쪽으로 변환됐습니다. 독립판을 기준으로 한 music21 F1은 **34.71~36.43%**, 평균 **35.71%**였습니다. Verovio 평균은 **43.60%**였습니다. 안내판과 채점판에서 28번째 마디의 길이가 달라 이후 구절의 시작박이 어긋났습니다. 두 판본의 같은 36음이 0.75박을 옮기자 모두 맞아떨어진 구절도 있습니다. 이 녹음에는 건반 센서 자료가 없어 개별 타건의 검출 여부를 확인할 수 없습니다. 인쇄 전에는 빠른 내성, 꾸밈음, 반복, 성부가 겹치는 구간, 루바토와 카덴차를 녹음과 대조해 보세요. [〈물의 요정〉 마디별 진단](benchmarks/ondine-audit-05.md) · [평가 방법과 검증 자료](benchmarks/README.md)

## 라이선스와 구성 요소

Piano Scribe가 작성한 코드와 함께 제공하는 자체 문서에는 **PolyForm Noncommercial 1.0.0**을 적용합니다. 약관에 따라 비상업적 사용·수정·재배포가 가능하며, 약관에 열거된 기관의 사용은 재원과 관계없이 허용됩니다. 유료 채보 서비스에 사용하려면 별도 허락이 필요합니다. 생성된 악보의 이용 조건은 곡과 사용한 판본에 따라 달라집니다. [라이선스 전문](LICENSE) · [적용 범위와 외부 권리 고지](licenses/Scope.md)

음원 입력과 디코딩에는 yt-dlp와 FFmpeg, 타건 검출에는 Transkun, 기보에는 DuET와 music21, PDF 조판에는 Verovio를 사용합니다. [yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** 코드는 MIT입니다. 2.0.1 배포본에는 가중치 전용 라이선스가 별도로 명시되어 있지 않습니다. [MIT 고지](licenses/Transkun.txt) · [배포본](https://pypi.org/project/transkun/2.0.1/)
- **DuET** 코드는 MIT입니다. 모델 가중치는 **CC BY-NC 4.0**이며 상업적 사용에는 별도 허락이 필요합니다. [코드 라이선스](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [모델 라이선스](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato**는 `--compare-rubato`로 음원에서 두 번째 비교 악보를 생성합니다. 처음 사용할 때 uv가 지정된 버전의 공식 CLI를 별도 환경에 준비하고 약 816 MB의 모델 가중치를 내려받습니다. Rubato 코드와 가중치는 AGPL-3.0이며, 기본 설치에서는 Rubato를 제외합니다. [Rubato 배포 조건](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [배포 조건의 범위](licenses/Scope.md)
- **판본과 주석**은 각 자료의 조건을 따릅니다. ASAP에서 파생된 〈물의 요정〉 박자 자료는 CC BY-NC-SA 4.0입니다. 보고서·MusicXML·PDF 문서 속성에 판본 크레딧을 기록합니다. 샘플 PDF와 표지에 사용한 악보 발췌에는 CC BY 4.0이 적용됩니다. [판본별 고지](licenses/Score-catalogue.md) · [예제 크레딧](docs/examples/README.md)

회귀 검사는 `uv run --frozen pytest -q`로 실행할 수 있습니다.
