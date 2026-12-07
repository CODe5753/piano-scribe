# 외부 자료집 세 곳에서 뽑은 피아노 6곡의 전곡 채보

동결한 후보 `1f0d72b330`의 전곡 WAV → 기본 PDF 악보 F1은 **매크로 70.38%**, 99% 이상 **0/6**이다. 같은 검출 MIDI에서 공통 계보 및 출처를 증명하기 어려운 판본을 차단한 평균은 **22.52%**다. 익명으로 입력한 원 WAV 여섯 작품의 총 1,271.7초를 모두 포함했다.

| 측정 조건 | 0.4.1 평균 | 후보 평균 | 후보 마이크로 | 후보 일치 / 정답 / 출력 | 99% 이상 | PDF 성공 |
|---|---:|---:|---:|---:|---:|---:|
| 원 WAV → 기본 PDF, 6곡 | 66.33% | 70.38% | 73.15% | 5,976 / 7,899 / 8,440 | 0/6 | 6/6 |
| 동일 검출 MIDI, 계보 차단, 6곡 | 22.52% | 22.52% | 31.01% | 2,536 / 7,899 / 8,456 | 0/6 | 6/6 |
| 동일 검출 MIDI, 참조 없음, 6곡 | 17.77% | 17.77% | 23.76% | 1,943 / 7,899 / 8,456 | 0/6 | 6/6 |
| 원 WAV → 계보 차단 PDF, 구판에서 동일 출처를 확인한 2곡 | 2.57% | 2.57% | 2.29% | 68 / 3,012 / 2,938 | 0/2 | 2/2 |
| 원 WAV → 계보 차단 PDF, 후보 6곡 추가 검증 | — | 22.52% | 31.01% | 2,536 / 7,899 / 8,456 | 0/6 | 6/6 |

후보 6곡의 계보 차단을 원 WAV에서 다시 실행한 결과 6/6의 검출 MIDI가 기본 실행과 바이트 단위로 일치했고, 6/6의 기보 음표 수가 같은 MIDI 대조와 일치했다. 기존에 정한 2곡 외에 4곡을 추가하는 결정은 후보 결과를 열기 전에 기록했다.

## 전곡 결과

정답은 각 인쇄 마디를 한 번씩 읽은 음높이와 기보 시작박이다. 첫 음 위치를 한 번 맞추고 같은 음높이끼리 4분음표의 ±1/16 이내에서 일대일 대응한다. 전곡의 PDF 각 페이지를 다시 열어 콘텐츠를 확인한 뒤 해당 PDF를 만든 MusicXML을 채점했다. 음 길이와 손 배치의 원시 진단도 결과 파일에 포함했다. [채점기](expanded_audio_grade.py) · [원시 결과](expanded-audio-results.json)

| 작품과 길이 | 박자 | 기준 기본 | 후보 기본 | 후보 계보 차단 | 후보 무참조 | 후보 기본 일치 / 정답 / 출력 | 페이지 |
|---|---|---:|---:|---:|---:|---:|---:|
| 바흐 BWV 858 전주곡 · 100.1초 | 12/16 | 98.17% | 98.17% | 3.00% | 3.00% | 402 / 402 / 417 | 2 |
| 모차르트 K.280 2악장 · 344.0초 | 6/8 | 10.38% | 34.66% | 10.38% | 10.38% | 345 / 804 / 1,187 | 4 |
| 베토벤 Op.14 No.2 1악장 · 279.9초 | 2/4 | 98.90% | 98.90% | 2.19% | 2.19% | 2,596 / 2,621 / 2,629 | 7 |
| 쇼팽 Op.10 No.12 〈혁명〉 · 156.2초 | 2/2 | 97.22% | 97.22% | 97.22% | 68.76% | 2,026 / 2,085 / 2,083 | 6 |
| 드뷔시 〈눈 위의 발자국〉 · 251.7초 | 4/4, 2/4 | 73.99% | 73.99% | 2.95% | 2.95% | 283 / 391 / 374 | 2 |
| 스카를라티 K.96 · 139.8초 | 3/8 | 19.37% | 19.37% | 19.37% | 19.37% | 324 / 1,596 / 1,750 | 4 |

후보 기본에서 음높이·시작박이 맞은 5,976음 중 5,663음은 보표도 일치했다(94.76%). 양쪽 모두 붙임줄이 없는 일치 음 5,712개 중 5,606개의 기보 길이가 같았다(98.14%).

## 실연 타건과 악보의 차이

