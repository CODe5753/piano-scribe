# 부분 반복과 다중 보표 기능의 추가 독립 시험

이 시험은 이전 5곡의 결과를 공개한 뒤 새로 등록했다. 기준 커밋은 `539c552`다. 2026년 12월 7일 01시 12분 KST에 네 작곡가의 작품 4개 및 우선 사용할 판본을 SHA-256 `fb8912306507664c0939a7593c35646a85e4f3d02dc7a82bd17dffd6a18b4439`로 고정했다. 이후 시험 음원에서 발견된 실패도 모든 전곡을 집계한 분모에 포함했다. 변환이 중단되어 출판할 수 있는 PDF가 없는 경우 출력 음 0개, 일치 음 0개로 기록했다. [사전등록 원문](lockbox-structure-2026-12-07.json) · [입력별 URL·해시·차단 목록](structure-cases.json)

## 전곡 실행과 성적

동결한 `e34aaac`에서 실제 WAV 네 개를 각각 PDF로 변환했다. WAV로 구한 음향 MIDI는 기준판의 동일 녹음에서 얻은 MIDI와 네 곡 모두 SHA-256이 같았다. 기본 및 계보 차단에서 **악보 F1 곡별 평균 28.23%, 전체 음표 합산 10.21%**였다. 센서 타건은 곡별 평균 99.13%, 음표 합산 99.07%였다. [개별 개수·출력 SHA·실측 실행 시간](structure-results.json)

| 작품 | 녹음 길이 | 센서 타건 F1 | 0.3.0 기본 | 0.3.1 기본 / 계보 차단 | 0.3.1 정답 / 출력 / 일치 | PDF |
|---|---:|---:|---:|---:|---:|---:|
| 쇼팽 Op.26 No.1 | 462.0초 | 99.33% | 0% | 9.06% | 1,910 / 3,543 / 247 | 9쪽 |
| 하이든 Hob. XVI:52 I | 485.5초 | 99.62% | 2.69% | 2.69% | 3,311 / 4,501 / 105 | 13쪽 |
| 바흐 BWV 888 푸가 | 75.9초 | 99.41% | 99.40% | 99.40% | 753 / 754 / 749 | 2쪽 |
| 라벨 《물의 유희》 | 316.8초 | 98.16% | 1.77% | 1.77% | 4,308 / 3,919 / 73 | 13쪽 |

| 처리 조건 | 출판 / 예측 / 일치 | Macro F1 | Micro F1 | PDF 성공 | 99% 이상 |
|---|---:|---:|---:|---:|---:|
| 0.3.0 기본 | 10,282 / 9,174 / 927 | 25.97% | 9.53% | 3/4 | 1/4 |
| 0.3.0 계보 차단 | 10,282 / 9,174 / 927 | 25.97% | 9.53% | 3/4 | 1/4 |
| 0.3.1 기본 | 10,282 / 12,717 / 1,174 | 28.23% | 10.21% | 4/4 | 1/4 |
| 0.3.1 계보 차단 | 10,282 / 12,717 / 1,174 | 28.23% | 10.21% | 4/4 | 1/4 |
| 0.3.2 기본, 음향 MIDI 재사용 | 10,282 / 12,717 / 1,174 | 28.23% | 10.21% | 4/4 | 1/4 |

쇼팽에서 0.3.0은 음향 감지를 끝낸 후, 검색 판본의 반복 마디를 읽는 `music21.repeat.Expander.measureMap()` 호출에서 `KeyError: 98`로 중단됐다. 기본/계보 차단 모두 PDF가 생성되지 않았다. 별도로 같은 WAV를 `--no-reference`로 호출해 타건 MIDI의 정확도를 확인했다. 0.3.1은 후보 2개를 검토한 뒤 연주를 직접 채보해 PDF를 완성했다. 하이든과 라벨은 검색 후보가 없었다. 바흐는 두 버전 모두 카탈로그의 별도 ASAP 입력을 선택했다. 0.3.1에서 모든 `score.pdf`의 전체 페이지를 열고, 4개 첫 페이지를 Poppler로 렌더링해 악보가 그려지는 것도 확인했다. 이 네 개에 학습용 `practice.pdf`는 생성되지 않았다.

