# 3·4보표로 기보한 피아노 독주

ASAP의 3·4보표 독주곡 7개와 그 곡에 공개된 실제 연주 MIDI 46개를 대조했다. 악보에서 합성한 `midi_score.mid`는 제외했다. 각 연주의 후보는 같은 곡의 ASAP 입력판이다. 전곡 정렬을 통과한 3개는 곡명을 주지 않은 공개 카탈로그 검색과 `--reference`를 지정한 공식 CLI 양쪽에서 PDF까지 생성했다. 독립 채점에는 ASAP 파일 하나만 `--reference`로 전달한 출력을 사용했다. 별도의 자동 검색 실험에서는 헝가리 광시곡의 Noctave판도 검색 후보였고 최종 선택은 ASAP판이었다. 이 실험은 음원에서 건반을 검출하는 단계 이후를 측정한다. [ASAP 고정 버전과 이용 조건](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8)

| 작품 | 채택 / 실제 연주 | 보표에서 확인한 내용 |
| --- | ---: | --- |
| 리스트, 곤돌리에라 | 0 / 2 | 네 보표 가운데 아래 두 보표에만 타건이 있다. 두 연주 모두 일부 구간에서 기준 음표와 일치한 타건이 약 68%였다. |
| 리스트, 헝가리 광시곡 6번 | 2 / 3 | 네 보표 가운데 두 보표가 제58–61·66–69마디에 `Ossia` 대체 구절을 제시한다. 두 연주 모두 두 곳의 대체 구절을 택했다. |
| 리스트, 초절기교 연습곡 4번 마제파 | 0 / 11 | 위쪽 보조 보표가 독립된 건반 124개를 적는다. 약 6,300개 일반 타건을 대응시킨 연주도 후반의 일부 구간에서 60% 전후에 그쳤다. |
| 라벨, 밤의 가스파르 중 물의 요정 | 1 / 7 | 서로 다른 MusicXML 파트로 저장된 세 보표 중 추가 선율은 전체 95마디 중 9마디에 등장한다. |
| 라벨, 거울 중 바다 위의 조각배 | 0 / 3 | 세 번째 보표는 비어 있다. 실제 연주의 여러 구간에서 두 개의 주 보표와 일치하는 타건이 부족했다. |
| 라벨, 거울 중 어릿광대의 아침 노래 | 0 / 10 | 세 번째 보표는 비어 있다. 연속한 여러 구간에서 기보 음표와 타건의 일치율이 낮았다. |
| 스크랴빈, 소나타 5번 | 0 / 10 | 보조 보표의 추가 음표는 13개다. 곡 경계 또는 구간별 대응 검사에서 모든 연주가 반려됐다. |

작품별 PDF 결과와 각 음표의 수는 다음과 같다. 추가 성부는 한 건반을 동시에 누른 타건을 입력판이 두 성부에 따로 표기한 사례다. 꾸밈음은 입력 MIDI에서 확인한 타건이다. [헝가리 광시곡 원전·공연](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Liszt/Hungarian_Rhapsodies/6) · [물의 요정 원전·공연](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Ravel/Gaspard_de_la_Nuit/1_Ondine)

| 연주 MIDI | 타건 | 일반음 대응 | 꾸밈음 | 추가 성부 | 인쇄 음표 | 보조 보표 대응 | 마디 / A4 쪽 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `KaiRuiR04.mid` · 헝가리 광시곡 6번 | 5,247 | 4,967 | 62 | 49 | 5,296 | 145 / 160 | 257 / 12 |
| `Ye04.mid` · 같은 작품 | 4,965 | 4,555 | 34 | 49 | 5,014 | 74 / 80 | 225 / 13 |
| `KharselM09.mid` · 물의 요정 | 4,716 | 4,448 | 57 | 70 | 4,786 | 354 / 432 | 95 / 17 |

