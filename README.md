# Piano Scribe

YouTube의 피아노 독주 링크를 넣으면 양손 피아노 악보를 A4 PDF로 만듭니다. 같은 폴더에 악보 편집용 MusicXML과 타건·페달이 들어 있는 연주 MIDI를 저장합니다. Apple M4, 메모리 16GB, macOS 26.2에서 실제 녹음으로 검증했습니다.

## 내 Mac에서 실행

Finder에서 **Piano Scribe.command**를 더블클릭하고 연주 링크를 붙여 넣은 뒤 Return을 누르세요. Mac에서 타건을 검출하고 공개 피아노 판본의 음열과 비교해 악보를 만듭니다. 완료하면 PDF가 열립니다. 결과는 **음악 → Piano Scribe → 곡 제목**에 쌓이고, 같은 곡을 다시 변환하면 새 폴더에 번호가 붙습니다.

다른 Apple Silicon Mac에서는 GitHub에 로그인한 gh로 비공개 저장소를 복제한 뒤 실행할 수 있습니다. Python 3.11 환경과 의존성 버전은 uv가 관리합니다. 처음 자동 채보할 때 DuET 모델 약 428 MB를 받아 캐시합니다.

```sh
brew install uv ffmpeg deno cairo gh
gh repo clone CODe5753/piano-scribe
cd piano-scribe
uv sync --frozen
open "Piano Scribe.command"
```

## 터미널에서 실행

```sh
uv run --frozen piano-scribe 'https://youtu.be/8c8Bn0T4RFo' --open
uv run --frozen piano-scribe '연주.m4a' --start 1:20 --duration 30 --title '빠른 악절'
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
uv run --frozen piano-scribe '연주.wav' --compare-rubato
```

영상 주소는 단일 곡 전체를 가리킵니다. 재생목록이 붙은 링크도 선택한 영상 하나만 처리합니다. 필요한 구간은 `--start`와 `--duration`으로 정할 수 있습니다. 로컬 오디오·영상은 FFmpeg로 읽습니다. 스트리밍 중인 라이브나 접근이 제한된 영상은 다운로드에 실패할 수 있으며, 가지고 있는 녹음 파일을 입력할 수도 있습니다.

`-o 폴더`는 곡별 결과를 모을 상위 디렉터리를 지정합니다. 별도 힌트가 없으면 모델이 템포 변화와 박자표를 추정합니다. `--meter`는 박자표를 지정하고, `--bpm`은 첫 타건부터 고정된 4분음표 박을 적용합니다. 루바토나 여린박이 있는 연주는 먼저 자동 모드로 변환하세요. 교정할 때 다음 파일을 활용할 수 있습니다.

| 결과 | 용도 |
| --- | --- |
| `score.pdf` | 인쇄와 연습을 위한 A4 벡터 악보 |
| `practice.pdf` · `practice.musicxml` | 반복에서 두 연주가 다르면 각 원보 마디의 첫 방문을 한 번씩 모은 연습보. 모든 방문의 연주 차이는 `score.pdf`에 수록 |
| `score.musicxml` | MuseScore 등에서 잘못 잡힌 음표·음가·성부·양손·마디선 편집 |
| `performance.mid` | 모델이 검출한 타건·건반 해제·세기·페달 재생, 박자 설정을 바꿔 재채보 |
| `report.json` | 원본 영상, 구간, 검출·표기 음 수, 박자, 사용한 엔진, 소요 시간 및 검토할 마디 |

연주의 빠르기 변화는 맞지만 악보에 적힌 음가 전체가 절반으로 보인다면, 저장된 MIDI에 `--beat-scale 2`를 적용하면 됩니다. 예를 들어 `uv run --frozen piano-scribe 'performance.mid' --beat-scale 2 --meter 2/2`는 악보상의 간격과 음가를 두 배로 늘리고 재생 템포도 함께 바꿉니다. 반대 방향은 `1/2`, 겹박을 홑박의 셋잇단음으로 옮길 때는 `2/3`처럼 분수도 입력할 수 있습니다. 배율 범위는 1/16부터 16까지입니다. 결과 보고서에는 사용자가 박자나 배율을 지정한 실행이 `hinted`로 기록됩니다.

