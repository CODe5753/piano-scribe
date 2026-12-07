# 실제 피아노 녹음 검증

26작품 28녹음의 같은 기준판을 사용했을 때, 0.5.1의 작품별 평균 F1은 music21 판독 66.41%, PDF 조판 엔진 Verovio 판독 43.29%였다. [시험 범위와 원시 개수](release-051.md)

## 새 레퍼토리로 반복 측정

한 연주의 음원과 독립적으로 입력한 같은 악장의 MusicXML, MXL 또는 KERN 파일이 있으면 목록에 추가해 평가할 수 있다. 목록과 같은 폴더를 기준으로 상대 경로를 적는다. `source`에는 로컬 녹음 또는 YouTube 링크를 쓴다. `work`가 같은 여러 연주는 곡별 평균에서 합쳐 한 곡의 비중을 갖는다.

```json
{
  "recordings": [
    {
      "id": "piano-take-01",
      "work": "내가 평가할 작품과 악장",
      "source": "recordings/take-01.flac",
      "edition": "scores/independent.musicxml"
    }
  ]
}
```

```sh
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 python benchmarks/measure_repertoire.py repertoire.json --output outputs/measure/first
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 python benchmarks/measure_repertoire.py repertoire.json --output outputs/measure/next --baseline outputs/measure/first/summary.json
```

각 실행은 전곡 주 PDF를 열어 확인하고 4분음표의 ±1/16에서 음높이·시작 박을 채점한다. 실패한 변환은 0점으로 남는다. 판본·로컬 음원·출력물의 SHA-256, 녹음별·작품별 평균, 음표 합산 성적이 `summary.json`에 들어간다. 버전 간 변화량은 기준판과 입력을 확인한 쌍에서 계산한다. 로컬 파일은 원음 바이트로, YouTube는 영상 ID와 디코딩한 PCM 해시로 동일성을 확인한다. 같은 영상 ID의 PCM이 달라졌거나 해시가 없으면 각 실행 성적은 남기고 짝비교에서 제외한다. 개인 판본 보관함은 평가에서 격리한다. `--no-reference`를 추가하면 공개 판본을 사용하는 효과도 별도로 비교할 수 있다. 서로 다른 파일이 같은 전사에서 파생됐는지는 판본 출처를 대조해야 한다.

`work_macro_f1`은 music21이 읽은 인쇄 순서의 작품 평균이고, `engraver_work_macro_f1`은 PDF 조판 엔진이 해석한 박을 같은 기준판으로 채점한 작품 평균이다. 녹음별 `engraver.score`에도 맞춘 음표·기준 음표·출력 음표 수가 남는다. PDF를 열지 못하거나 조판기의 박을 읽지 못하면 해당 항목이 0점에 포함된다.

동시에 측정한 건반 센서가 있으면 `"sensor": "recordings/take-01.mid", "sensor_clock": "input"`을 추가한다. 센서가 별도 무손실 원본에 맞춰져 있으면 `"timing_reference": "recordings/master.flac", "sensor_clock": "timing_reference"`를 쓴다. 후자는 파형으로 확인한 구간에서 시작 시각과 시계 비율을 적용해 50ms 이내 타건을 센다. 서로 다른 테이크이거나 중간 편집으로 하나의 비율을 적용할 수 없으면 `clock_unverified`로 기록하고 악보는 그대로 채점한다. [입력 시계·YouTube 고정 시험](field-inputs.md) · [두 실연의 압축·시간축·채널 통제](input-stress.md)

0.3.3에서 실제 전곡 11개의 기본 악보 F1은 곡별 평균 58.78%였다. 이 중 마지막 두 곡을 개발이 끝날 때까지 봉인했다. [11곡과 실제 YouTube 실행](accuracy-upgrade.md) · [마지막 두 곡의 독립 시험](navigation-validation.md) · [앞선 다섯 곡의 첫 시험](catalogue-validation.md) · [앞선 네 곡의 첫 시험](structure-validation.md)

