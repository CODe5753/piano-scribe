# 악보 검색을 포함한 전곡 독립 시험

2026년 12월 7일에 곡과 채점 방식을 먼저 봉인하고, 프로그램 개발에 사용하지 않은 실제 피아노 전곡 5개를 시험했다. 동결된 `539c552`의 자동 검색은 출판 악보 음높이·박 위치 기준 **곡별 평균 F1 63.26%**, 전체 음표 합산 **43.14%**를 기록했다. 다섯 녹음의 타건 검출은 각각 평균 **99.42%**, 합산 **99.38%**였다. [사전등록](lockbox-catalogue-2026-12-07.json) · [원시 수치와 판본 해시](catalogue-results.json)

## 전체 결과

첫 실음을 맞춘 뒤, 출판 악보의 각 음에 같은 음높이이면서 시작 박 오차가 4분음표의 1/16 이내인 출력 음 하나를 대응시켰다. 전체 템포 보정과 개별 마디 정렬은 적용하지 않았다. 장식용 작은음표와 붙임줄 뒤쪽 음은 제외하고 같은 음의 서로 다른 성부는 세었다. 주 지표는 모든 인쇄 마디를 한 번씩 읽는다. 타건 지표는 SMD의 피아노 건반 센서와 출력 MIDI의 음높이와 시작 시각을 50ms 이내에서 비교한다. 두 지표 모두 일대일 매칭이고, 곡별 평균과 음표 수 합산은 반올림 전 개수에서 계산했다.

| 전곡 | 초 | 센서 타건 F1 | 기준판·새판 악보 검색 끔 | 새판 기본 / 계보 차단 | 출판 / 출력 / 일치 | 기본 PDF |
|---|---:|---:|---:|---:|---:|---:|
| 쇼팽 에튀드 Op.10 No.3 | 287.0 | 98.41% | 56.36% | 95.04% | 1,925 / 1,846 / 1,792 | 4쪽 |
| 쇼팽 전주곡 Op.28 No.4 | 119.0 | 99.75% | 97.74% | 96.73% | 598 / 595 / 577 | 1쪽 |
| 바흐 푸가 BWV 875 | 119.0 | 99.94% | 3.50% | 99.50% | 800 / 800 / 796 | 2쪽 |
| 베토벤 소나타 17번 2악장 | 507.1 | 99.34% | 18.61% | 18.61% | 1,599 / 1,658 / 303 | 6쪽 |
| 모차르트 12변주곡 K.265 | 479.0 | 99.65% | 6.40% | 6.40% | 3,174 / 4,172 / 235 | 12쪽 |

| 운용 조건 | 곡별 평균 F1 | 음표 합산 F1 | 일치 / 출판 / 출력 | 99% 이상인 곡 |
|---|---:|---:|---:|---:|
| `6fc1a31` 검색 끔 | 36.52% | 25.68% | 2,199 / 8,096 / 9,027 | 0/5 |
| `539c552` 검색 끔 | 36.52% | 25.68% | 2,199 / 8,096 / 9,027 | 0/5 |
| `539c552` 기본 자동 검색 | 63.26% | 43.14% | 3,703 / 8,096 / 9,071 | 1/5 |
| `539c552` 정답 판본과 그 파생본 차단 | 63.26% | 43.14% | 3,703 / 8,096 / 9,071 | 1/5 |

