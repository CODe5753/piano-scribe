# Bach BWV 875와 Maple Leaf Rag의 외부 조판 검증

0.5.1의 실제 MusicXML 두 개를 macOS arm64에서 열었다. 바흐의 마지막 타건은 원본의 박을 직접 합산하면 **106박**, Verovio에서 **121.5박**이다. MuseScore Studio 4.7.8은 기본 가져오기에서 이 파일을 거부했다. 강제로 열면 두 트랙 모두 **106.09375박**에 끝나지만, 원본 기보와 MIDI의 전곡 F1은 **45.04%**였다. 조플린은 MuseScore가 6쪽 PDF를 생성했고, 재출력한 기보와 MIDI 양쪽에서 원래 2,576개 음이 모두 일치했다. 두 작품에서 관찰한 결과만으로 기존 조판기를 교체할 근거는 부족하다. [동결 입력별 이전 검증](release-051.md) · [원시 개수·해시·오류](engraving-crosscheck.json)

## 원본 그대로의 결과

박의 단위는 4분음표다. MIDI는 각 트랙의 양의 세기 note-on이 기록된 누적 tick을 PPQ로 나눴다. 아래 일치 수는 같은 음높이끼리 ±1/16박에서 1대1로 연결한 값이다. 원본 MusicXML의 음표를 기준으로 삼았다. 원전 판본과 music21 산출물의 일치율인 바흐 99.50%(800개 중 796개)는 별도 측정이다. PDF 쪽수는 모든 페이지의 콘텐츠 스트림을 읽어 확인했다. PDF에서 박을 역산하지 않았다. [이전 판본 비교 원자료](release-051-results.json)

| 작품과 방법 | 프로세스 결과 | PDF | 마지막 타건(박) | 원본 기보와 맞은 수 / 출력 발음 수 |
|---|---|---:|---:|---:|
| 바흐, 원본 기보의 박 직접 합산 | 27마디, 800개 | — | 106 | — |
| 바흐, 제품 Verovio 시간맵 | 생성 | 2쪽 | 121.5 | 60 / 800¹ |
| 바흐, LilyPond 2.26.0 | 변환 성공, 조판 실패 | — | — | — |
| 바흐, MuseScore 기본 | 14·25마디 가져오기 실패 | — | — | — |
| 바흐, MuseScore 강제 열기 | 생성 | 3쪽 | 106.09375 | 352 / 763 |
| 조플린, 원본 기보의 박 직접 합산 | 145마디, 2,576개 | — | 287.5 | — |
| 조플린, 제품 Verovio 시간맵 | 생성 | 5쪽 | 287.5 | 2,576 / 2,576¹ |
| 조플린, LilyPond | 조판 종료 코드 1, 부분 파일 생성 | 2쪽 | 574.45833 | 787 / 2,740 |
| 조플린, MuseScore 기본 | 생성 | 6쪽 | 287.5 | 2,576 / 2,576 |

