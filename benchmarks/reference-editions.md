# 독립 판본을 참조한 전곡 채보

실제 SMD 녹음을 Transkun으로 검출한 전곡 MIDI와 별도로 입력된 지역 악보를 정렬했다. 아래 표는 각 판본을 입력으로 지정한 실험이다. 정답 판본과 건반 센서 정보는 출력 후에 읽었다. 평가는 같은 건반, 4분음표의 ±1/16, 일대일 대응이다. 양쪽의 꾸밈음과 붙임줄 연장음은 기보 위치 F1에서 제외한다. [채점 규칙과 녹음 출처](score-validation.md)

| 작품 · 입력 판본 | 검출된 타건 | 같은 건반의 추가 성부 | 연주한 꾸밈음 | 채점용 악보 / 출력 측정음 / 일치 | 전곡 F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 쇼팽 에튀드 Op. 10 No. 4 · ASAP | 2,177 | 31 | 0 | 2,242 / 2,208 / 2,162 | 97.17% |
| 쇼팽 환상즉흥곡 Op. 66 · Scholtz/Peters | 3,001 | 21 | 35 | 2,999 / 2,987 / 2,954 | 98.70% |
| 바흐 BWV 871 푸가 · Rother | 658 | 9 | 0 | 657 / 667 / 656 | 99.09% |
| 베토벤 Op. 31 No. 2 3악장 · Durand 대조 Noctave | 4,340 | 301 | 42 | 3,653 / 4,599 / 1,039 | 25.18% |
| 베토벤 같은 연주 · DCML | 4,340 | 298 | 42 | 3,653 / 4,596 / 1,041 | 25.24% |
| 쇼팽 전주곡 Op. 28 No. 3 · Snortum/Mutopia | 660 | 0 | 2 | 663 / 658 / 656 | 99.32% |
| 쇼팽 즉흥곡 Op. 29 · 라이프치히 초판 | 2,301 | 132 | 105 | 2,246 / 2,328 / 1,804 | 78.88% |
| 쇼팽 같은 연주 · Snortum | 2,301 | 122 | 86 | 2,246 / 2,337 / 1,803 | 78.68% |

바흐 BWV 849 5성 푸가의 Rother판은 전체 연주에서 충분히 일치하지 않아 반려했다. Rother판과 평가판에서 짝이 없는 음을 대조하자 235개가 같은 박에 한 옥타브 차이로 적혀 있었다. Rother의 원본 LilyPond에 MIDI 출력을 켠 결과와 실험에 쓴 변환본에서 성부별 음높이와 시작·끝 틱이 모두 일치했다. 사용자가 다른 판본이나 다른 연주를 입력하면 결과도 달라질 수 있다. [Rother의 원본 48곡](https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93)

## 연주와 기보가 달라지는 곳