추가 동결된 운영판 `6af31beed1cd37cdd6e9d341fd9e5be1626ea3af`에서도 동일 해시의 음향 MIDI 네 개를 각각 기본 모드로 재출력했다. PDF 네 개의 모든 페이지를 해제·검사했고 위 표의 네 곡 각각에서 출력 음표 수, 일치 수, 쪽수가 0.3.1 실제 WAV 시험과 같았다. 운영판 파일은 `outputs/fourth-v032-freeze-default-replay/Case 1`부터 `Case 4`까지에 있고 각 XML·PDF 해시는 결과 JSON에 있다.

센서 타건을 하나씩 보존하고 시간을 무시할 때 출판 악보에 도달할 수 있는 음높이 개수 상한은 쇼팽 69.44%, 하이든 84.46%, 바흐 99.01%, 라벨 93.07%다. 쇼팽에서 피아노는 3,585회 타건했고 초판의 지정 반복을 전부 펼쳐도 음표는 2,682개였다. 하이든은 4,527회 타건했고 지정 반복을 펼친 정답은 4,540개였다. 0.3.1의 출력을 펼친 판본에 채점하는 보조 F1은 쇼팽 21.27%, 하이든 3.50%였다. 인쇄 형식과 연주된 반복의 차이를 감안해도 전곡 맨 앞에서 고정한 박 위치는 어긋났다.

## 세 보표 판본을 직접 제공한 별도 진단

