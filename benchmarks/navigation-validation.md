# 인쇄된 되돌이표 처리 후 독립 전곡 시험

2026년 12월 7일 01시 49분 22초 KST에 새 SMD 작품 두 개, 채점판, 차단 원칙, 지표를 SHA-256 `c8f0483bd5614810ba10f6960629a7be86c3bf450edb18f7a51d31c833ae1b40`로 고정했다. 제목을 공개하기 전에 저장소 커밋 `f12a4b5`에 이 해시를 기록했다. 쇼팽 폴로네즈 Op.26 No.1은 앞 시험 결과를 본 뒤 되돌이표 처리를 개발하는 데 쓴 작품이므로 아래 두 곡의 독립 표본에서 제외했다. [사전등록 원문](lockbox-navigation-2026-12-07.json) · [음원·판본 해시와 계보 차단 목록](navigation-cases.json)

## 전곡 WAV에서 나온 PDF

운영판 `701b6d1`의 새 두 곡 기본 악보는 **곡별 평균 58.55%, 음표 합산 46.81%**였다. 계보 차단 후에는 **곡별 평균 16.47%, 음표 합산 17.06%**였다. 두 조건에서 각 2개의 PDF를 생성했고 99%에 도달한 작품은 없었다. 0.3.2와 0.3.3에서 각각 실제 전체 WAV 두 개를 처리했다. 운영판·기본/차단 조건·작품을 조합해 만든 PDF 8개의 모든 페이지를 검사했고 0.3.3 기본 PDF 두 개의 첫 페이지를 이미지로 렌더링해 인쇄된 보표·음표·페달도 확인했다.

| 작품 | 센서 타건 F1 | 기본 악보 F1 | 기본 정답 / 출력 / 일치 | 계보 차단 F1 | 차단 정답 / 출력 / 일치 | 기본 / 차단 쪽수 |
|---|---:|---:|---:|---:|---:|---:|
| 쇼팽 녹턴 Op.48 No.1 | 96.93% | 18.52% | 3,124 / 2,709 / 540 | 18.52% | 3,124 / 2,709 / 540 | 6 / 6 |
| 브람스 발라드 Op.10 No.1 | 99.11% | 98.59% | 1,599 / 1,588 / 1,571 | 14.43% | 1,599 / 1,617 / 232 | 4 / 4 |

| 커밋 및 조건 | 정답 / 출력 / 일치 | 곡별 평균 F1 | 음표 합산 F1 | 99% 이상 |
|---|---:|---:|---:|---:|
| `6af31be` 0.3.2 기본 | 4,723 / 4,297 / 2,111 | 58.55% | 46.81% | 0/2 |
| `701b6d1` 0.3.3 기본 | 4,723 / 4,297 / 2,111 | 58.55% | 46.81% | 0/2 |
| `6af31be` 0.3.2 계보 차단 | 4,723 / 4,326 / 772 | 16.47% | 17.06% | 0/2 |
| `701b6d1` 0.3.3 계보 차단 | 4,723 / 4,326 / 772 | 16.47% | 17.06% | 0/2 |
| 음향 검출과 독립 센서 | 4,506 / 4,326 / 4,316 | 98.02% | 97.74% | 1/2 |

쇼팽은 자동 검색이 후보 1개를 찾고 전곡 정렬에서 승인하지 않아 직접 채보했다. 차단에서는 후보 0개로 같은 악보가 나왔다. 실제 타건 2,862개 중 2,700개를 검출했고 검출 2,709개 중 9개가 센서와 일치하지 않았다. 브람스는 기본 상태에서 계보가 같은 Noctave가 선택됐다. 이 파일을 제외하면 후보가 없어 4쪽의 직접 채보 악보를 만들었다. 실험용 PDF는 각각 `outputs/fifth-v033-freeze-default/Case 1/score.pdf`, `Case 2/score.pdf`에 있다. 계보 차단본은 `outputs/fifth-v033-freeze-masked` 하위에 있다. 모든 실험에서 연습용 PDF는 생성되지 않았다.

'기본'에는 연주의 이름을 지운 WAV 파일과 출력용 제목 `Case 1`, `Case 2`만 입력했다. '계보 차단'은 사용자 가이드 보관함을 비운 뒤 같은 WAV에서 얻은 음향 MIDI를 다시 읽고, 아래에 공개한 같은 계보의 검색 판본을 제외했다. 두 운영판 모두 원음이 생성한 MIDI의 SHA-256은 녹음별로 동일했다. 1차 지표는 첫 타건만 맞추고 정답과 같은 음높이가 4분음표의 ±1/16 이내에서 시작하는지를 일대일 비교했다. 음향 타건의 50ms F1은 독립 센서 MIDI로 따로 계산했다. 프로그램이 중단되어 악보를 낼 수 없는 경우 정답은 유지하고 출력과 일치를 0으로 계산한다. [채점 코드](catalogue_evaluation.py) · [개별 카운트, 파일 SHA 및 실행 시간](navigation-results.json)

## 판본과 검증