긴 연주의 박자나 빠른 음형을 다른 모델로 비교하려면 `--compare-rubato`를 추가하세요. 같은 오디오에서 직접 추론한 `rubato.pdf`와 `rubato.musicxml`을 같은 폴더에 저장합니다. 첫 비교 때 816 MB 모델을 내려받아 SHA-256을 확인합니다. Rubato는 원음에서 직접 음표를 예측하므로 비교 악보와 `performance.mid`의 타건 수가 서로 다를 수 있습니다. [Rubato 코드·가중치 이용 조건(AGPL-3.0)](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [13곡 비교](benchmarks/methods-validation.md)

## 공개 판본 자동 검색

연주한 건반의 순서로 Mac에서 후보 판본을 고르고, 필요한 악보 파일을 내려받아 녹음 전체와 대조합니다. 일치하는 판본이 있으면 거기에 연주자가 친 음을 배치합니다. 보관함과 공개 목록에 없는 자작곡·편곡은 연주에서 직접 박과 보표를 추정합니다. 음원과 MIDI는 Mac에서 처리합니다.

2,441개 판본을 ASAP, Noctave, Artform, 케이프타운 대학교, MuseTrainer에서 색인했습니다. 다운로드한 파일은 SHA-256으로 확인해 `~/Library/Caches/Piano Scribe/scores`에 보관합니다. `report.json`에는 선택한 판본, 녹음에서만 들린 음, 판본에만 적힌 음을 기록합니다. [판본별 출처와 라이선스](licenses/Score-catalogue.md)

`--no-reference`를 주면 공개 검색과 로컬 보관함을 모두 끕니다. 이때 도입부가 중간부터 반박으로 밀리면 같은 주제의 재등장을 찾아 박을 복구합니다. 겹박으로 해석된 빠른 3연음 악절은 왼손이 한 박씩 걷는 구간, 반복되는 화음, 사라진 박 수가 서로 맞을 때 마디를 다시 구성합니다.

## 내 판본 사용

같은 곡을 편집한 MusicXML 또는 MXL을 가지고 있다면, **음악 → Piano Scribe References** 폴더에 넣어 두세요. 다음부터 Finder 실행기에 링크만 붙여 넣으면 음높이의 순서와 곡 전체의 일치도를 검사해 그 악보를 찾습니다. 폴더나 파일 하나를 터미널에서 직접 지정할 수도 있습니다.

```sh
uv run --frozen piano-scribe '연주.m4a' --reference '내 악보.musicxml'
uv run --frozen piano-scribe '연주.m4a' --no-reference
```

연주와 일치하면 검출한 음을 그 판본의 박·보표·음가에 배치합니다. 녹음에서 추가로 친 음은 남기고, 판본에만 있는 음은 생략합니다. 판본에 표시된 트릴이나 꾸밈음을 실제로 연주했다면 해당 타건을 작은 음표로 적습니다. 한 타건을 서로 다른 길이나 보표의 두 성부가 공유하면 음표 둘로 표기합니다. 반복 구간의 음표와 페달까지 같으면 도돌이표로 인쇄하고, 차이가 있으면 연주한 순서대로 씁니다. 판본에 D.C. 또는 D.S.와 Fine이 명시되어 있고 실제로 그 지점에 돌아간 연주라면, 돌아간 뒤 생략하거나 다시 친 구간까지 반영합니다. `notation.mode`는 공개 판본이 `catalogue-assisted`, 로컬 판본이 `reference-assisted`, 연주 단독이 `blind`입니다. [실연에서 확인한 귀환·반복 처리](benchmarks/printed-returns.md)

0.4.0은 같은 연주에서 대부분의 음이 판본에 맞고 짧은 구간만 어긋날 때, 그 앞뒤의 고유 음열과 시간 진행을 확인합니다. 불확실한 구간 안에서는 독립적인 음역 정렬이 같은 박을 지지하는 타건에 판본의 위치를 적용합니다. 나머지 타건은 실연으로 추정하고 `report.json`의 `locally_inferred_passages`에 해당 시각과 마디를 남깁니다. 샤마유의 〈물의 요정〉에서는 약 3분 24초부터 3분 29초가 이 경우였습니다.

0.4.1은 작품을 식별한 뒤 위 정렬이 모두 기각됐을 때, 사람이 박을 주석한 다른 연주들을 한 번 더 대조합니다. 첫 지원 판본은 ASAP의 라벨 〈물의 요정〉입니다. 일곱 연주의 건반과 기보 위치를 담은 61 kB 자료가 프로그램에 들어 있습니다. 입력과 같은 연주를 제외하고 세 명 이상이 판본과 같은 진행을 확인한 경우에만 그 박을 사용합니다. 연주 음표와 페달은 입력 녹음에서 가져옵니다. 검색한 판본과 대조에 사용한 연주자는 `report.json`에서 확인할 수 있습니다. [연주별 검증과 자료 출처](benchmarks/transfer-validation.md)

## 오픈소스 조사와 선택

| 단계 | 검토 결과와 구현 |
| --- | --- |
| 음원 입력 | yt-dlp로 오디오 트랙을 받고 FFmpeg로 44.1 kHz 모노 PCM을 만듭니다. 임시 음원은 변환이 끝나면 정리합니다. [yt-dlp](https://github.com/yt-dlp/yt-dlp) |
| 피아노 다성 전사 | Spotify Basic Pitch와 Transkun V2를 같은 쇼팽 녹음에서 실행해 비교했습니다. 속주 검출률이 높고 건반 해제와 페달을 구분하는 Transkun을 채택했습니다. 저자의 가중치와 디코더를 사용하고, WAV를 겹치는 구간으로 읽어 긴 연주의 메모리 사용을 줄였습니다. [Transkun](https://github.com/Yujia-Yan/Transkun) · [Basic Pitch](https://github.com/spotify/basic-pitch) |
| 악보 추론 | DuET가 타건의 연속에서 박·마디·보표·성부를 추정하고 두 단짜리 피아노 악보를 만듭니다. 최종 MusicXML의 음높이별 타건 수를 연주 MIDI와 대조합니다. 표기 과정에서 음 수가 바뀌면 해당 음을 보존하는 music21 경로로 조판하고 진단에 기록합니다. [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) |
| 완성형 프로젝트 | Oh Sheet의 링크 입력과 PDF 출력 흐름을 조사했습니다. 이 프로젝트는 Basic Pitch 검출 후 멜로디·베이스·화성으로 양손을 편곡합니다. 원연주의 빠른 내성과 반복음을 살리는 목적에 맞춰 여기서는 피아노 전용 모델을 직접 연결했습니다. [Oh Sheet](https://github.com/Oh-Sheet-Team/oh-sheet) |
| PDF | Verovio로 MusicXML을 조판하고 CairoSVG와 macOS Quartz로 각 쪽을 인쇄한 뒤 pikepdf로 PDF 개체 참조표를 정리합니다. 조밀한 페달은 밟기·떼기 기호로 인쇄하고, 한글 제목은 macOS 글꼴로 표시합니다. [Verovio](https://github.com/rism-digital/verovio) · [CairoSVG](https://cairosvg.org/) · [pikepdf](https://github.com/pikepdf/pikepdf) |

Transkun 코드의 MIT 고지를 저장소에 포함했습니다. 해당 저자 배포 패키지에서 가중치 전용 라이선스는 별도로 확인되지 않았습니다. DuET 코드는 MIT이고 **DuET 가중치는 비상업용 CC BY-NC 4.0**입니다. 이 구성을 상용 서비스에 쓰려면 가중치 사용 권한을 별도로 확보하거나 모델을 변경해야 합니다. [Transkun 배포 패키지](https://pypi.org/project/transkun/2.0.1/) · [DuET 모델 라이선스](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)

## 실제 연주 검증

현재 0.4.1에서 서로 다른 SMD 14작품의 주 PDF 기보 F1은 평균 **55.34%**, 99% 이상은 2곡입니다. 실제 YouTube 링크 6건의 녹음별 평균은 **63.43%**입니다. [입력·비교판·출력 검증](benchmarks/transfer-validation.md#전체-재측정)

0.4.1에서 라벨 〈물의 요정〉의 서로 다른 YouTube 녹음 세 개를 독립판과 대조했습니다. 베르트랑 샤마유 **36.43%**, 삼손 프랑수아 **36.00%**, 개발 후 새로 검증한 마르타 아르헤리치 **34.71%**입니다. 세 경우 모두 95마디·16쪽의 주 악보를 생성했습니다. [녹음과 0.4.1 측정](benchmarks/transfer-validation.md)

개발에 쓰지 않은 별도 세 작품의 0.4.0 첫 검증과 0.4.1 재검증에서 기본 악보 평균은 **42.72%**였습니다. 베토벤 3악장의 기관 파일명과 악장 번호를 센서 음열로 대조해 정정했습니다. 참조 없이 원음만 쓰는 Rubato는 이 세 곡에서 **18.93%**였습니다. [실측과 정정 이력](benchmarks/methods-holdout.md) · [다른 방식으로 전곡을 생성한 실험](benchmarks/methods-validation.md)

0.3.3에서 실제 전곡 11개의 기본 PDF를 채점한 곡별 평균은 **58.78%**였습니다. 채점판과 같은 계보의 판본을 검색 후보에서 제외하면 **51.14%**, 건반 센서로 대조한 타건 검출은 **99.06%**였습니다. 악보 성적은 채점판과 같은 음높이가 같은 박에 시작한 음표의 F1입니다. 첫 음을 맞춘 뒤 4분음표의 ±1/16까지 허용합니다. [전곡 11개의 점수·원시 개수](benchmarks/accuracy-upgrade.md#033-전곡-11개)

앞선 아홉 곡의 결과는 0.3.3 개발 전에 공개됐습니다. 개발이 끝날 때까지 새로 봉인한 두 곡에서는 기본 악보 평균 **58.55%**, 같은 계보를 제외한 평균 **16.47%**였습니다. 브람스 발라드의 기본 검색은 채점판에서 파생된 악보를 찾았습니다. [새 두 곡 독립 시험](benchmarks/navigation-validation.md) · [이전 다섯 곡의 첫 시험](benchmarks/catalogue-validation.md) · [이전 네 곡의 첫 시험](benchmarks/structure-validation.md)

별도로 실제 YouTube 전곡 링크 네 개를 0.3.3에 입력해 모두 PDF까지 생성했습니다. 이 네 곡의 악보 F1 평균은 **69.55%**였습니다. 브루스 리우의 쇼팽 에튀드 Op.10 No.4는 94.95%, 베르트랑 샤마유의 라벨 〈물의 요정〉은 4.79%였습니다. [영상, 출력 마디·쪽수, 판본 대조](benchmarks/accuracy-upgrade.md#실제-youtube-전곡)

Mac 실행기의 입력 프롬프트에 키미코 이시자카의 바흐 골드베르크 변주곡 제1변주 링크를 넣어 끝까지 변환했습니다. 0.3.3은 111초 녹음에서 건반 1,100회를 검출했습니다. 네 타건을 판본의 두 성부가 공유해 음표 머리 1,104개를 적었고, 기본 PDF는 3/4박자, 64마디, A4 3쪽입니다. [검증에 사용한 영상](https://www.youtube.com/watch?v=8c8Bn0T4RFo)

쇼팽 녹음은 같은 연주의 Disklavier 건반 센서 데이터로 음높이와 타건 시각을 대조했습니다. 에튀드 Op. 10 No. 4의 첫 30초에는 511개의 타건이 있고, 가장 빠른 1초에는 26개가 있습니다. 시작 시각 허용 오차 50 ms로 검사했을 때 Transkun은 506개를 맞혔습니다. Basic Pitch 기본 설정은 288개, 최소 음 길이를 35 ms로 줄인 설정은 443개를 맞혔습니다. 두 모델에 같은 음원을 넣었습니다.

같은 에튀드의 **132초 전곡**을 힌트 없이 변환한 결과는 83마디, A4 6쪽입니다. 센서 기준 2,202음과 검출된 2,177음 중 2,172음이 일치했습니다. 타건 F1은 99.20%, 건반을 뗀 시각까지 포함한 F1은 88.42%였습니다.

**환상즉흥곡 Op. 66 전곡 311초**의 타건 F1은 99.77%였습니다. 양손의 분할 리듬과 가까운 마디에서 반복되는 선율을 함께 분석해 초판 첫 16마디의 음높이·박 위치 F1을 79.15%에서 98.87%로 높였습니다. 처음 31초만 입력해도, 전곡을 입력해도 이 구간에서 358개 중 351개가 일치했습니다. 전곡에서는 2,999개 중 2,843개가 일치해 F1이 89.13%에서 94.77%로 올랐습니다. [개발곡과 독립 평가 결과](benchmarks/score-validation.md)

**골드베르크 변주곡 제1변주 YouTube 연주 전체**를 참조 악보 없이 채보해 독립적으로 입력된 Mutopia 판본과 대조했습니다. 1,102개 기보 음 중 1,097개의 음높이와 시작 박이 일치했고, 출력은 1,100개로 F1은 99.64%였습니다. 보정에 쓰지 않은 베토벤 소나타 17번 3악장은 같은 전곡 기보 기준으로 19.22%였으며, 반복을 펼친 연주 순서 기준은 30.66%였습니다. [YouTube 연주와 판본 대조](benchmarks/recording-experiments.md)

0.2 버전의 당시 독립 연주 다섯 곡에서 전곡 음높이·박 위치 F1의 곡별 평균은 **44.07%**였습니다. 같은 녹음의 음높이·실제 타건 시각 F1은 모두 99%를 넘었습니다. 0.3 버전 개발에는 이 다섯 곡의 오류를 활용했으며 새 다섯 곡을 따로 고정해 평가했습니다. [이전 버전의 개별 결과·판본·채점 기준](benchmarks/score-validation.md)

피아노가 단독으로 들리는 연주를 대상으로 합니다. 손 교차, 꾸밈음, 한 손 안의 여러 성부, 루바토, 양손이 다른 분할을 연주하는 구간은 교정이 필요할 수 있습니다. 운지와 프레이징, 추가할 반복 기호는 MusicXML에서 편집할 수 있습니다.

자동 회귀 검사는 `uv run --frozen pytest -q`로 실행합니다.