**판본 독립 평가.** 헝가리 광시곡 ASAP 입력판은 MuseScore 5215854에서 왔다. 다른 입력자인 MuseScore 6095381의 Noctave판을 출력 이후 채점에 사용했다. 같은 건반과 기보 시작박 ±1/16의 전곡 일대일 대응으로 평가했다. 채점판은 인쇄된 일반 음표 4,659개다. Kai Rui의 결과는 818개가 일치해 F1 **16.54%**, Ye는 928개가 일치해 **19.26%**였다. 채점판의 도돌이를 실제로 펼치면 기준 음표 5,071개에서 1,004개·1,036개가 일치해 각각 **19.49%·20.61%**였다. Kai Rui는 32마디를 반복했고 Ye는 건너뛰었다. [ASAP에 적힌 입력판](https://musescore.com/user/2749876/scores/5215854) · [Noctave 채점판](https://noctavepiano.com/en/sheet-music/liszt-rhapsodie-hongroise-6/) · [Noctave가 인용한 원래 입력자](https://musescore.com/user/33306646/scores/6095381)

두 독립 판본은 카덴차를 서로 다른 음가와 마디 길이로 적었다. 예컨대 제101마디 시작은 ASAP판에서 286.515박, Noctave판에서는 268.529박이다. 대체 구절을 반영한 ASAP판 자체를 Noctave판에 대조해도 931개 음표가 일치해 19.71%였다. 반면 출력의 시작박을 **실제 입력에 사용한 ASAP판**과 대조한 F1은 Kai Rui 96.35%, Ye 94.28%, Kharsel 93.31%였다. 이 수치는 입력판에 대한 출력 충실도를 나타낸다.

라벨의 독립 채점판은 PDMX의 CC0 악보 5251622다. ASAP 입력은 Finale로 저장한 3보표 악보이고, 채점판은 별도의 MuseScore 악보로 세 악장이 한 파일에 들어 있다. 채점판 자체의 제1악장 종지선과 다음 마디 번호가 1로 되돌아가는 지점에서 자르면 실제 99개 MusicXML 마디 요소가 남는다. 마지막 인쇄 마디 번호는 94다. Kharsel의 연주 출력은 기준 일반음 5,099개 가운데 1,769개가 일치했고 출력 일반음은 4,729개였다. 전곡 F1은 **36.00%**였다. 두 판본 자체의 같은 비교는 39.05%다. [PDMX 데이터와 판본별 라이선스](https://zenodo.org/records/15571083) · [독립 채점판과 MXL 다운로드](https://scorebase.org/scores/209605)

**출력 점검.** 내보내기 과정에서 Music21이 긴 카덴차에 쉼표를 넣어 6.5박 마디를 29.75박으로 늘리는 사례를 발견했다. 생성한 MusicXML의 마디 길이를 정렬 결과와 대조한 후, 차이가 생기면 기존에 배치한 음표와 쉼표를 보존하는 방식으로 내보낸다. Ye의 225마디 모두에서 목표 마디 길이가 복구됐다. 헝가리 광시곡과 물의 요정의 PDF 중간 페이지에서 음표·보조선이 조밀하게 겹치는 구절도 확인했다. 원전에 있는 세 보표의 선율을 두 보표에 옮긴 구간에는 수동 조판이 필요하다.

공개 카탈로그에는 위 두 작품의 검증한 파일 해시만 추가한다. 지역 파일에서는 같은 피아노 파트의 3·4보표를 해석할 수 있다. 서로 다른 악기 파트에 걸친 보표는 검증한 독주 판본에서만 합친다. 명시된 `Ossia`는 원래 구절과 대체 구절을 따로 연주에 대조한다. 독립 보조선이 있으면 해당 보표 음표의 65% 이상이 실제 같은 건반과 대응해야 한다.

## 재현

`ASAP`는 위 고정 버전을 받은 데이터셋 디렉터리다. `--piece`로 원하는 작품 한 개를 선택할 수 있다. 첫 명령은 일치한 연주와 반려한 연주를 모두 JSON Lines로 기록한다.

```sh
uv run --frozen python benchmarks/multistaff_corpus.py "$ASAP" > multistaff-results.jsonl
uv run --frozen piano-scribe "$ASAP/Liszt/Hungarian_Rhapsodies/6/KaiRuiR04.mid" --reference "$ASAP/Liszt/Hungarian_Rhapsodies/6/xml_score.musicxml" --title Example -o outputs/multistaff
uv run benchmarks/reference_audit.py written independent-rhapsody.mxl outputs/multistaff/Example/score.musicxml
uv run benchmarks/reference_audit.py playback independent-rhapsody.mxl outputs/multistaff/Example/score.musicxml
uv run benchmarks/reference_audit.py first-movement pdmx-gaspard.mxl pdmx-ondine.musicxml
uv run benchmarks/reference_audit.py written pdmx-ondine.musicxml 'outputs/accuracy/reference-multistaff-final/reference/Ondine - Kharsel/score.musicxml'
```

채점에 사용한 헝가리 광시곡 Noctave MXL의 SHA-256은 `2ffd94ad6d17f5d0192d5ab48a7b495f5e2bd21caec30db4c9c0dbcb536429eb`이다. PDMX 세 악장 전체 MXL은 `4553590fe01cfd00ca950ec778c773dceccdab81e6ac20400e72030f919c6e79`다.
