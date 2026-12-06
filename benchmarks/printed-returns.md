# D.C.·D.S.가 적힌 연주의 원래 마디 찾기

Piano Scribe는 한 번의 D.C.(처음으로) 또는 D.S.(세뇨로)와 Fine(끝)이 명시된 피아노 악보에서 연주 순서를 복원한다. 처음부터 끝까지 그대로 연주했거나 기존 도돌이표 해석이 전곡과 일치하면 그 결과를 쓴다. 새로운 복원은 D.C.·D.S.가 마지막 마디에 하나만 있고, Fine과 돌아갈 표지의 위치가 명확할 때 작동한다. Coda, 여러 Fine·Segno, 마디 중간에서 음을 잘라야 하는 지시는 판단을 보류한다.

각 도돌이표를 독립적으로 연주하거나 생략할 수 있게 하고, 돌아간 뒤에도 실제 연주가 뒷받침하는 선택만 남긴다. 두 번 순회하는 편집거리 계산으로 가능한 선택을 비교한다. 돌아가지 않은 모든 기보상 경로보다 전곡 피치열이 뚜렷하게 잘 맞아야 하며, 앞부분·중간·마지막의 음높이와 연주 시간까지 기존 전곡 검사를 통과해야 한다. 귀환 위치는 인쇄된 처음 또는 세뇨 지점으로 한정한다. 최종 리포트의 `notation.repeat_layout.measure_visits`에 원전 마디의 0부터 센 방문 순서가 기록된다.

## 쇼팽 폴로네즈 올림다단조 Op. 26 No. 1

SMD의 462초 전곡 WAV를 기본 CLI로 처리했다. 파일명은 f1.wav이고, 출력 제목은 인쇄용으로 지정했다. 후보 검색에는 연주 MIDI의 음열을 사용했다. 카탈로그가 찾은 두 판본 중 Noctave 판본은 제49마디의 Fine과 제97마디의 D.C. al Fine을 명시한다. Music21은 이 판본의 전체 마디 순서를 읽는 중 `KeyError(98)`를 냈다. 다른 후보에는 D.C.가 없었다. 새 판독은 제25–49마디와 제50–65마디를 처음에 두 번씩 쓰고, 제97마디에서 처음으로 돌아가 제49마디에서 끝냈다. 별도로 녹음된 건반 센서의 음열에서도 제1–24마디에 해당하는 구절의 끝을 44.8초와 404.4초, 제25–49마디에 해당하는 구절의 끝을 100.0초, 154.8초, 459.7초에서 찾았다. [Noctave 입력 판본](https://noctavepiano.com/en/free-library/chopin-polonaise-in-c-sharp-minor-op-26/) · [쇼팽 연구소의 채점용 프랑스 초판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/026-1a-Sm-001.krn)

| 출력과 기준 시간축 | 일치 / 기준 / 출력 | 전곡 F1 |
| --- | ---: | ---: |
| 종전 0.3.1 일반 악보, 초판의 각 마디를 한 번씩 읽음 | 247 / 1,910 / 3,543 | 9.06% |
| 0.3.3 일반 악보, 같은 기준 | 903 / 1,910 / 3,531 | 33.19% |
| 0.3.3 일반 악보, 초판 인코딩의 반복 재생순 | 2,574 / 2,682 / 3,531 | 82.86% |
| 0.3.3 첫 방문 연습보, 초판의 각 마디를 한 번씩 읽음 | 1,833 / 1,910 / 1,940 | 95.22% |

공식 주지표는 위 표의 두 번째 행이다. 일반 악보는 연주한 187마디를 10쪽에 적고, 연습보는 각 원전 마디의 첫 방문을 취해 97마디를 5쪽에 적었다. 녹음에서 친 3,543개 건반을 모두 보존했고 판본에서 두 성부가 같은 건반을 공유한 경우의 음표 머리 120개를 더 기보했다. 전체 3,663개 머리 중 꾸밈음 132개는 주지표의 채점 규칙에서 제외된다. 초판 인코딩의 재생 목록은 처음 두 도돌이표를 반영하고 최종 D.C. 재현은 생략한다. 연습보와 일반 악보의 시간축이 달라 두 지표를 따로 보고한다. 이 녹음은 이전 평가가 공개된 뒤 개발에 사용했다.

## 다른 실연에서의 기본 CLI 확인

ASAP가 공개한 전곡 연주 MIDI를 입력했다. 네 경우 모두 카탈로그가 원곡의 MusicXML을 찾아 선언된 귀환 위치를 사용했고, 일반 PDF와 연습보 PDF를 다시 열었다. 여기서 일치 타건은 선택 판본에 대응하는 일반 음표 수다. 독립 판본과의 전곡 F1은 위 쇼팽 실험에서 산출했다.

| 작품 / 연주 MIDI | 귀환 지시 | 일치 / 실연 타건 | 연주 마디 | 일반 / 연습보 쪽수 |
| --- | --- | ---: | ---: | ---: |
| 베토벤 소나타 11번 3악장, MaximovI05 | D.C. al Fine | 1,857 / 1,954 | 132 | 5 / 2 |
| 베토벤 소나타 28번 2악장, KimHJ03 | D.S. al Fine | 3,356 / 3,459 | 211 | 11 / 5 |
| 베토벤 소나타 7번 3악장, Larionova04 | D.C. al Fine | 1,455 / 1,478 | 201 | 6 / 3 |
| 같은 악장, LeeS04 | D.C. al Fine | 1,456 / 1,480 | 201 | 6 / 3 |

세 악장의 악보와 MIDI는 같은 배포판에서 받았다. [11번 3악장](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Beethoven/Piano_Sonatas/11-3) · [28번 2악장](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Beethoven/Piano_Sonatas/28-2) · [7번 3악장](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Beethoven/Piano_Sonatas/7-3)

## 재현

```sh
uv run --frozen piano-scribe .benchmark-cache/fourth-lockbox/f1.wav \
  --title 'Chopin - Polonaise Op 26 No 1' -o outputs/accuracy-v033
uv run benchmarks/catalogue_evaluation.py score .benchmark-cache/fourth-lockbox/f1.krn \
  'outputs/accuracy-v033/Chopin - Polonaise Op 26 No 1' \
  --sensor .benchmark-cache/fourth-lockbox/f1.mid --native-humdrum --playback
uv run --frozen pytest -q tests/test_reference_return.py tests/test_reference_route.py
```
