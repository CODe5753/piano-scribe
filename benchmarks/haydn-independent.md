# 하이든 소나타 Hob. XVI:52 제1악장, 독립 판본 실험

네 곡의 시험이 끝난 뒤, 동일한 485.52초 녹음에서 이미 검출한 4,501개 타건으로 재실행했다. 출판 계보가 확인되는 지역 후보 두 개를 만들었다. Audiveris 5.11.0으로 루이 쾰러 편집 Peters 1880년판의 PDF 3–9쪽과 루트비히 클레·지크문트 레베르트 편집 Schirmer 1894년판의 PDF 7–13쪽을 각각 MusicXML로 읽었다. 두 판본 모두 해당 일곱 쪽이 제1악장 전부이고 다음 쪽에서 Adagio가 시작한다. 두 스캔은 퍼블릭 도메인이며 채점에 쓴 Sapp 전사본의 원본인 Universal 1901년판보다 먼저 출판됐다. [Peters 도서관 원본](https://hdl.handle.net/1802/17957) · [Schirmer 원본](https://ks15.imslp.org/files/imglnks/usimg/e/e9/IMSLP475005-PMLP770895-haydn20pianosonatasBk.1.pdf) · [Audiveris 5.11.0](https://github.com/Audiveris/audiveris/releases/tag/5.11.0) · [독립 채점판](https://github.com/craigsapp/haydn-piano-sonatas/blob/299abc8f11eed4982f9fcddf2fc519b7b50b6214/kern/sonata62-1.krn)

| 실행 | PDF | 인쇄순 전곡 F1 | 도돌이 재생순 전곡 F1 |
| --- | ---: | ---: | ---: |
| Peters 원시 OMR, 정상 정렬 거절 후 자동 채보 | 13쪽 | 2.69% (105개 일치) | 3.50% (158개) |
| Schirmer OMR 중 피아노 파트, 정상 정렬 거절 후 자동 채보 | 13쪽 | 2.69% (105개) | 3.50% (158개) |
| Peters OMR을 임시 허용한 진단 1회 | 15쪽 | 8.39% (328개) | 9.66% (437개) |

Peters OMR은 피아노 양손, 116마디, 제43마디 끝 도돌이표를 읽었다. 반복을 펼치면 159마디다. 원래 정렬기가 같은 건반에 대응한 일반음 3,969개와 실제 꾸밈음 4개를 발견했다. 타건의 88.27%였고 가장 약한 구간은 55.1%였다. 강제 실험에서는 이 대응과 박 보간 결과를 평소 그대로 사용하고 마지막 채택 조건만 측정용 프로세스에서 생략했다. 4,501개 실제 타건과 한 건반을 공유하는 추가 성부 11개를 보존했다. 인쇄순 기준음 3,311개, 재생순 기준음 4,540개와 같은 건반·시작박 ±1/16으로 비교했다. 강제 허용에 따른 상승폭은 5.70·6.16%p였다. Peters OMR의 40개 마디에서 가져온 길이가 4박과 달랐고 마지막 마디의 시작이 채점판의 460박에서 469.479박으로 밀렸다. 출력 첫 쪽에도 보조선이 길게 이어지고 페달 기호가 겹치는 구절이 보인다. Schirmer 원시 OMR은 정체가 불분명한 `Voice` 파트 2개를 만들어 직접 입력에서 거절됐다. 피아노 파트만 추출해도 전체 타건을 충분히 설명하지 못했다. 로컬 PDF는 `outputs/fourth-haydn-independent/Peters 1880 - forced diagnostic/score.pdf`와 `outputs/fourth-haydn-independent/Peters OMR/score.pdf`에 있다.

**계보 미확인 MIDI 진단.** Marty Weimer가 1996년 1월 31일 입력한 공개 MIDI는 박당 240틱, 양손 2개 트랙, 3,328타건이다. 파일에 기재한 입력자와 날짜는 확인했고 사용한 인쇄판은 확인하지 못했다. MIDI의 원래 틱을 유지하고 위 두 역사적 스캔에서 확인한 제43마디 반복표를 붙인 경우 정상 정렬기가 채택했다. 인쇄순 F1은 32.30%, 재생순은 96.48%였다. 도돌이마다 첫 연주를 남긴 연습보의 인쇄순 F1은 Peters 강제 진단에서 14.76%, Weimer에서 96.63%였다. Weimer 결과는 독립 판본 집계에서 제외했다. 어떤 후보도 공개 카탈로그에 추가하지 않았다. [Weimer MIDI 파일](https://github.com/SybilZhang123/Piano_Sonata_17_19c_MIDI_File/blob/main/Haydn%20E-flat%20major%20Hob.%20XVI%EF%BC%9A52%201st%20Mov.mid)

두 스캔의 악장 PDF와 OMR 결과, 동결된 녹음에만 적용되는 진단 스크립트, `--native-humdrum --playback` 채점 JSON은 `.benchmark-cache/fourth-lockbox/haydn-independent/`에 있다. Peters 입력 MXL의 SHA-256은 `5563c012ceb3a889021afaf8834b1ef89078a7bb8677adbf95e8874420d735de`다.


## Peters 마디 길이 보정

1880년판 일곱 쪽을 다시 확인했다. 제1악장에는 4/4 외의 박자표나 자유박 카덴차·못갖춘마디 표시가 보이지 않았다. 제43마디의 도돌이 앞은 여덟분음표와 여덟분쉼표 세 쌍 뒤의 사분쉼표로 4박을 채운다. 제57마디는 왼손의 16분음표 16개, 제116마디는 사분음표·화음 세 번과 사분쉼표로 4박을 확인했다. 원시 OMR에서 4박보다 긴 마디는 25개, 짧은 마디는 종지를 포함해 16개였다. Peters 스캔과 OMR만 보고 두 후보를 만들었다. 두 후보 모두 원래 건반·손·성부·타이의 순서와 일반 타건 3,244개, 꾸밈표 3개를 유지했고, 재독한 116개 마디는 양손 모두 정확히 4박이었다. 후보의 SHA-256을 기록한 뒤 같은 녹음에서 검출한 4,501타건에 적용했다. [Peters 인쇄본](https://hdl.handle.net/1802/17957)

| Peters 참조 실행 | 인쇄순 F1 | 재생순 F1 | 첫 방문 연습보 인쇄순 F1 | 본보 / 연습보 |
| --- | ---: | ---: | ---: | ---: |
| 두 보정 후보의 정상 CLI, 각각 거절 후 자동 채보 | 2.69% (105) | 3.50% (158) | 생성되지 않음 | 13쪽 / — |
| 원시 OMR의 159마디 정렬을 임시 허용 | 8.39% (328) | 9.66% (437) | 14.76% (487) | 15쪽 / 11쪽 |
| 잘못 읽은 마디 전체의 음 위치·길이를 4박에 비례 조정, 정렬 임시 허용 | 24.89% (973) | 72.91% (3,298) | 72.49% (2,391) | 15쪽 / 11쪽 |
| 4박을 넘긴 성부만 비례 축소하고 짧은 마디 끝에 숨김쉼표 추가, 정렬 임시 허용 | 27.09% (1,059) | 79.78% (3,609) | 79.49% (2,622) | 15쪽 / 11쪽 |

괄호는 같은 건반·시작박 ±1/16에 대응한 음표 수다. 성부별 보정에서는 4박 이내에 들어온 성부의 원래 음 위치를 유지했다. 두 방식 모두 반복을 펼친 159마디 출력과 첫 방문만 취한 116마디 연습보를 만들었다. 성부별 보정 후에도 연주 끝 24타건에서 참조와 대응한 것은 13개였고, 연습보 첫 쪽의 제10마디에는 비례 축소로 120잇단음표가 생겼다. 이번 보정은 누적 마디 밀림에 따른 손실을 줄였지만 자동 채택하거나 교정 없이 연습용으로 배포할 수준에는 이르지 못했다.

후보와 판본별 검증 수치는 위 로컬 캐시의 `peters-normalization-freeze.json`, `peters-normalized-*-native.json`, `peters-*-practice-native.json`에 있다. 생성 결과는 `outputs/fourth-haydn-independent/Peters voices normalized - diagnostic/`의 `score.pdf`, `practice.pdf`에서 확인할 수 있다.

저장소 루트에서 다음 명령으로 두 참조 후보를 다시 만든다. Python 3.11 표준 라이브러리만 사용하며, 프로그램은 입력 MXL의 SHA-256을 먼저 확인한다. 아래 실행 결과의 두 MusicXML과 JSON은 채점에 사용한 동결본과 바이트 단위로 일치했다. [재현 스크립트](peters_omr_trial.py)

```sh
python3.11 benchmarks/peters_omr_trial.py \
  .benchmark-cache/fourth-lockbox/haydn-independent/peters-1880.mxl \
  /tmp/peters-omr-trial
```