| 타건 주석 방식 | 작품 수 | 기준 F1 평균 | 후보 F1 평균 | 후보 마이크로 | 후보 일치 / 정답 / 검출 |
|---|---:|---:|---:|---:|---:|
| MAESTRO 연주 동시 건반 센서 | 4 | 99.15% | 99.15% | 99.30% | 6,766 / 6,856 / 6,771 |
| Batik 연주 MIDI를 Disklavier에서 재연한 제어 기록 | 1 | 99.43% | 99.43% | 99.43% | 1,218 / 1,230 / 1,220 |
| MusicNet 악보를 녹음에 정렬한 주석 | 1 | 77.18% | 77.18% | 77.18% | 372 / 499 / 465 |

주석에 있는 모든 타건을 하나씩 보존하고 추가나 삭제 없이 1개 인쇄 음표씩 대응시킨다고 가정하면, 박을 무시해도 여섯 악보의 음높이 구성상 F1 최대치는 79.06%–97.93%다. 실제 원본에 적힌 반복, 꾸밈음, 두 보표의 같은 건반, 연주자가 더하거나 생략한 음이 이 조건을 깨뜨린다. 반복을 접고 꾸밈음을 기호로 표현하면 한 타건당 한 음표라는 가정이 달라진다. [작품별 피치 개수 및 정답 대조](expanded-audio-assets.json)