버전 0.2의 결과는 실제 독주 일곱 곡의 개발·독립 검증과 YouTube 링크 실험으로 확인할 수 있다. 아래에는 버전 0.1에서 비교한 모델과 초판 발췌 수치를 보관했다. [일곱 곡의 전곡 검증](score-validation.md) · [YouTube 전곡과 독립 참조 판본](recording-experiments.md)

Saarland Music Data(SMD)의 피아니스트 두 명이 Yamaha Disklavier 그랜드피아노로 연주한 쇼팽 두 곡을 사용했다. 스튜디오 마이크 녹음으로 악보를 생성한 뒤, 건반 센서에 기록된 MIDI로 음 검출을 측정했다. 생성된 MusicXML의 박 위치·보표·음가는 쇼팽 연구소의 디지털 초판과 별도로 대조했다. 두 곡 모두 프로그램에 템포나 박자표를 입력하지 않았다. [SMD 녹음 및 동기화 방법](https://www.audiolabs-erlangen.de/resources/MIR/SMD/midi) · [쇼팽 연구소 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions)

전곡의 기보 정확도, 센서와 판본 사이에서 발생하는 오차, 개발에 쓰지 않은 세 곡과 후속 두 곡의 검증 결과는 [악보 독립 검증](score-validation.md)에 정리했다.

## 음 검출

각 곡의 처음 31초를 변환하고, 첫 30초에 시작한 음을 채점했다. 마지막 1초는 경계에 걸친 음의 릴리스를 검출하는 데 사용했다. 화음은 구성음마다 센다. Étude의 30초에는 초당 평균 17.03음, 가장 조밀한 1초에 26음, 동시에 눌린 건반 최대 7개가 있었다. Fantaisie-Impromptu는 각각 14.33음, 24음, 4개였다.

| 곡과 전사 모델 | 기준 음 | 검출 음 | 음높이·시작 일치 | 정밀도 | 재현율 | F1 | 릴리스까지 포함한 F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Étude op. 10 no. 4 · Transkun V2 | 511 | 509 | 506 | 99.41% | 99.02% | 99.22% | 91.18% |
| 같은 녹음 · Basic Pitch 기본값 | 511 | 320 | 288 | 90.00% | 56.36% | 69.31% | 15.16% |
| 같은 녹음 · Basic Pitch 최소 길이 35ms | 511 | 549 | 443 | 80.69% | 86.69% | 83.58% | 38.11% |
| Fantaisie-Impromptu op. 66 · Transkun V2 | 430 | 427 | 426 | 99.77% | 99.07% | 99.42% | 87.51% |
| 같은 녹음 · Basic Pitch 기본값 | 430 | 356 | 266 | 74.72% | 61.86% | 67.68% | 6.36% |
| 같은 녹음 · Basic Pitch 최소 길이 35ms | 430 | 524 | 352 | 67.18% | 81.86% | 73.79% | 22.01% |

음높이가 같은 MIDI 건반이고 시작 시각이 ±50ms 안에 들 때만 일대일로 짝지었다. 릴리스 점수는 건반을 뗀 시각에도 허용 오차를 적용한다. 허용 오차는 기준 음길이의 20%와 50ms 중 큰 값이다. 양쪽 MIDI의 타임라인은 그대로 평가했다. [mir_eval의 최대 매칭 및 오차 기준](https://mir-eval.readthedocs.io/latest/api/transcription.html)

Étude는 **132초 전곡**도 WAV부터 별도로 변환했다. 센서 기록 2,202음 중 2,172음을 정확히 검출했고, 검출한 음은 총 2,177개였다. 전곡 정밀도는 99.77%, 재현율은 98.64%, F1은 99.20%였다. 건반 릴리스까지 포함하면 1,936음이 일치해 F1은 88.42%였다. Apple M4 Mac mini에서 입력 처리·전사·기보·PDF 조판에 약 40초가 걸렸고, 83마디에 A4 6쪽이 생성됐다. 첫 16개 온마디의 악보 대조 결과는 발췌 실험과 같았다.

Fantaisie-Impromptu **311초 전곡**에서는 기준 3,013음과 검출 3,001음 가운데 3,000음이 일치했다. 전곡 타건 F1은 99.77%, 릴리스 포함 F1은 82.54%다. 악보는 138마디였으며, 첫 16마디의 음높이·박 위치 F1은 발췌 실험과 같은 79.15%였다. 이 두 연주는 리듬 보정 개발에도 사용했다.

## 악보 표기

두 악보의 첫 어택을 0박에 맞추고 4분음표를 1박으로 세었다. 음높이와 악보상 시작 위치가 ±1/16박 안에서 일치해야 한 쌍으로 인정했다. 악보의 시간축은 늘이거나 줄이지 않았다. 아래의 긴 구간은 두 곡 모두 첫 16개 온마디이며, Étude에는 앞의 한 박 여린내기를 함께 포함한다. 이 두 발췌는 개발 중 기보 오류를 찾아 수정할 때도 사용했으므로, 표는 이 녹음에서 재현한 결과를 보여준다.

| 비교 구간 | 초판 음 / 출력 음 | 음높이·박 위치 일치 | F1 | 같은 보표 | 같은 음가¹ |
| --- | ---: | ---: | ---: | ---: | ---: |
| Étude 여린내기와 온마디 2개 | 59 / 59 | 59 | 100.00% | 59 / 59 | 58 / 59 |
| Étude 여린내기와 온마디 16개 | 458 / 436 | 429 | 95.97% | 425 / 429 | 421 / 426 |
| Fantaisie-Impromptu 1–7마디 | 108 / 103 | 83 | 78.67% | 83 / 83 | 78 / 81 |
| Fantaisie-Impromptu 1–16마디 | 358 / 352 | 281 | 79.15% | 281 / 281 | 273 / 279 |

¹ 음높이와 박 위치가 일치하며 양쪽 모두 붙임줄이 없는 어택을 분모로 삼았다. 보표는 초판에 적힌 위치를 비교한 값이다. 실제 손가락·손 배정은 센서로 관측하지 않았다.

Fantaisie-Impromptu 31초에서 전사된 서스테인 구간 30개가 MusicXML의 시작·종료 30쌍과 조판 단계의 페달·해제 기호 30쌍으로 이어졌다. PDF를 이미지로 렌더링해 보표 아래의 페달 기호도 확인했다. 이 개수는 모델이 검출한 페달 정보가 악보까지 전달되는지 검사한 값이다.

Étude의 출력은 4/4, 네 개의 샵, 한 박의 여린내기를 재현했다. Fantaisie-Impromptu는 2/2와 네 개의 샵을 재현했다. 제5마디의 오른손 15음은 초판처럼 16분음표로 적혔다. 왼손의 셋잇단음표는 첫 16마디에 초판 169개, 출력 149개였고 제5마디 앞부분의 리듬도 달랐다. 제6마디의 첫 오른손 어택은 초판보다 16분음표 하나 뒤에 놓였다. 실연과 첫 판본 자체의 차이도 악보 대조 수치에 영향을 줄 수 있다. [Étude 프랑스 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/010-1b-Sm-004.krn) · [Fantaisie-Impromptu 독일 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/066-1-Sam.krn)

## 재현

프로젝트 루트에서 실행한다. 준비 명령이 해당 곡의 원본 WAV, MIDI 및 디지털 초판만 내려받아 SHA-256을 검증한다. 3.2GB ZIP은 HTTP Range로 필요한 항목만 읽는다. 최초 실행에 인터넷 연결이 필요하다.

```sh
uv run benchmarks/smd.py --piece etude prepare .benchmark-cache/smd
uv run --frozen piano-scribe .benchmark-cache/smd/etude-opening.wav --no-reference --title etude -o outputs/benchmarks
uv run benchmarks/smd.py --piece etude evaluate .benchmark-cache/smd outputs/benchmarks/etude

uv run benchmarks/smd.py --piece impromptu prepare .benchmark-cache/smd
uv run --frozen piano-scribe .benchmark-cache/smd/impromptu-opening.wav --no-reference --title impromptu -o outputs/benchmarks
uv run benchmarks/smd.py --piece impromptu evaluate .benchmark-cache/smd outputs/benchmarks/impromptu
```

같은 제목을 다시 변환하면 새 폴더가 생긴다. 그때는 `evaluate`의 마지막 인수에 CLI가 출력한 PDF의 폴더를 지정한다.

YouTube 입력부터 PDF 저장까지는 키미코 이시자카가 직접 연주한 바흐 골드베르크 변주곡 첫 변주 영상으로 확인했다. 공개 중인 영상을 가져와 111초 전체를 변환한다. [OpenGoldberg 공식 영상](https://www.youtube.com/watch?v=8c8Bn0T4RFo)

```sh
uv run --frozen piano-scribe 'https://youtu.be/8c8Bn0T4RFo' --no-reference -o outputs/youtube
```

전곡의 모든 MIDI 어택을 채점하려면 준비한 원본 스테레오 WAV와 `--full`을 사용한다. 이 명령은 같은 초판의 고정 구간과 전곡 기보 점수를 함께 출력한다.

```sh
uv run --frozen piano-scribe .benchmark-cache/smd/Chopin_Op010-04_007_20100611-SMD.wav --no-reference --title etude-full -o outputs/benchmarks
uv run benchmarks/smd.py evaluate --full .benchmark-cache/smd outputs/benchmarks/etude-full
uv run --frozen piano-scribe .benchmark-cache/smd/Chopin_Op066_006_20100611-SMD.wav --no-reference --title impromptu-full -o outputs/benchmarks
uv run benchmarks/smd.py --piece impromptu evaluate --full .benchmark-cache/smd outputs/benchmarks/impromptu-full
```

비교 실험은 Spotify가 배포한 Basic Pitch 0.4.0의 CPU ONNX 모델을 사용했다. 같은 녹음에 대해 기본 최소 음길이 127.70ms와 35ms 두 조건으로 MIDI를 생성하고, 위와 같은 코드로 채점한다. [Basic Pitch 소스](https://github.com/spotify/basic-pitch) · [배포 버전](https://pypi.org/project/basic-pitch/0.4.0/)

```sh
uv run benchmarks/basic_pitch_baseline.py .benchmark-cache/smd/etude-opening.wav .benchmark-cache/basic
uv run benchmarks/smd.py evaluate .benchmark-cache/smd .benchmark-cache/basic/basic-pitch-default.mid
uv run benchmarks/smd.py evaluate .benchmark-cache/smd .benchmark-cache/basic/basic-pitch-35ms.mid
```

Fantaisie-Impromptu는 `impromptu-opening.wav`와 별도 출력 폴더를 사용하고, 채점할 때 `benchmarks/smd.py --piece impromptu evaluate`를 지정한다.

## 데이터 출처

- 녹음과 건반 MIDI는 Saarland Music Data 2.1의 23번과 34번 자료다. 원 출처는 Meinard Müller, Verena Konz, Wolfgang Bogler, Vlora Arifi-Müller의 *Saarland Music Data (SMD)*, ISMIR Late-Breaking and Demo Session, 2011이다. CC BY-NC-SA 3.0 조건으로 제공된다. 이 벤치마크는 해당 녹음의 시작 31초를 모노로 변환한다. [SMD 릴리스](https://doi.org/10.5281/zenodo.24585449) · [데이터 라이선스](https://creativecommons.org/licenses/by-nc-sa/3.0/)
- 디지털 악보 출처는 *First Editions of Fryderyk Chopin's Music*, Copyright 2017–2021 The Fryderyk Chopin Institute다. [연구소](https://nifc.pl) · [Chopin Scores](https://chopinscores.org) · [소스 저장소](https://github.com/pl-wnifc/humdrum-chopin-first-editions) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