¹ 제품 행은 동일 SHA의 기존 music21–Verovio 판독기 비교값이다. 외부 MIDI 행은 별도 구현에서 원본 XML의 `divisions`, 음표 길이, `forward`, `backup`, 화음의 공통 시작을 유리수로 읽어 비교했다. 붙임줄 연속음과 꾸밈음은 기보의 주 타건에서 제외했다. 두 파일 모두 반복·볼타·도약 지시가 0개라 모든 마디를 한 번씩 읽었다. [MusicXML의 성부 시간 이동](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/backup/) · [화음의 박 위치](https://www.w3.org/2021/06/musicxml40/musicxml-reference/elements/chord/)

바흐의 위·아래 보표에 기보된 타건은 467·333개다. 같은 음높이와 시작 박을 공유한 9쌍 중 8쌍은 한 보표 내 성부끼리, 1쌍은 두 보표에 걸친다. 실제 건반 공격으로 합치면 791개다. 마지막 106박에는 위 보표 D4가 두 성부에 겹치고 아래 보표에 D2가 있다. MuseScore 강제 MIDI의 두 트랙은 각각 467·296회 발음했으며, 모두 50,925 tick / 480 PPQ에서 끝난다. 출력의 754개 고유 건반 공격 중 349개가 원본과 맞았다. 강제로 다시 내보낸 MusicXML에서도 주 타건 753개 중 353개가 맞았다. 정식 가져오기 오류는 14마디의 두 보표와 25마디의 아래 보표에서 발생했다.

조플린은 첫 마디 ½박, 가운데 143마디가 각 2박, 끝 마디가 1½박으로 총 288박이다. MuseScore MIDI의 두 트랙은 같은 MIDI 채널을 쓰지만 위 보표 1,216개, 아래 보표 1,360개와 각각 전부 일치했다. 두 트랙의 마지막 타건은 138,000 tick / 480 PPQ다. 두 작품 모두 MuseScore MIDI의 템포 이벤트는 tick 0의 1개였고 바흐는 1,063,830, 조플린은 667,408 µs/4분음표였다.

## LilyPond 진단 사본

바흐 원본에서 `musicxml2ly -m`은 성공했지만 음수 쉼 간격 경고가 1,295회였다. 생성된 LilyPond 파일을 조판할 때 인식하지 못한 `\slashed` 명령과 수치 오버플로로 종료했다. 조플린에서는 4,801회 경고가 났고, 생성된 `\tempo 4 = 89.9`에서 조판이 실패했다. 진단 사본에서 이 값을 120으로 바꾸면 조판은 성공하지만 두 트랙의 마지막은 449.75·574.45833박으로 동일했다. MIDI의 템포만 1,000,000에서 500,000 µs/4분음표로 바뀌었다. [공식 musicxml2ly 사용법](https://lilypond.org/doc/v2.26/Documentation/usage/invoking-musicxml2ly)

아래 보표의 성부 번호에 10을 더한 별도의 사본을 시험했다. 각 사본의 원래 기보 음높이·시작 박·보표가 전부 보존되는 것을 코드로 확인했다. 바흐에서는 꾸밈음을 보존하고 생성된 MIDI 메트로놈만 120으로 지정했을 때 음수 간격 경고가 없어졌고 양손 끝이 **40,704 tick / 384 PPQ = 106박**이었다. 원본 800개와 MIDI 804개에서 792개가 맞았다(F1 **98.75%**). 꾸밈음 10개도 제거한 진단 사본은 원본 800개와 MIDI 793개에서 792개가 맞았다(F1 **99.44%**). 이때 고유 건반은 791/792개 일치했다. 조플린에 동일한 성부 분리와 메트로놈 변경을 적용해도 오른손 287.5박, 왼손 549.95833박이었고 경고 2,890회가 남았다. 성부 번호만 분리한 바흐를 MuseScore로 다시 열어도 14마디 오류가 남았다. [각 조건의 트랙별 매칭과 누락 수](engraving-crosscheck.json)

## 재현

동결 제품은 `34808f3dfbb1b2aa9f8592b6e8b18c13e71ebdda`다. 저장소 루트에서 실행한다. 실측한 원본 XML은 제품 출력 경로 두 곳이다. 다른 위치에 보관한 동일 파일은 `--bach PATH --maple PATH`로 지정할 수 있다. 선행 산출물의 생성 경로와 두 입력의 전체 SHA-256은 이전 판본 비교에 기록돼 있다. [기존 판본 비교와 재실행법](release-051.md) · [입력 경로와 SHA](release-051-results.json)

공식 LilyPond Apple Silicon 배포판과 MuseScore Studio macOS 디스크 이미지를 프로젝트 캐시에 받는다. 스크립트는 두 다운로드와 두 XML의 SHA-256을 검사한다. MuseScore는 읽기 전용으로 마운트하고 임시 설정·로그·개별 내보내기는 프로젝트 캐시에 둔다. PDF 파일 SHA는 이 측정 시점의 파일 식별자다. 이후 재실행은 타건 수, 박 위치, 종료 코드, 쪽수로 비교할 수 있다. [LilyPond 2.26.0 릴리스](https://gitlab.com/lilypond/lilypond/-/releases/v2.26.0) · [MuseScore 4.7.8 릴리스와 배포 SHA](https://github.com/musescore/MuseScore/releases/tag/v4.7.8) · [MuseScore 내보내기 명령](https://handbook.musescore.org/appendix/command-line-usage)

```sh
renderer_cache="$PWD/.benchmark-cache/lilypond-renderers"
mkdir -p "$renderer_cache/muse-mount"
curl -fL 'https://gitlab.com/lilypond/lilypond/-/releases/v2.26.0/downloads/lilypond-2.26.0-darwin-arm64.tar.gz' -o "$renderer_cache/lilypond-2.26.0-darwin-arm64.tar.gz"
curl -fL 'https://github.com/musescore/MuseScore/releases/download/v4.7.8/MuseScore-Studio-4.7.8.261202124.dmg' -o "$renderer_cache/musescore-4.7.8.dmg"
tar -xzf "$renderer_cache/lilypond-2.26.0-darwin-arm64.tar.gz" -C "$renderer_cache"
hdiutil attach -nobrowse -readonly -mountpoint "$renderer_cache/muse-mount" "$renderer_cache/musescore-4.7.8.dmg"
uv run --frozen python benchmarks/engraving_crosscheck.py --output "$renderer_cache/recheck.json"
hdiutil detach "$renderer_cache/muse-mount"
```