- **쇼팽 녹턴 Op.48 No.1, 432초.** 폴란드 쇼팽 연구소(NIFC)가 입력한 파리 M. Schlesinger 초판을 사용했다. 입력자 Mateusz Mrugas, 2018년 재교정자 Wojciech Jakubiak-Danek이 원본 파일에 기재돼 있다. Humdrum 원문에서 공격 3,124개, 장식음 40개, 이어진 붙임줄 음 38개를 확인했다. 음높이가 기록된 쉼표 41개를 제외했다. 원문, Verovio, music21의 공격 수가 같다. Noctave 검색 판본은 NIFC가 입력한 별도 독일 Breitkopf & Härtel 초판을 변환했다. 인쇄 원본은 다르지만 같은 디지털 사업의 영향을 보수적으로 제외했다. [파리 초판 기보](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/048_1-1a-Sm-001.krn) · [검색 판본의 계보와 CC BY 4.0 표기](https://noctavepiano.com/en/sheet-music/chopin-nocturne-op48-1/)
- **브람스 발라드 Op.10 No.1 ‘Edward’, 302초.** Derek Benton의 PDMX/MuseScore #6348501 전곡, 2보표 73마디, CC0 입력이다. 원 MusicXML의 1,690개 음두에서 장식음 36개와 연결된 음 55개를 제외한 1,599개가 Verovio 및 music21과 일치했다. Noctave가 같은 #6348501 입력을 사용했음을 명시했으므로 해당 파일을 계보 차단 조건에서 제외했다. 음원·센서 MIDI와 출판 입력의 기원은 서로 다르다. [채점 판본 및 원본 MXL](https://scorebase.org/scores/123215) · [PDMX 공식 데이터](https://zenodo.org/records/15571083) · [검색 판본이 밝힌 원본](https://noctavepiano.com/en/free-library/brahms-ballades-op-10-no-1/)

두 판본끼리 직접 비교한 보조 수치는 쇼팽 977/3,124/3,127, F1 31.26%였다. 디지털 파리판의 순서상 41·42·45번째 마디는 각각 2.75박, 46번째는 3박이다. 독일판을 바탕으로 한 Noctave 변환본에서는 이 네 곳이 각각 2박이라 뒤에서 3.25박 차이가 누적됐다. 원시 `**kern`의 41번째 마디에는 8분음표 위치 한 개와 16분음표 위치 아홉 개가 명시돼 있다. 두 판본의 81개 마디 시작을 각각 맞춘 진단값은 2,960개 일치, F1 94.70%다. 브람스도 같은 디지털 계보지만 실제 배포 파일끼리 음표가 4개 달랐다. 1,595/1,599/1,595로 F1 99.87%였다. 이 숫자들은 프로그램이 만든 악보의 성적과 분리해 기록했다.

센서 타건을 하나씩 보존하면서 모든 음의 시간을 자유로이 배치하는 음높이 상한은 쇼팽 94.32%, 브람스 98.00%다. 판본이나 연주에만 등장하는 음으로 이 상한이 낮아질 수 있다.

## 앞서 공개한 네 곡의 재확인

0.3.3의 되돌이표 개발에 쓰인 쇼팽 폴로네즈의 기본 F1은 9.06%에서 33.19%가 됐다. 다른 세 곡은 사전등록된 음향 MIDI를 0.3.3에서 기본 모드로 다시 조판했다. 하이든은 105/3,311/4,501, 13쪽, 직접 채보였다. 바흐 BWV 888은 749/753/754, 2쪽, 자동 검색 판본을 사용했다. 라벨은 73/4,308/3,919, 13쪽, 직접 채보였다. 세 곡 모두 0.3.2에 비해 모드·음표 수·일치 수·쪽수가 유지됐다. 파일은 `outputs/fourth-v033-freeze-default-replay/Case 2`부터 `Case 4`까지다. [앞 네 곡의 원래 고정 성적](structure-validation.md) · [폴로네즈 개발 시험과 첫 방문 연습보](printed-returns.md)

두 작품은 이 프로그램의 과거 검증·개발에 쓰지 않았다. 브람스는 새 작곡가이며 쇼팽은 이전과 다른 작품이다. 두 녹음은 모두 기존 시험과 같은 Saarland 피아노 녹음실의 Disklavier 실연이므로 녹음 환경이나 상용 음향 모델의 학습자료까지 분리된 시험이라고 추론할 수 없다. [SMD 원음·센서·이용 조건](https://zenodo.org/records/24585449)

## 재현

```sh
uv run benchmarks/catalogue_cases.py .benchmark-cache/fifth-lockbox --manifest benchmarks/navigation-cases.json
mkdir -p .benchmark-cache/repro-701b6d1
git archive 701b6d1 src | tar -x -C .benchmark-cache/repro-701b6d1
export PYTHONPATH="$PWD/.benchmark-cache/repro-701b6d1/src"
uv run --frozen python -m piano_scribe.cli .benchmark-cache/fifth-lockbox/w1.wav --title 'Case 1' -o outputs/repro-navigation
uv run --frozen python benchmarks/masked_catalogue.py .benchmark-cache/fifth-lockbox/mask-1.json 'outputs/repro-navigation/Case 1/performance.mid' --title 'Case 1' -o outputs/repro-navigation-masked
uv run benchmarks/catalogue_evaluation.py --save outputs/repro-navigation-case1.json score .benchmark-cache/fifth-lockbox/w1.krn 'outputs/repro-navigation/Case 1' --sensor .benchmark-cache/fifth-lockbox/w1.mid --native-humdrum --playback
```

브람스는 입력명을 `w2.wav`, `w2.mid`, `w2.mxl`, `mask-2.json`으로 바꿔 같은 명령을 실행한다. 동결된 0.3.2 기준판 재실행에는 `6af31be`를 사용한다. 원음·판본·오디오 모델 가중치는 검증용 Git 파일에 포함하지 않았다.
