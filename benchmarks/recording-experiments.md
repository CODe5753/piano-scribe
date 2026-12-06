# 실제 YouTube 연주와 참조 판본 실험

## 골드베르크 제1변주 전곡

키미코 이시자카의 공식 영상에서 111초 전체를 내려받아 PDF, MusicXML, MIDI까지 생성했다. 이 영상은 이전부터 입출력 검증에 사용했다. 정확도 비교용 악보는 JD Erickson이 Bach-Gesellschaft판을 입력한 Mutopia 980이다. 3/4박자 16마디씩 두 구간을 각각 두 번 연주하도록 명시되어 있어, 배포 MIDI의 기보 음 551개를 그 순서로 펼친 1,102개와 대조했다. 첫 타건을 맞춘 뒤 같은 음높이와 4분음표의 ±1/16 이내의 박 위치를 일대일로 채점했다. [공식 영상](https://www.youtube.com/watch?v=8c8Bn0T4RFo) · [Mutopia 원전, LilyPond와 MIDI](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=980)

| 입력 | 출력 음표 | 일치 | 정밀도 | 재현율 | F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| YouTube 링크만, 자동 채보 | 1,100 | 1,097 | 99.73% | 99.55% | 99.64% |
| 같은 링크와 Open Goldberg판 참조 | 1,104 | 1,099 | 99.55% | 99.73% | 99.64% |

자동 채보는 채점용 악보와 참조 악보를 읽지 않았다. 참조 실험에는 Werner Schweer가 편집하고 피아니스트가 검토한 Open Goldberg판의 Noctave MusicXML을 사용했다. 1,100회 타건 중 1,097회를 그 판본에 정렬했다. 연주에만 있는 세 음은 남겼고 한 건반을 두 성부로 표기한 네 곳을 복원했다. 두 PDF 모두 64마디, A4 3쪽이다. 이 녹음에는 독립적인 건반 센서 정답이 없어 페달·릴리스와 연주 타건 자체의 정확도는 측정하지 않았다. [Open Goldberg 원본 프로젝트](https://opengoldbergvariations.org/) · [평가와 별개로 입력한 참조 파일 출처](https://noctavepiano.com/en/sheet-music/bach-goldberg-variation-1/)

다음 명령으로 프로젝트 루트에서 재현한다. 참조 MusicXML의 SHA-256은 `fda734ad516a755743ce8afb8a4e8b5500c56d6a220526ccfb393d577edf1123`이고, 채점 스크립트는 Mutopia MIDI의 SHA-256을 확인한다.

```sh
mkdir -p .benchmark-cache/editions
curl -fL https://www.mutopiaproject.org/ftp/BachJS/BWV988/bwv-988-v01/bwv-988-v01.mid -o .benchmark-cache/editions/mutopia.mid
curl -fL https://noctavepiano.com/partitions/bach-goldberg-variation-1/bach-goldberg-variation-1.mxl -o .benchmark-cache/editions/open-goldberg.mxl
uv run --frozen piano-scribe 'https://youtu.be/8c8Bn0T4RFo' --no-reference -o outputs/check --title bach-blind
uv run --frozen piano-scribe 'https://youtu.be/8c8Bn0T4RFo' --reference .benchmark-cache/editions/open-goldberg.mxl -o outputs/check --title bach-reference
uv run benchmarks/goldberg.py .benchmark-cache/editions/mutopia.mid outputs/check/bach-blind/score.musicxml outputs/check/bach-reference/score.musicxml
```

## 쇼팽 에튀드의 서로 다른 성부

SMD Op. 10 No. 4 전곡 음원을 입력하고 ASAP v1.1에서 별도로 배포한 MusicXML을 참조로 주었다. 채점에는 기존과 같은 쇼팽 연구소 프랑스 초판 Humdrum을 사용했다. 검출한 2,177회 타건을 보존하고 두 성부가 공유하는 건반에 음표 31개를 추가로 표기했다. 판본과 정렬되지 않은 실제 타건 26회도 출력했다. [참조 MusicXML](https://github.com/fosfrancesco/asap-dataset/blob/fad8d1e8078d0ae47ad2f280b5d022bd2de24784/Chopin/Etudes_op_10/4/xml_score.musicxml) · [채점용 프랑스 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/010-1b-Sm-004.krn)

| 구간 | 초판의 음표 | 출력 음표 | 일치 | 참조 사용 F1 | 자동 채보 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 여린내기와 첫 16개 온마디 | 458 | 455 | 448 | 98.14% | 95.97% |
| 전곡 | 2,242 | 2,208 | 2,162 | 97.17% | 93.05% |

전곡 전체가 맞아야 참조 모드가 작동한다. 각 구간에서 한쪽에만 있는 음이 많은 경우, 다른 곡인 경우, 같은 음열에 상충하는 박자를 가진 두 판본이 동시에 발견된 경우에는 자동 채보로 돌아간다. 사용한 판본 경로와 겹침·추가·생략된 음 수는 `report.json`에 기록된다. 기보 음과 물리적 타건의 차이는 원자료의 음표 두 개와 건반 센서 시각까지 확인했다. [다섯 작품, 기준 판본과 상한 분석](score-validation.md)

## 환상즉흥곡의 독립 판본

같은 SMD 전곡 WAV에 Guy D. Lederfein이 입력한 Scholtz/Peters판에서 유래한 Noctave의 CC0 MusicXML을 제공했다. 정답용 악보는 앞서 사용한 쇼팽 연구소의 독일 초판이다. 프로그램은 타건 3,001회 중 2,955회를 Scholtz판에 정렬하고, 연주에만 있는 46회도 적었다. 두 성부가 공유한 건반에 음표 21개를 더 표기해 최종 PDF는 3,022음, 10쪽이었다. [참조 판본 계보와 수정 기록](https://noctavepiano.com/en/sheet-music/chopin-fantaisie-impromptu-op66/) · [채점용 독일 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/066-1-Sam.krn)

| 구간 | 초판의 음표 | 출력 음표 | 일치 | 참조 사용 F1 | 자동 채보 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 첫 16마디 | 358 | 352 | 351 | 98.87% | 98.87% |
| 전곡 | 2,999 | 3,022 | 2,954 | 98.12% | 94.77% |

처음에는 가장 긴 공통 음열부터 연결해 타건 2,591회만 판본에 정렬했다. 음열 전체에서 삽입·삭제·교체 수가 최소가 되는 정렬을 구한 뒤 주변 박을 다시 추정하면 2,955회가 연결됐다. 두 방식 모두 같은 음높이끼리 한 번씩 대응시켰다. 참조 악보 없이 평가할 때는 이 과정이 실행되지 않는다. [RapidFuzz의 Levenshtein 연산](https://rapidfuzz.github.io/RapidFuzz/Usage/distance/Levenshtein.html)

```sh
curl -fL https://noctavepiano.com/partitions/chopin-fantaisie-impromptu-op66/chopin-fantaisie-impromptu-op66.mxl -o .benchmark-cache/editions/scholtz-op66.mxl
uv run benchmarks/smd.py --piece impromptu prepare .benchmark-cache/smd
uv run --frozen piano-scribe .benchmark-cache/smd/Chopin_Op066_006_20100611-SMD.wav --reference .benchmark-cache/editions/scholtz-op66.mxl -o outputs/check --title op66-reference
uv run benchmarks/smd.py --piece impromptu evaluate --full .benchmark-cache/smd outputs/check/op66-reference
```

## 음 검출을 바꾸었을 때의 악보

Transkun의 음 하나를 채택하는 사전 점수에 0, 1, 2, 3을 더하는 비교와, 16초 분석 창을 8초 또는 5초씩 움직이는 비교를 두 쇼팽 발췌에 적용했다. 에튀드 첫 30초에서 8초 간격과 기본 사전 점수는 511회 중 506회를 맞히고 509회를 출력했다. 점수에 3을 더하면 509회를 맞혔으나 533회를 출력해 F1은 99.22%에서 97.51%로 떨어졌다. 같은 조건으로 환상즉흥곡에서는 참양성이 증가하지 않았다.

별도로 8초 간격 분석 창의 중앙에서 시작하는 음만 고르는 방법도 전곡에 적용했다. 두 곡 타건 F1은 99.29%, 99.82%였다. 이 MIDI를 기존 버전 `0bc688a`의 기보기에 넣으면 전곡 **악보** F1은 에튀드 93.05%에서 89.88%, 환상즉흥곡 89.13%에서 24.00%로 떨어졌다. 타건 몇 개와 미세한 타이밍 변화가 후단의 박 추정에 미치는 영향까지 확인한 뒤 배포용 음 검출 설정을 유지했다. Kong 모델을 추가한 교차 검출과 독립 기보기 세 종의 결과도 남겼다. [건반 검출 조건별 비교](alternative_acoustic.md) · [악보 엔진 비교](alternative_scores.md)

```sh
uv run --frozen python benchmarks/acoustic_trials.py .benchmark-cache/smd/etude-opening.wav .benchmark-cache/smd/Chopin_Op010-04_007_20100611-SMD.mid .benchmark-cache/priors --seconds 30 --bias 0 1 2 3 --hop 8 5
uv run --frozen python benchmarks/acoustic_trials.py .benchmark-cache/smd/Chopin_Op010-04_007_20100611-SMD.wav .benchmark-cache/smd/Chopin_Op010-04_007_20100611-SMD.mid .benchmark-cache/center --center --bias 0 1 --hop 8
```
