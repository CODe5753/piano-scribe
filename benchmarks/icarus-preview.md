# Tony Ann 〈ICARUS〉 공식 미리보기와 채보본 비교

요청받은 3분 19.8초 영상을 기본 CLI에 넣어 생성한 5쪽 PDF를, Tony Ann이 출판한 공식 악보 첫 페이지의 **1–14마디**와 대조했다. 원전 화면에서 직접 읽은 주 타건은 321개, 생성본 같은 마디의 타건은 342개다. 음높이와 시작 박이 맞은 수는 MusicXML을 music21으로 읽으면 **140개(F1 42.23%)**, PDF 조판기 Verovio의 시간맵으로 읽으면 **27개(F1 8.14%)**였다. 이 수치는 공개된 14마디에 한정된다. [원본 영상](https://www.youtube.com/watch?v=3T2Lyho_91Y) · [작곡가의 공식 악보 목록](https://www.tonyann.com/originals) · [Musicnotes의 작곡가 발행판 MN0283420](https://www.musicnotes.com/sheetmusic/tony-ann/icarus/MN0283420) · [정상 공개된 첫 페이지](https://www.musicnotes.com/images/productimages/large/mtd/mn0283420.gif)

| 1–14마디의 비교 조건 | 위 보표 매치 / 원전·생성 | 아래 보표 매치 / 원전·생성 | 양손 합산 F1 |
|---|---:|---:|---:|
| MusicXML에서 읽은 절대 박 | 70 / 113·164 | 70 / 208·178 | 42.23% |
| PDF 조판기의 절대 박 | 9 / 113·164 | 18 / 208·178 | 8.14% |
| 조판기에서 각 마디 시작을 원전 위치로 되돌린 진단 | 56 / 113·164 | 62 / 208·178 | 35.60% |

양손 합산은 정확한 MIDI 음높이와 ±1/16 **4분음표**의 시작 시각으로 1대1 매칭했다. 시작 박을 무시하고 같은 마디에서 같은 음높이의 출현 횟수만 비교하면 259개가 일치한다(F1 78.13%). 익숙한 음이 있어도 연속된 박 안에 제자리에 놓였는지는 별도로 볼 필요가 있다. [마디별 원시 개수](icarus-preview-results.json)

- **첫 마디**의 오른손 4분음표 네 개는 모두 맞았다. 원전의 아래 보표는 비어 있는데 생성본은 마지막 박에 두 음을 더 적었다. 원전의 시작 셈여림은 *mf*이고 네 음에 테누토가 있다. 생성본은 *p*로 시작하며 이 네 테누토를 생략했다.
- **둘째 마디**에서 원전 왼손은 한 박에 네 개의 16분음표를 연주한다. 생성본은 주로 한 박에 세 개를 배치해 왼손 16개 중 절대 박까지 맞은 음이 0개였다. 미리보기에는 셋잇단 표기가 없는데 생성 XML의 해당 14마디에서는 342개 중 186개에 3:2 음가가 붙었다.
- **조판기에서 읽은 박**도 누적해서 벌어졌다. 4마디 시작은 원전·music21 12박, Verovio 13.5박이었다. 15마디 시작에서는 56박과 70.375박으로 차이가 커졌다. PDF의 시각적 배치와 전곡 픽셀을 음표로 자동 역산하지는 않았다. 생성된 PDF 다섯 쪽을 열고, 첫 페이지 표기를 확인한 뒤, 제시된 정량 비교에는 그 PDF를 만든 조판기의 음표별 시간맵을 사용했다. [생성 PDF](<../outputs/request-3T2Lyho_91Y/Tony Ann – ICARUS (Official Visualizer)/score.pdf>) · [생성 MusicXML](<../outputs/request-3T2Lyho_91Y/Tony Ann – ICARUS (Official Visualizer)/score.musicxml>)
- **일치한 항목**은 4/4, 플랫 세 개, 시작 ♩=98이다. 공식 발행판의 조성은 C단조다. 생성기는 같은 세 개의 플랫을 적었으며 조성의 장·단 성격까지 자동 판별했다는 뜻으로 집계하지 않았다. [출판사가 명시한 원조와 박자](https://www.musicnotes.com/sheetmusic/tony-ann/icarus/MN0283420)

## 검산과 재현

비교 전에 미리보기 14마디의 음높이·보표·시작 박을 수기로 기록했다. 붙임줄 뒤의 연속음과 14마디의 작은 꾸밈음 한 개를 제외했다. 다른 판독자가 작곡가 사이트의 공개 표지를 따로 읽어 앞 4마디를 검산했다. 두 판독은 원전 61개, 생성 65개, music21에서 37개, Verovio에서 12개 일치로 같았다. 14마디를 선택할 때 생성본도 같은 번호의 마디에 딸린 음을 모두 포함했다. 조판기의 시간축이 늘어나더라도 56박에서 임의로 잘라내지 않았다. [작곡가 사이트에 공개된 첫 페이지](https://images.squarespace-cdn.com/content/v1/63d107828281d32321bc4e45/2fa44705-7edd-4eda-83b1-11ccc5bf23ad/Tony+Ann+-+ICARUS+-+Sheet+Music+Front+Page.jpg)

첫 페이지와 수기 전사본은 비공개 로컬 캐시에 두었다. 음표 배열과 판매본 본문을 이 저장소에서 배포하지 않는다. 같은 작업 공간에서는 아래 명령으로 결과를 재생성할 수 있다. 독립 검산자는 공개 첫 페이지를 읽어 `[1부터 시작하는 마디, 보표(위=1·아래=2), 마디 내 16분음표 위치(0–15), MIDI 음높이]`의 JSON 배열을 준비하면 된다. 원본 GIF·로컬 주석·생성 XML·PDF의 SHA-256은 결과 파일에 들어 있다. [검증 코드](icarus_preview.py) · [소스 해시와 판독기 버전](icarus-preview-results.json)

```sh
preview_cache=.benchmark-cache/icarus-official-preview
uv run --frozen python benchmarks/icarus_preview.py \
  --preview "$preview_cache/page1.gif" \
  --annotations "$preview_cache/public-preview-manual-private.json" \
  --output "$preview_cache/recheck.json"
```