MAESTRO의 네 작품은 국제 피아노 콩쿠르의 어쿠스틱 Yamaha Disklavier 연주와 약 3 ms 정렬된 센서 MIDI다. 공식 v3 시험 분할에서 미리 골랐다. 2015년 쇼팽 녹음은 공식 WAV 파일명에 `AUDIO-from_mp3`가 들어 있어 배포 WAV 내부의 PCM만으로 이전 인코딩을 단정할 수 없다. Transkun 또한 MAESTRO를 사용해 개발됐으므로 학습에 쓰인 적 없는 별도의 녹음 환경에 대한 검증은 남는다. 시점 허용 오차는 50 ms이며 페달·음표 종료·셈여림은 별도 속성이다. [MAESTRO 공식 자료](https://magenta.tensorflow.org/datasets/maestro) · [Transkun 배포 원문](https://pypi.org/project/transkun/2.0.1/)

모차르트는 롤란트 바틱이 센서가 설치된 뵈젠도르퍼에서 연주한 MIDI를 린츠 대학의 Yamaha Disklavier로 재생해 녹음했다. NMA 기반 악보는 자료집의 연주별 수정 전 원판이다. 자료집 내부에서는 연주 정렬에 이 악보가 사용됐다. 인쇄상 60마디와 804음이고, 모든 반복을 펼치면 1,608음이며, 실제 제어 MIDI는 1,230음이다. [Batik 원문 및 원악보](https://github.com/huispaty/batik_plays_mozart) · [녹음 방식](https://github.com/pymatchmaker/matchmaker-benchmark-data/blob/03b51262b9bce7993203044fa45c9be9dadebd34/batik/ATTRIBUTION.md)

MusicNet 바흐 타이밍은 악보와 음원을 DTW로 정렬한 주석이다. 저자들은 훈련된 음악가가 검토한 전체 자료의 추정 주석 오류율을 약 4%로 보고했다. 고정된 파일별 미러로 받은 WAV는 저자들이 연결한 공개 검청 동영상과 5초부터 95초까지 일곱 구간에서 대조했다. 8 kHz 파형의 오프셋은 모두 0샘플, 상관은 전부 0.99994를 넘었다. 정렬에 쓰인 공식 MIDI의 499개 타건은 미러의 CSV와 음높이별 개수가 같았다. 공식 전체 압축 파일의 WAV 바이트를 직접 대조하는 절차는 생략했다. [MusicNet 공식 배포](https://zenodo.org/records/5120004) · [해당 연주 검청](https://musicnet-inspector.github.io/?id=2194) · [연주자 발표](https://kimikoishizaka.bandcamp.com/album/bach-well-tempered-clavier-book-1)

### 별도 연습용 PDF

제품이 기본 실행을 마치고 실제로 연습보까지 발행한 작품은 모두 추가 채점했다. 반복 연주의 음과 페달을 펼치는 기본 PDF와 첫 마디 방문만 취하는 연습보의 차이를 확인하는 사후 진단이다.

| 곡 | 기본 PDF F1 | 연습보 F1 | 연습보 일치 / 정답 / 출력 | 연습보 쪽 |
|---|---:|---:|---:|---:|
| 모차르트 K.280 2악장 | 34.66% | 97.03% | 801 / 804 / 847 | 3 |

여섯 곡 모두에 ‘연습보가 생성됐으면 연습보, 나머지는 기본 PDF’라는 규칙을 사후 적용하면 평균 80.78%, 99% 이상 0/6이다. 이 수치는 출력 선택에 대한 탐색적 추정이다.

## 판본 계보와 봉인

바흐의 채점판은 월터 휴렛이 입력한 바흐협회 XIV판이다. 쇼팽 채점판은 NIFC가 별도 입력한 파리 슐레징거 초판이다. 베토벤의 DCML과 기존 ASAP 판본에는 같은 MuseScore 발행 번호 118150이, 드뷔시의 DCML과 기존 Noctave/PDMX에는 같은 번호 86941이 기록돼 있다. 두 작품의 후보 기본 점수는 실사용 수치이며 계보 독립 비교에는 차단 열을 사용한다. 스카를라티의 채점판은 DCML K096 원자료다. [공통 계보 감사](expanded-audio-lineage.json) · [각 채점판·음원 주소 및 해시](expanded-audio-assets.json)

2026년 12월 7일 12:06:54 KST에 작품·녹음·정답·측정 규칙을 고정했고, 12:10:49에 구판 카탈로그 계보를 고정했다. 두 번째 시점에 기준판 기본 WAV 실행은 시작했지만 결과를 열기 전이었다. 커밋 `182da41`에 이름 없이 봉인 해시가 올라갔다. 후보 동결 후에는 추가된 파일의 원출처를 같은 보수적 규칙으로 감사했다. 각 차단 실행에서 선택 및 후보 목록에 차단 SHA가 없는지 확인했다. 데이터는 평가기에서 열었고 제품은 오디오 또는 자신이 만든 MIDI만 받았다. [최초 두 해시](expanded-audio-seal.json) · [최초 등록 원문](expanded-audio-registration.json) · [후보 인덱스 감사](expanded-audio-index.json)

후보 카탈로그에는 3,735개 항목과 서로 다른 3,634개 악보 파일이 있었다. 바흐 ATEPP MusicXML에는 이전 판본이 없고, 모차르트 ATEPP는 MuseScore #6710345까지만 추적돼 두 파일 모두 차단했다. 쇼팽은 작곡가명이 없는 PDMX 자료를 악보의 음높이 순서로 찾아 XML의 Op.10 No.12를 확인했다. 이 입력도 이전 판본이 밝혀지지 않아 제외하고, 별도 인쇄판과 입력자가 확인되는 Peters/Scholtz/Goretzki판은 사용할 수 있게 했다. 베토벤의 추가 항목은 기존에 차단한 파일과 SHA-256까지 같았고, 드뷔시는 해시가 달라도 같은 MuseScore #86941인 두 파일을 함께 차단했다. [작품별 검토 자료](expanded-audio-index.json) · [ATEPP 저자 논문 §4.4](https://www.huanz.space/assets/ATEPP__a_dataset_of_automatically_transcribed_expressive_piano_performance.pdf#page=5)

기준판 소스는 Git `85b4b0c`으로 고정했다. 봉인 안내에 적힌 문서 릴리스 `ee3e2e6` 및 등록 당시 HEAD `63c4405`의 제품 소스 트리도 `d8722163`으로 같다. 공유 가상환경의 배포 버전 표기가 일부 초기 보고서에서 0.5.0으로 바뀐 것을 확인하고 해당 기본 WAV 두 개와 모든 보조 조건을 전용 0.4.1 휠에서 다시 실행했다. 휠 내 모든 소스 파일을 Git 트리와 바이트 단위로 대조했다. 처음 실행한 MIDI 해시·음표 수·페이지 수와 두 번째 결과를 함께 보존했다. 실행 시간은 여러 검증이 함께 돌던 장비의 기록이다. [버전별 자료와 실행 시간](expanded-audio-results.json)

## 과거 SMD 14곡 회귀

동결된 양 버전의 운영 디코더에 각 원 WAV를 실제 전달했다. 14개 중 14개에서 44.1 kHz 단일 채널 16비트 PCM의 해시와 프레임 수가 일치했다. Transkun 추론 소스·버전·가중치·설정도 대조했다. 동일성이 성립한 곡은 보존한 검출 MIDI를 후보의 일반 CLI에 입력해 새 PDF를 만들었다. 차이가 발생하는 곡은 원 WAV부터 실행하도록 했다. 새 6곡의 기본 검증에는 모두 원 WAV를 썼다. [14개별 근거](expanded-audio-regression.json)

- 0.4.1의 14곡 평균은 55.34%, 마이크로는 35.21%, 일치 / 정답 / 출력은 10,094 / 27,233 / 30,103이다.

- 후보의 14곡 평균은 69.27%, 마이크로는 49.86%, 일치 / 정답 / 출력은 14,282 / 27,233 / 30,061이다.

하이든 Hob. XVI:52 제1악장은 2.69%에서 32.97%로 바뀌었다. 사용한 Sapp 악보의 SHA가 채점 파일과 같았다. 이 파일을 제외한 추가 대조는 2.69%(105 / 3,311 / 4,501)였다. 이전에 공개된 작품에서의 개선이며, 이 작품의 독립판으로 집계하지 않는다.

쇼팽 Op.48 No.1의 기본은 18.52% → 31.28%였지만, 선택된 Noctave 판본은 기존 시험이 보수적으로 차단한 NIFC 계보다. 베토벤 Op.27 No.1 제3악장은 7.40% → 89.51%였다. 선택된 ATEPP의 MuseScore #122744와 채점판의 #6237100은 발행 번호가 다르며, 그 이전 인쇄판의 계보는 미확인이다. [기존 작품의 차단표](navigation-cases.json) · [베토벤 채점 원본](https://github.com/DCMLab/beethoven_piano_sonatas/blob/ea7181bff88abc8713257234f7ec4033178c57a9/MS3/13-3.mscx)

라흐마니노프 Op.39 No.1도 29.39% → 94.81%였으며, 일반 카탈로그가 고른 PDMX #6249454의 MXL은 기존 채점 파일과 바이트가 같았다. 이 작품과 하이든의 상승분에는 알려진 정답 판본의 사용이 포함된다. [라흐마니노프 채점판 원 출처](https://musescore.com/bladesofgrass/scores/6249454)

라벨 〈물의 유희〉와 쇼팽 Op.28 No.11 두 곡은 원 WAV부터 후보 PDF까지 다시 실행했다. 두 곡 모두 원 WAV에서 다시 얻은 MIDI 해시, 채점 음표 수, PDF 쪽 수가 보존 MIDI로 실행한 결과와 일치했다.

## 재현

각 작업 트리에서 macOS Apple Silicon, Python 3.11과 해당 버전의 동결된 의존성을 준비한다. 재현기는 벤치마크 프로세스의 개인 판본 검색에 임시 디렉터리를 사용하고 모델 캐시는 현재 위치에서 읽는다. `--case`로 한 작품씩 실행할 수 있다. `frozen-checkout`은 검증할 커밋의 별도 체크아웃이다. 명령은 벤치마크가 있는 저장소 루트에서 실행한다.

```sh
uv run benchmarks/expanded_audio_fetch.py
uv sync --project /path/to/frozen-checkout --frozen
/path/to/frozen-checkout/.venv/bin/python benchmarks/expanded_audio_run.py /path/to/frozen-checkout/src outputs/expanded-reproduction
```

출력 하위의 `default/Case N/score.pdf`가 주 악보다. `grades`에는 기본, 같은 MIDI의 계보 차단, 무참조, 별도 원 WAV 계보 차단의 판정과 로그가 남는다. 서로 다른 커밋을 비교할 때는 출력 디렉터리를 따로 지정한다.

과거 SMD 회귀를 별도로 재현하려면 기존 작품 명세로 원본을 받은 뒤 양 버전에서 PCM을 만들고 후보에서 기보를 실행한다. 이전 릴리스의 검출 MIDI가 없는 새 체크아웃에서는 해당 곡을 원 WAV로부터 자동 실행한다.

```sh
uv run benchmarks/catalogue_cases.py .benchmark-cache/third-lockbox --manifest benchmarks/catalogue-cases.json
uv run benchmarks/catalogue_cases.py .benchmark-cache/fourth-lockbox --manifest benchmarks/structure-cases.json
uv run benchmarks/catalogue_cases.py .benchmark-cache/fifth-lockbox --manifest benchmarks/navigation-cases.json
uv run benchmarks/catalogue_cases.py .benchmark-cache/sixth-lockbox --manifest benchmarks/methods-cases.json
PYTHONPATH=/path/to/0.4.1/src /path/to/0.4.1/.venv/bin/python benchmarks/expanded_audio_regression.py decode /tmp/piano-scribe-041-pcm.json
PYTHONPATH=/path/to/0.5.0/src /path/to/0.5.0/.venv/bin/python benchmarks/expanded_audio_regression.py decode /tmp/piano-scribe-050-pcm.json
PYTHONPATH=/path/to/0.5.0/src /path/to/0.5.0/.venv/bin/python benchmarks/expanded_audio_regression.py regenerate outputs/smd-regression.json --baseline-pcm /tmp/piano-scribe-041-pcm.json --candidate-pcm /tmp/piano-scribe-050-pcm.json --output outputs/smd-regression
```
