# 조플린 두 녹음의 실제 조판과 반복 변주

## 〈The Entertainer〉 사후 실험

조슈아 리프킨의 공개 연주를 0.5.0에서 채보한 MIDI는 2,636타건이다. 공개 전사인 Craig Sapp의 KernScores와 비교한 종전 기본 PDF는 원래 인쇄 순서에서 **4.04%**, 반복을 펼친 연주 순서에서 **5.39%**였다. 같은 MIDI로 독립 판본에서 반복 경로와 음역이 달라진 구간의 음가를 복원하자 기본 5쪽의 연주순은 **94.70%**, 첫 방문만 모은 3쪽 연습 악보의 인쇄순은 **98.69%**가 됐다. 두 결과는 music21과 PDF 조판에 쓰는 Verovio에서 각각 일치했다. 0.5.1을 동결한 뒤 실패 원인을 조사하며 얻은 단일 녹음의 결과다. 라이브 녹음에는 각 타건을 직접 센서로 확인할 정답이 없다. [리프킨 연주](https://www.youtube.com/watch?v=3Hp1Y8R_dCw) · [채점에 사용한 KernScores와 원전 스캔](https://github.com/craigsapp/joplin/tree/ad0840eb97e89fac7e89a94325a3d7526b0dc200) · [반복 시계 실험 원시 결과](broader_notation_ragtime_results.json) · [음가까지 검증한 실험 결과](broader_notation_ragtime_note_values.json)

음열 지문으로 검색한 최상위 판본은 Noctave의 MusicXML로 표본 음형의 96.09%가 일치했다. Noctave의 CC0 1.0 판본은 Chris Sawer가 1902년 초판을 옮겨 퍼블릭 도메인으로 공개한 Mutopia 악보에 기반한다. 검색한 파일 SHA-256은 `9d103a2542bcf6bea7b6af833bb1dd2af6b37ff339bae6051bf4f827074df877`이다. 점수를 계산할 때만 연 별도 KernScores 파일의 SHA-256은 `a9e35c08fc1c835a8bfa638732e5fb73b94d6e55cf72bb09e6c432a69121dd77`이다. 두 전사는 같은 조플린 작품을 옮겼다. 밝힐 수 있는 독립성은 디지털 전사와 편집자 수준이다. [Noctave의 출처와 사용 조건](https://noctavepiano.com/en/sheet-music/joplin-the-entertainer/) · [Mutopia 소스의 저자·초판·퍼블릭 도메인 표기](https://www.mutopiaproject.org/ftp/JoplinS/entertainer/entertainer.ly)

Noctave 원판의 92마디·1,568기보음을 네 반복 표지대로 펼치면 152마디·2,623음이다. 제품의 엄격한 정렬은 연주 타건의 94.73%, 판본 음의 95.27%를 설명했지만 한 구간에 불일치가 집중돼 판본 적용을 거절했다. 다른 두 공개 편곡인 《The Sting》 버전과 2020년판의 지문 일치는 각각 27.34%, 25.78%였다. 인쇄 경로에 맞춘 실제 타건은 각각 72.88%, 40.71%였다. [독립 판본](https://noctavepiano.com/en/sheet-music/joplin-the-entertainer/) · [《The Sting》 편곡](https://musescore.com/user/964956/scores/459581) · [2020년 편곡](https://musescore.com/user/34133357/scores/5966560)

악보 22~36마디의 둘째 방문인 연주 53~67마디가 가장 달랐다. 첫 방문의 음높이와 1/8사분음표 이내 시작 박은 99.33% 일치했다. 둘째 방문은 304타건 중 원 음역에서 201개가 맞았다. 양손을 각각 최대 두 옥타브 이동하는 25개 조합에서 오른손 +12반음이 가장 좋았으나 260개에 그쳐 국소 통과 기준 90%를 충족하지 못했다. 같은 구간의 음을 옥타브와 무관한 12개 음급으로 대응했을 때는 298개가 1/8사분음표 안에 맞았다. 대응한 쌍 중 차이가 +12반음인 것이 77개, +24반음인 것이 34개였다. 같은 박·음급에 여러 음이 겹치는 경우 이 숫자가 연주자가 선택한 손이나 보이싱까지 식별해 주지는 않는다. [구간별 대응 수와 음역 가설](broader_notation_ragtime_results.json)

25·45·65ms로 각각 묶은 화음의 음급 순서와 독립 판본의 반복 순서를 맞춰 세 개의 시계 추정을 얻었다. 세 추정은 같은 녹음과 정렬 알고리즘을 쓰므로 다른 연주의 독립 관측으로 볼 수 없다. 전체 타건에서 세 시계의 최대 차이 95백분위는 0.0072사분음표, 해당 반복에서 0.0061사분음표였다. 반복 외 구간의 엄격한 음높이·시각 일치도 98.37%를 요구 조건과 대조했다. 원 음역에서도 1/8사분음표 안에 맞는 2,495타건은 원판 기보를 이용하고, 나머지는 독립 시계 위에 실제 MIDI 음높이로 기보했다. 2,636타건 전부가 출력되고, 원판의 서로 다른 성부가 같은 건반을 공유하는 2개를 포함해 기본 XML에는 2,638개 음표가 생겼다. [생성 코드](broader_notation_ragtime.py)

| 실제 출력 | 페이지 | music21 인쇄순 | Verovio 인쇄순 | music21 연주순 | Verovio 연주순 |
|---|---:|---:|---:|---:|---:|
| 출시 0.5.0 기본 | 6 | 4.04% | 4.04% | 5.39% | 5.39% |
| 사후 반복 시계, 들린 반복 전부 | 6 | 26.51% | 24.61% | 94.70% | 45.26% |
| 사후 반복 시계와 확인한 음가, 들린 반복 전부 | 5 | 26.51% | 26.51% | 94.70% | 94.70% |
| 두 실험 각각의 원마디 첫 방문 | 3 | 98.69% | 98.69% | 26.74% | 26.74% |

후반 방문이 생략된 연습 악보는 인쇄순 원전 1,572개 중 1,549개를 맞췄고 기보한 음은 1,567개였다. 기본 악보는 연주순 원전 2,629개 중 music21에서 2,494개가 맞았다. 음가를 별도로 대응하지 않은 첫 실험 기본 XML의 53번째 마디까지는 MusicXML 분할값을 더한 시각과 Verovio의 마디 시각이 같았다. 54번째 마디에서 0.09375사분음표, 64번째 마디 이후 0.53125사분음표 차이가 유지됐다. 연습 악보는 92마디 모두 양쪽 마디 시각이 같았다. 전체 페이지의 PDF 콘텐츠 스트림도 열어 확인했다. [판독기별 분모와 일치 수](broader_notation_ragtime_results.json)

두 번째 실험은 이 차이를 본 뒤 설계했다. 이전에 검증한 변주 구간에서 미대응 실제 타건과 판본 음이 1/8사분음표 안에 들어오고, 세 시계가 1/8사분음표 안에 동의하며, 음급이 같고, 음역 차이가 한두 옥타브인 경우를 찾았다. 같은 박의 남은 후보들이 손과 끝 박에서 일치할 때만 그 음가와 손을 사용했다. 이 조건을 통과한 실제 타건 97개의 음높이는 MIDI에서 유지하고 인쇄 음가를 옮겼다. 다시 만든 5쪽 기본 악보에서 두 판독기가 2,638개 음높이·시작 박 전체에 동의했다. 연주순 F1 94.70%에는 악보와 실제 연주의 음역 차이가 반영된다. 이 실험에는 각 손의 위치·손을 뗀 물리적 시각을 독립적으로 확인한 근거가 없다. [음가 추정의 실제 결과와 PDF 해시](broader_notation_ragtime_note_values.json)

| 반례 | 원래 판본을 고정한 결과 | 세 시계 차이 95백분위 | 검색 최상위 |
|---|---|---:|---|
| 다른 실제 곡 〈Maple Leaf Rag〉 | 거절 | 12.4133박 | 〈Maple Leaf Rag〉 |
| 같은 연주 가운데 타건 1/4 삭제 | 거절 | 0.1724박 | 〈The Entertainer〉 |
| 가운데 1/4의 타건 시각을 고정하고 음높이 순서 역전 | 거절 | 2.2500박 | 〈The Entertainer〉 |

세 반례는 모두 동일한 Noctave 〈The Entertainer〉 판본을 제시해 구간 검증도 실제 실행했다. 검색과 별개로 올바른 음형 순서가 필요한지를 점검한 대조다. 이 세 건과 한 양성 녹음으로 다른 작품이나 다른 연주자에 대한 오수락률을 추정할 수 없다. [통제 입력의 해시와 구간별 증거](broader_notation_ragtime_controls.json)

### 재현

저장소 루트에서 0.5.0의 기존 공개 실험 디렉터리와 설치된 일반 가상환경을 사용한다. 생성 단계는 연주 MIDI와 공개 카탈로그를 열며 채점용 파일을 인자로 받지 않는다. 산출물은 `score.musicxml`, `score.pdf`, `practice.musicxml`, `practice.pdf`, `experiment.json`이다. 네 파일을 만든 뒤 별도 채점기에서 공개 KernScores와 비교한다. PDF 메타데이터와 SVG 내부 식별자가 달라지면 재실행한 PDF 파일의 SHA는 달라질 수 있어 페이지의 콘텐츠와 두 판독 결과도 비교한다. [생성·음성 대조](broader_notation_ragtime.py) · [채점기](broader_notation_ragtime_grade.py)

```sh
midi_path='outputs/accuracy-v05/ragtime/Joplin - The Entertainer/performance.mid'
maple_path='outputs/accuracy-v05/ragtime/Joplin - Maple Leaf Rag/performance.mid'
baseline_xml='outputs/accuracy-v05/ragtime/Joplin - The Entertainer/score.musicxml'
result_dir='outputs/broader-notation/entertainer-posthoc'
PYTHONPATH=src .venv/bin/python benchmarks/broader_notation_ragtime.py "$midi_path" "$result_dir"
PYTHONPATH=src .venv/bin/python benchmarks/broader_notation_ragtime.py "$midi_path" \
  "$result_dir/controls.json" --wrong-midi "$maple_path"
PYTHONPATH=src:benchmarks uv run --no-project --python 3.11 --with mido==1.3.3 --with mir-eval==0.8.2 \
  --with music21==9.9.1 --with pikepdf==10.0.2 --with pretty-midi==0.2.11.post0 \
  --with remotezip==0.12.3 --with verovio==6.4.1 python benchmarks/broader_notation_ragtime_grade.py \
  .benchmark-cache/input-study/entertainer.krn "$baseline_xml" "$result_dir" "$result_dir/grade.json"
```

두 번째 실험의 출력 경로는 `outputs/broader-notation/entertainer-posthoc-note-values`다. 아래 명령으로 97개 음가 대응을 포함한 파일을 만든 뒤 위 채점 명령의 `result_dir`를 새 경로로 지정해 비교한다.

```sh
result_dir='outputs/broader-notation/entertainer-posthoc-note-values'
PYTHONPATH=src .venv/bin/python benchmarks/broader_notation_ragtime.py "$midi_path" "$result_dir" --repeat-note-values
```

## 〈Maple Leaf Rag〉의 MusicXML 조판 수정

0.5.0이 만든 기본 MusicXML의 음표·쉼표 2,934개를 검사했다. `duration/divisions`를 분수로 계산한 실제 음가와 `type`, 부점, `time-modification`으로 계산한 음가가 모두 같았다. 두 끝 마디가 0.5박과 1.5박으로 서로 보완됐고 중간 143마디는 정확히 2박이었다. 3:2 비율의 128분음표 한 개와 64분음표 한 개가 한 묶음을 이루지만 시작·끝 `tuplet`이 생략된 곳이 11곳 있었다. Verovio의 마디 시각은 묶음마다 1/32사분음표씩 늦어졌다. 마지막 타건은 music21에서 287.5박, Verovio에서 287.84375박이었다. MusicXML은 발음 길이 비율과 보이는 잇단음표 그룹을 별도 요소로 표현한다. [W3C 음가의 비율](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/time-modification/) · [W3C 잇단음표 기보](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/tuplet/)

0.5.1의 조판 단계는 같은 파트·마디·보표·성부 안에서 정확한 유리수 음가로 한 그룹을 완결하는 미표기 묶음에만 시작·끝을 추가한다. 이전/이후 22개 실제 XML에서 새 경계 이외의 원래 요소와 속성을 모두 비교하고 두 번째 실행이 추가한 묶음이 0인지 확인했다. Maple 기본 11개와 연습 5개를 복구했다. 기본 연주순 Verovio F1은 36.43%에서 98.91%, 연습 인쇄순은 50.02%에서 98.90%가 됐다. music21 점수는 각각 98.91%, 98.90%였다. 두 판독기 간 대응은 기본 2,576개 전부, 연습 1,498개 전부였다. 다른 곡의 두 판독기 간에는 BWV 875에서 7.50%, 베토벤 Op.27/1 III에서 27.62%만 일치해 판독기 차이의 여러 원인이 남는다. [제품 구현](../src/piano_scribe/score_tuplets.py) · [마디별 시각·무변형·두 판독 원시 결과](broader_notation_tuplets.json) · [릴리스 전곡 재조판](release-051.md)