**환상즉흥곡.** 검출한 3,001회 중 2,955회가 Scholtz판의 일반 음표에 대응했다. 추가 46회 중 35회가 인접한 실제 타건으로 확인되는 트릴이나 판본에 쓰인 꾸밈음이다. 이 음들을 연주한 차례로 작은 음표로 적었다. 소리가 확인된 21개 건반은 서로 다른 두 성부에 적었다. PDF에 보이는 총 음표는 3,022개다. 해당 판본에서 제60·72마디에 사용한 7 대 4 잇단음표 14개와 그 첫 음으로 들어가는 붙임줄을 보존했다. 출력은 138마디, A4 9쪽이며 제60마디가 있는 4쪽을 래스터로도 확인했다. [Scholtz판과 변경 이력](https://noctavepiano.com/en/sheet-music/chopin-fantaisie-impromptu-op66/)

**도돌이표.** 반복 횟수와 각 방문의 음높이·길이·꾸밈음 순서·붙임줄·쉼표·성부·페달 기호를 대조한다. 모든 기보 내용이 같은 단순 반복은 기호로 접는다. 베토벤의 녹음에서는 반복한 94개 원전 마디 중 82개가 달랐다. 56개는 페달만, 9개는 음표나 쉼표만, 17개는 둘 다 달랐다. 출력은 실제 방문 순서의 494마디, A4 12쪽이다. 일부 빠른 구간에서는 추가로 친 음과 서로 다른 성부의 짧은 음가 때문에 보조선과 쉼표가 조밀하다. 골드베르크 1변주 YouTube 연주에서도 11개 원전 마디에 방문별 차이가 있어 64마디, A4 3쪽으로 적었다. [베토벤 Noctave 판본](https://noctavepiano.com/partitions/beethoven-tempete-3/) · [DCML 원본](https://github.com/DCMLab/beethoven_piano_sonatas) · [골드베르크 연주의 독립 채점](recording-experiments.md)

**베토벤 평가의 시간축.** 고정된 전곡 주지표는 인쇄된 마디를 한 번씩 읽는다. 연주자는 제1–94마디를 반복하므로 이 지표에서는 두 번째 방문부터 출력 박과 판본 박이 어긋난다. 기존 `music21.expandRepeats()` 재생순 평가도 마지막 제399마디를 오른손 720.5박, 왼손 738.75박에 놓아 58.50%가 나왔다. 양손이 같은 인쇄 마디선을 따르도록 반복한 독립 진단에서는 같은 4,604개 기준 음 중 4,504개가 일치했다. F1은 97.88%였다. DCML 입력의 대응값은 각각 58.46%, 97.85%다. 이 진단은 악보의 마디선과 도돌이표로 정렬하며 연주에 맞춰 박을 이동하지 않는다. [ASAP 평가판](https://github.com/fosfrancesco/asap-dataset/blob/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Beethoven/Piano_Sonatas/17-3/xml_score.musicxml)

**쇼팽 Op. 29 평가판의 빈 박.** 파리 초판 Humdrum의 제81마디 왼손에 길이만 있는 토큰 `4`, `2`가 있다. 기존 판독은 이 마디를 한 박으로 줄인 뒤 제82마디를 왼손 321박, 오른손 324박에 놓는다. 두 토큰을 원문의 길이만큼 보이지 않는 쉼표로 복원한 기존 보조 채점에서 라이프치히 입력은 95.19%, Snortum 입력은 94.92%였다. 라이프치히판과 미보정 평가판 자체를 비교하면 오른손은 1,065개 중 1,057개, 왼손은 1,181개 중 786개가 일치한다. [파리 초판 원문](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/029-1a-Sm.krn) · [두 토큰 검증 결과](score-validation.md)

## 정렬과 감사 기록

같은 건반의 타건만 일대일로 연결한다. 잦은 재타건은 순서를 유지하면서 연주 시각에 가까운 조합을 우선한다. 판본 선택에는 드문 음높이의 재현, 구간별 양방향 일치, 앞뒤 박에서 보간한 타건 시각을 반영한다. 같은 마디선과 박 위치에 2/2와 4/4를 적은 후보는 둘의 표기를 기록하고, 마디선이나 음의 박 위치가 충돌하는 근소한 후보들은 반려한다. 이 실험의 지역 후보 10개를 함께 입력했을 때 베토벤은 Noctave, 쇼팽 Op. 29는 Snortum을 선택했다.

`report.json`의 `notation.reference.performed_variants`는 후보의 일반 음표와 다른 실제 검출을 시각·건반·벨로시티·기보 방법과 함께 기록한다. `unconfirmed_edition_heads`에는 후보 악보에만 있는 음과 연주에서의 예상 시각을 남긴다. 이 음들은 일반 음표로 자동 추가되지 않는다. `notation.repeat_layout`은 원전의 0부터 센 마디 방문 순서와 반복 간의 차이를 담는다.

출력 후 센서에서 검출 MIDI와 일치한 건반을 먼저 제외하고, 후보에만 있는 음의 예상 시각 ±50ms를 검사했다. 에튀드의 미확인 음 57개 중 16개, 환상즉흥곡의 41개 중 6개, 베토벤 Noctave판의 17개 중 4개에서 같은 건반의 누락된 센서 타건이 있었다. 이들의 센서 벨로시티 중앙값은 각각 37.5, 23.5, 20이었다. 나머지의 실제 연주 여부에는 루바토와 예상 시각 오차도 영향을 준다. 반대로 판본의 일반 음표와 다른 실제 검출은 에튀드 26개 중 21개, 환상즉흥곡 46개 중 45개, 베토벤 113개 중 112개에서 센서와 일치했다.

```sh
uv run --frozen piano-scribe recording.wav --reference independent-guide.mxl --title test -o outputs/check
uv run benchmarks/smd.py --piece impromptu evaluate --full --check-spacers .benchmark-cache/smd outputs/check/test
uv run benchmarks/reference_audit.py attacks sensors.mid outputs/check/test/performance.mid outputs/check/test/report.json
uv run benchmarks/reference_audit.py playback independently-engraved.musicxml outputs/check/test/score.musicxml
```
