# 일부 마디에서 판본과 연주가 달라질 때

샤마유의 라벨 〈물의 요정〉에서 자동 선택한 ASAP판과 실제 타건을 부분 정렬해 **95마디, 16쪽**의 기본 PDF를 생성했다. 원본 0.3.3의 314마디 악보와 같은 독립 PDMX 전곡으로 채점한 음높이·시작박 F1은 **4.79%에서 36.43%**로 올랐다. 타건을 검출한 MIDI는 두 실험에서 동일하다. 이 녹음에는 같은 연주의 센서 정답이 없어 음향 검출 정확도는 산출할 수 없다. 이 녹음과 채점판은 이전 진단에서 이미 공개한 개발 재시험에 해당한다. [원 녹음](https://www.youtube.com/watch?v=h95vM_zxe2M) · [ASAP의 별도 입력판](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Ravel/Gaspard_de_la_Nuit/1_Ondine) · [PDMX 채점판](https://scorebase.org/scores/209605)

## 샤마유 전곡 비교

같은 건반과 기보 시작박 ±1/16을 만족하는 일반음끼리 일대일로 대응한다. 아래의 개수는 일치한 음 / 채점판 일반음 / 출력 일반음 순서다. 독립 PDMX는 출력을 완성한 뒤 별도 프로세스에서 열었다. 입력 ASAP판 자체의 F1은 해당 판본을 얼마나 충실히 기보했는지 보여준다. [채점 정의](accuracy-upgrade.md) · [원시 결과](local-alignment-results.json)

| 방법 | 독립 PDMX 음 개수 | 독립 F1 | 입력 ASAP 음 개수 | 입력판 F1 |
| --- | ---: | ---: | ---: | ---: |
| 0.3.3 기본 동작, 판본 거절 | 232 / 5,099 / 4,592 | 4.79% | — | — |
| 해당 창의 엄격 기준만 해제하고 전곡에 판본 박 적용 | 1,769 / 5,099 / 4,614 | 36.43% | 4,470 / 4,955 / 4,614 | 93.43% |
| 공개 Parangonar 3.4.0 DualDTW, 같은 입력·조판기 | 1,755 / 5,099 / 4,617 | 36.13% | 4,457 / 4,955 / 4,617 | 93.13% |
| 구간 양옆·내부를 독립적으로 대조한 제품 경로 | 1,769 / 5,099 / 4,614 | **36.43%** | 4,463 / 4,955 / 4,614 | 93.28% |

0.3.3은 전곡 타건 4,592개 중 4,448개를 판본과 대응시켰다. 한 창에서 판본 음표 97개 중 63개만 확인되어 전체를 거절했다. 새 경로는 183.00–187.75박, 연주 204.39–209.48초를 국소적으로 처리했다. 판본의 인쇄 번호는 56–57마디, 출력에서 처음부터 센 순서는 58–59마디다. 이 안에서 36타건은 세 가지 정렬이 일치했고 43타건은 연주 시각으로 위치를 추정했다. 최종 악보에는 입력 4,592타건이 모두 있고 같은 건반을 나눠 적는 성부 음머리 69개를 더했다. 꾸밈음 47개를 제외해 일반음 4,614개가 된다.

단순 허용 출력과 새 출력의 음높이·시작박 다중집합에서 위치가 달라진 일반음은 **19개**이고 모두 183.0625–186.75박 안에 있다. 두 방식의 독립 F1은 같다. 서로 다른 두 입력 악보 자체를 같은 지표로 비교해도 39.05%다. 판본별 음표 수와 카덴차 길이·마디 기준이 달라 생기는 누적 차이까지 해소해야 99%를 논할 수 있다. [두 판본에 대한 종전 측정](reference-multistaff.md)

## 연구에서 적용한 방식

- Nakamura·Yoshii·Katayose는 1차 정렬에서 오류가 몰린 구간을 찾아 성부 정보를 활용해 국소 재정렬했다. 여기서는 낮은 일치율의 구간을 표시하고 두 음역의 정방향·역방향 대응과 전곡 대응이 모두 같은 음만 판본의 박에 배치했다. [ISMIR 2017 논문](https://eita-nakamura.github.io/articles/EN_etal_ErrorDetectionAndRealignment_ISMIR2017.pdf)
- Niedermayer·Widmer는 신뢰할 수 있는 음을 고정하고 그 사이를 다시 맞췄다. 이 구현은 다섯 음의 순서가 악보와 연주 양쪽에서 유일한지 검사한다. 불확실한 구간의 좌우 모두에서 독립적으로 시작박을 확인하고 구간 안에서도 대응 음 사이가 1.5박을 넘게 비거나 국소 속도 변화가 과도하면 판본을 보류한다. 악보에서 한 번 나오는 12음 구절이 실제 연주에서 가까이 두 번 나오면 반복 경로가 해결될 때까지 보류한다. [ISMIR 2010 논문](https://ismir2010.ismir.net/proceedings/ismir2010-71.pdf)
- 동적 시간 정합으로 연주 속도를 따라가는 접근과 공개 정렬 라이브러리를 검토하고, Parangonar의 배포 구현을 같은 MIDI와 같은 ASAP 악보에 실행했다. DualDTW가 4,381개 일반음 대응을 찾는 데 12.08초가 걸렸다. 이 시간은 MusicXML 열기와 조판을 제외한 한 번의 정렬이다. [Dixon, DAFx 2005](https://www.dafx.de/paper-archive/2005/P_092.pdf) · [Parangonar 소스](https://github.com/sildater/parangonar) · [구현별 참고문헌](https://github.com/sildater/parangonar/blob/main/refs.md)

전곡·양끝 일치 검사는 그대로 적용한다. 국소 처리는 점검할 음표가 전체의 1/8 이내인 경우에만 시도한다. 실제 타건 가운데 대응이 불확실한 음은 검증한 인접 타건 시각으로 박을 보간한 뒤, 그 구간 타건의 85%를 1/32박 안에서 설명하는 세분을 찾는다. 전곡에서 통과하는 다른 판본이나 반복 경로가 있으면 그것을 우선한다. 결과의 `notation.catalogue.locally_inferred_passages`에는 마디, 초, 박, 독립 대응 타건 수와 보간 타건 수가 남는다.

## 실제 센서와 편집 대조

기존에 공개한 ASAP 7개 작품의 건반 센서 MIDI 46개 전부를 재생했다. 악보를 재생한 합성 MIDI는 연주 표본에서 제외했다. 엄격한 판본을 채택한 기존 3개는 헝가리 광시곡 6번의 Kai Rui와 Ye, 〈물의 요정〉의 Kharsel이다. 새 방식이 이 집단에서 추가로 건진 연주는 **0개**였다. 단순 60% 기준은 곤돌리에라의 LeungM12M과 헝가리 광시곡의 LiA09M까지 채택했다. 60%로 추가 채택한 LiA09M에 ASAP만 입력해 출력한 일반음 5,337개를 별도 계보의 Noctave 4,659음과 대조했을 때 813음이 맞아 F1은 16.27%였다. 수락 건수는 독립 악보 F1과 별도다. Kharsel의 경우 공식 박 주석 중 XML 마디선과 대응된 93개를 검사해 81개가 100ms 이내였다. 반복 경로나 XML과 MIDI의 마디선이 다른 연주는 이 집계에서 뺐다. [ASAP 파일과 이용 조건](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8) · [7작품별 기존 검증](reference-multistaff.md)

Kharsel의 동일 연주를 추가로 편집했다. 25%, 50%, 75% 지점에서 각각 공식 박 주석을 경계로 4박을 잘라내거나, 그 구절을 반복하거나, 리스트를 연주한 Ye의 같은 길이 조각을 삽입했다. 다른 세 변형은 같은 하성부와 연주 시각을 두고 상성부만 장3도 올렸다. 편집 자체로 정답을 아는 대조이며, 독립 실연 수를 늘리는 데 합산하지 않았다.

| 경우 | 표본 | 기존 엄격 채택 | 창 60% 완화 채택 | 구간 확인 후 채택 |
| --- | ---: | ---: | ---: | ---: |
| 편집 전 원곡 | 1 | 1 | 1 | 1 |
| 낮은 성부·박을 유지한 상성부 변형 | 3 | 1 | 3 | **3** |
| 시작·끝·중간 절단, 다른 곡 | 6 | 0 | 0 | 0 |
| 기보하지 않은 중간 반복 | 3 | 0 | 1 | 0 |
| 같은 길이의 타곡 구절로 교체 | 3 | 0 | 1 | 0 |

4박짜리 구절에 독주자가 다른 장식음을 붙여 두 번 연주하는 경우처럼 열두 음이 이어서 일치하지 않는 반복까지 이 대조가 보장하지는 않는다. 별도의 이전 하이든 실연과 Peters 1880 OMR 대조에서는 새 경로도 해당 판본을 거절했다. 당시 일반음·장식음 대응은 88.27%였고 끝부분과 OMR 마디 길이에도 차이가 있다. [하이든 악보별 검증](haydn-independent.md)

## ASAP의 8va와 음역

완성 악보와 별도로 ASAP 입력의 위쪽 보표를 조사했다. 인쇄 56·57마디 원문과 music21에서 읽은 최고음은 둘 다 MIDI 100이다. 다음 인쇄 58·59마디에서 표준 피아노 최고음 108을 넘는 음머리가 각각 4개와 6개 나온다. 최고는 118이다. 같은 배포본의 악보 재생 MIDI에도 같은 범위의 10음이 있고 Kharsel 센서와 샤마유 음향 추정 MIDI 최고음은 각각 105다. music21의 해당 파트는 이미 실음이며 `toSoundingPitch()` 결과와 원문 음높이가 일치한다. 8va 표시는 인쇄 56마디부터 등장한다. MusicXML의 `octave-shift`는 음표 데이터에 대한 표기 방향을 지정한다. 파서에 8va를 한 번 더 적용하거나 악보 전체의 고음을 일괄 이조할 근거는 확인되지 않았다. [W3C MusicXML 4.0의 octave-shift 정의](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/octave-shift/)

## 재현

`ASAP`에 고정 판본 체크아웃 위치를 지정한다. 편집 대조와 자연 실연은 동일 제품 코드를 호출한다. 비교용 도구는 제품 실행 의존성에 포함되지 않는다.

```sh
uv run --frozen python benchmarks/local_alignment_cases.py "$ASAP"
uv run --frozen python benchmarks/local_alignment_controls.py "$ASAP"
uv run --frozen piano-scribe \
  'outputs/accuracy-v033/youtube/Bertrand Chamayou - Ravel Ondine/performance.mid' \
  -o outputs/accuracy-passage-final --title 'Bertrand Chamayou - Ravel Ondine'
uv run --offline benchmarks/reference_audit.py written \
  .benchmark-cache/independent-editions/ravel-ondine-pdmx.musicxml \
  'outputs/accuracy-passage-final/Bertrand Chamayou - Ravel Ondine/score.musicxml'
uv pip install --target .benchmark-cache/local-alignment-tools --no-deps \
  'parangonar==3.4.0' 'partitura==1.9.0' lark-parser xmlschema elementpath
PYTHONPATH=.benchmark-cache/local-alignment-tools uv run --frozen python \
  benchmarks/local_alignment_dualdtw.py \
  'outputs/accuracy-v033/youtube/Bertrand Chamayou - Ravel Ondine/performance.mid' \
  "$ASAP/Ravel/Gaspard_de_la_Nuit/1_Ondine/xml_score.musicxml" \
  .benchmark-cache/local-alignment/ondine-dualdtw.musicxml
```