라벨에 PDMX 채점 악보와 다른 DCML 3보표 입력을 제공했다. DCML 점수에 수록된 257개 화성 분석 기호를 제외한 원 음악의 공격은 4,357개다. 원본 MuseScore를 4.7.8에서 MusicXML로 내보냈다. 0.3.0은 세 보표를 지원하지 않아 가이드를 읽는 단계에서 중단됐다. 0.3.1은 가이드 한 개를 해석했지만 이 녹음과 전체를 정렬시키지 못해 직접 채보했다. **13쪽 2보표 PDF, F1 1.77%**였고 3보표 학습 PDF를 만들지 못했다. 두 판본은 독립적으로 배포됐지만 PDMX 입력자가 참고한 역사적 인쇄본은 확인되지 않았다. [DCML의 전곡 음표 및 초판 스캔](https://github.com/DCMLab/ravel_piano/tree/5a97ccee5383a87dc38688733a59dba499ef44d9)

두 출판 입력만 서로 비교해도 원래 전곡 채점은 829/4,308/4,357, F1 19.13%다. 18번째 인쇄 마디가 4.375박과 4.25박으로 벌어졌고, 48·68·69·72번째 마디 길이도 달랐다. 마디를 하나씩 맞춰 오프셋을 초기화한 참고 수치는 88마디의 4,125개가 일치해 95.21%다. 이 수치는 청음 프로그램의 성적에서 제외했다.

## 연주와 정답

- **쇼팽 폴로네즈 Op.26 No.1**. 1836년 파리 M. Schlesinger 초판에 대한 폴란드 쇼팽 연구소의 Humdrum 입력이다. 원본 `**kern` 공격 1,910개를 셌다. `*>[A,B,B,C,C,D]`의 두 반복을 펼치면 2,682개가 된다. [NIFC 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/026-1a-Sm-001.krn)
- **하이든 소나타 Hob. XVI:52, 1악장**. 사전등록의 DCML 원곡 데이터와 Mutopia 개발자 목록에서 해당 악장 입력을 확보하지 못해, 1901년 빈 Universal Edition을 근거로 Craig Sapp이 직접 입력한 CC BY-NC-SA 4.0 판본을 사용했다. 원문은 전체 재생 `A,A,B`와 반복 생략 `A,B`를 둘 다 지정한다. 인쇄본은 3,311개, 첫 구간을 반복하면 4,540개다. [악보·판본 정보](https://github.com/craigsapp/haydn-piano-sonatas/blob/299abc8f11eed4982f9fcddf2fc519b7b50b6214/kern/sonata62-1.krn) · [이용 조건](https://github.com/craigsapp/haydn-piano-sonatas/blob/299abc8f11eed4982f9fcddf2fc519b7b50b6214/LICENSE.txt)
- **바흐 푸가 BWV 888**. UCT가 공개한 2015년 Kyle Rother 악보가 정답이다. 세 성부의 중복음도 기보대로 유지했으며, 카탈로그에서 동일 UCT 입력을 차단했다. UCT가 사용한 역사적 인쇄본은 1866년 Bach-Gesellschaft 판이다. [판본·LilyPond 소스·라이선스](https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93)
- **라벨 《물의 유희》**. 피아노 1파트, 3보표, 88마디의 전체 MusicXML이다. IMSLP는 여러 인쇄본을 공개했으나 기보 소스가 없고 Mutopia도 피아노 전곡 소스를 확인할 수 없어, 사전등록의 PDMX CC0 항목을 사용했다. Piano Soloist가 표시한 `#43396`은 PDMX CSV의 0 기준 행 번호다. 해당 행은 원배포 MuseScore #6323707, CC0, 라이선스 충돌 없음으로 확인됐고 기보 파일 자체의 출처 번호와 같다. 4,308개 비장식·비연결 공격을 확인했다. [배포처·MXL·CC0 명시](https://pianosoloist.app/songs/ravel-jeux-deau) · [PDMX 공식 배포](https://zenodo.org/records/15571083)

네 녹음은 전부 다른 작품이며, 이전 그룹과 같은 Saarland 데이터셋·Disklavier 환경이다. 작곡가로는 하이든과 라벨이 새로 등장한다. 실연의 센서 MIDI와 출판용 정답은 채점기가 따로 읽으며, 기본 모드에는 익명화한 WAV와 장식 없는 출력 제목만 전달했다. 정답 계보를 가리는 모드는 같은 입력에서 얻은 음향 MIDI를 재사용했다. [SMD 공식 음원](https://zenodo.org/records/24585449)

두 Humdrum 파일은 `music21`이 정상 종료해도 각 39개와 3개의 실음을 잃었다. 두 파일 모두 원시 음표 토큰과 수가 맞는 Verovio 네이티브 리더를 사용했다. 세로로 붙은 아르페지오 화음은 건반 간 시차를 제거하고 인쇄 박 위치에서 비교했다. `norep`로 이름 붙인 별도 반복 경로는 전체 반복을 펼치는 보조 수치에서 제외했다. 기본 F1은 이전 5개 시험과 똑같이 첫 음만 맞춘 뒤 같은 음높이와 4분음표의 ±1/16 내 시작을 일대일로 센다. [채점 코드](catalogue_evaluation.py) · [Humdrum 처리](engraved_events.py)

## 재현

```sh
uv run benchmarks/catalogue_cases.py .benchmark-cache/fourth-lockbox --manifest benchmarks/structure-cases.json
mkdir -p .benchmark-cache/repro-e34aaac
git archive e34aaac src | tar -x -C .benchmark-cache/repro-e34aaac
export PYTHONPATH="$PWD/.benchmark-cache/repro-e34aaac/src"
uv run --frozen python -m piano_scribe.cli .benchmark-cache/fourth-lockbox/f1.wav --title 'Case 1' -o outputs/repro-four
uv run --frozen python benchmarks/masked_catalogue.py .benchmark-cache/fourth-lockbox/mask-1.json 'outputs/repro-four/Case 1/performance.mid' --title 'Case 1' -o outputs/repro-four-masked
uv run benchmarks/catalogue_evaluation.py --save outputs/repro-four-case1.json score .benchmark-cache/fourth-lockbox/f1.krn 'outputs/repro-four/Case 1' --sensor .benchmark-cache/fourth-lockbox/f1.mid --native-humdrum --playback
```

다른 세 곡의 입력 파일명은 매니페스트에 있다. `failed` 하위 명령에 실제 실패 로그를 전달하면 인쇄 음표 전체에 대해 일치 0개를 기록하며 `aggregate`로 네 개를 모두 집계할 수 있다.