같은 스튜디오의 실제 Disklavier WAV를 첫 단계부터 변환했다. 파일명은 `w1.wav` 등으로 바꾸고, 출력 제목으로 `Case 1` 등을 줬다. 기준판과 새판 기본 모드가 생성한 `performance.mid`의 SHA-256은 다섯 곡 모두 바이트 단위로 일치했다. 새판의 검색 끔·계보 차단은 이 MIDI로 같은 CLI의 조판까지 실행했다. 총 20개 PDF에서 모든 페이지의 내용 스트림을 열었고 기본 출력 다섯 개의 첫 페이지를 별도로 이미지로 렌더링하여 악보가 그려지는지 확인했다. 채점표는 손가락 번호, 심미적 조판, 음가 정확도나 연주자의 독보 평가를 측정하지 않는다. 베토벤 17번의 다른 악장은 이전 개발 자료에 있었다. 연주자 또는 모델 학습 데이터 단위의 비중복성은 검증하지 않았다. [녹음 및 CC BY-NC-SA 3.0 이용 조건](https://zenodo.org/records/24585449)

## 채점 악보와 검색 악보의 계보

- **Op.10 No.3**의 정답은 NIFC가 입력한 1833년 파리 슐레징거 초판이다. 동일한 `.krn`의 개정 MXL을 배포하는 Noctave 항목을 차단했다. 두 실행 모두 ASAP의 별도 MuseScore #121437 입력을 택했다. `music21`이 원본의 강약 표기 처리에서 중단되고 강약을 뺀 대안에서도 왼손 성부가 빠졌다. Verovio의 네이티브 Humdrum 리더로 읽은 결과 1,963개 기보 음에서 장식음 13개와 붙임줄 후속음 25개를 제외한 1,925개 세기가 원본 `**kern` 토큰과 일치했다. [파리 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/010-1b-Sm-003.krn) · [ASAP 별도 입력](https://github.com/fosfrancesco/asap-dataset/blob/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Chopin/Etudes_op_10/3/xml_score.musicxml)
- **Op.28 No.4**의 정답은 NIFC의 독일 초판이다. 선택된 Noctave 자료는 Magnus Lewis-Smith가 1879년 페터스판을 독립 입력한 Mutopia 악보를 이용했다. 자동 검색 사용 시 일치 음이 583개에서 577개로 줄었다. [독일 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/028-1-BH-004.krn) · [검색 판본과 출처](https://noctavepiano.com/en/sheet-music/chopin-prelude-op28-4/)
- **BWV 875**의 정답은 Kyle Rother가 1866년 Bach-Gesellschaft 인쇄본에서 직접 입력한 UCT 푸가다. UCT 입력의 음높이와 박을 LilyPond의 기보 MIDI와 검증했고 카탈로그의 같은 파일을 차단했다. 두 실행 모두 별도 ASAP/MuseScore #1107771을 선택했다. ASAP 입력의 역사적 바탕 판본은 확인되지 않았다. [UCT 원본 및 CC BY 4.0](https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93) · [ASAP 악보](https://github.com/fosfrancesco/asap-dataset/blob/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Bach/Fugue/bwv_875/xml_score.musicxml)
- **베토벤 17번 2악장**의 정답은 DCML에서 배포한 103마디 음표 테이블이다. 원시 1,669개에서 작은음표 28개·붙임줄 후속음 42개를 제외했다. MuseScore 4.7.8로 독립 내보낸 MusicXML의 음높이·박 1,599개와 모두 일치했다. 223개 화성 분석 기호는 건반 공격이 아니다. 프로그램은 ASAP와 Stelios Samelis의 Mutopia 판본이 제시한 박 위치가 달라 검색을 포기했다. 후보 하나를 강제로 지정하는 별도 진단에서 Mutopia는 6쪽 PDF와 7.08%를 냈고, ASAP는 94마디의 음가를 MusicXML로 내보내는 과정에서 중단됐다. 이 둘은 자동 검색 평균에 넣지 않았다. [DCML 원본](https://github.com/DCMLab/beethoven_piano_sonatas/blob/ea7181bff88abc8713257234f7ec4033178c57a9/notes/17-2.notes.tsv) · [Mutopia 출판 계보](https://www.mutopiaproject.org/cgibin/piece-info.cgi?id=1510)
- **모차르트 K.265**의 사전등록 1순위 NMA에서는 전자악보 대신 PDF를 확보했다. 사전등록 대안인 CC BY 4.0 Noctave MusicXML은 CC0 MuseScore #5848442 입력과 1878년 Breitkopf 판본에서 왔다. 해당 계보를 차단하자 전체 연주와 대응하는 카탈로그 후보가 0개였다. 기본 모드에서도 유일한 카탈로그 후보가 전체 연주와 맞지 않아 기보를 직접 추정했다. [Noctave 악보·원 입력·판본](https://noctavepiano.com/en/sheet-music/mozart-variations-k265/) · [NMA 인쇄 악보](https://dme.mozarteum.at/DME/objs/pdf/nma_199_49_57.pdf)

## 연주·판본 차이

각 건반 센서의 타건을 음머리 하나에만 대응시키는 변환에서는 시간을 모두 무시해도 곡별 음높이 개수 상한이 각각 **96.77%, 98.00%, 98.32%, 96.49%, 86.21%**다. 평균은 95.16%다. 한 건반에 여러 성부 음머리를 쓰거나 판본에 따라 장식음을 정리하는 방법은 출력 음 집합을 바꾸므로 이 제한을 넘어설 수 있다. BWV 875의 99.50% 결과가 그런 사례다.

K.265의 전체 연주는 건반 4,187회를 포함한다. 인쇄 마디를 한 번씩 읽으면 3,174개, 악보에 있는 도돌이를 모두 연주하면 6,145개다. `music21`이 1·2번 괄호가 있는 반복을 펼치는 데 실패해 공식 Verovio의 반복 경로에서 모든 마디를 읽어 타이·장식음을 제외했다. 전곡 기준 F1은 각각 6.40%, 6.51%였다. 마디 50–57에 고유한 연속 10음 지문이 센서에서 62.7초와 69.5초 양쪽에 나타났고, 58–73의 해당 지문은 78.6초부터 한 번 나타났다. 122–129와 130–145에서도 앞부분 두 번·뒷부분 한 번이 확인됐다. 재생 순서 결과는 출판 악보를 한 번씩 읽는 주 성적과 분리했다. [센서에서 반복 구간을 확인하는 코드](section_visits.py)

## 재현

기준판 `6fc1a31`, 실험판 `539c552`, 카탈로그 SHA-256 `22769bd244a5d25fb633abaf55d6a24773589388192cfcab7b5450c07a41a3ec`. 다음 예시는 저장소 루트에서 실행한다. 첫 명령은 음원 전체 아카이브 중 고정된 5개 WAV와 센서 MIDI만 범위 요청으로 받는다. [파일별 원본·해시·차단 목록](catalogue-cases.json)

```sh
mkdir -p .benchmark-cache/repro-539c552
git archive 539c552 src | tar -x -C .benchmark-cache/repro-539c552
export PYTHONPATH="$PWD/.benchmark-cache/repro-539c552/src"
uv run benchmarks/catalogue_cases.py .benchmark-cache/third-lockbox
uv run --frozen python -m piano_scribe.cli .benchmark-cache/third-lockbox/w1.wav --title 'Case 1' -o outputs/repro-default
uv run --frozen python benchmarks/masked_catalogue.py .benchmark-cache/third-lockbox/mask-1.json 'outputs/repro-default/Case 1/performance.mid' --title 'Case 1' -o outputs/repro-masked
uv run benchmarks/catalogue_evaluation.py --save outputs/repro-case1.json score .benchmark-cache/third-lockbox/g1.krn 'outputs/repro-default/Case 1' --sensor .benchmark-cache/third-lockbox/w1.mid --playback
```

다른 네 곡에는 같은 명령에 매니페스트의 파일명을 대입한다. `catalogue_evaluation.py aggregate`에 각 곡의 채점 JSON을 전달하면 곡별 평균과 풀링한 음표 개수를 계산한다. UCT ZIP은 두 권 48개 푸가의 원본 LilyPond를 그대로 컴파일하고, 목소리별 연주 데이터를 두 보표 MusicXML로 옮겼다. 같은 인쇄 음높이·시작점 51,045개를 전수 검증했다. 음높이 철자·음가·보표 배정은 새로 만들어졌으며 원판의 시각 레이아웃을 나타내지 않는다. [출처와 제작 코드](rother_corpus.py)
