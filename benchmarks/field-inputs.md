# YouTube 녹음의 시간축과 래그타임 악보 검증

0.4.1의 기존 YouTube 여섯 녹음에 조슈아 리프킨의 조플린 〈Maple Leaf Rag〉와 〈The Entertainer〉를 추가했다. Nonesuch가 발행한 피아노 독주의 실제 URL에서 시작한다. 사전등록한 채점판은 Craig Sapp의 KernScores 전사다. 전곡 첫 실음을 맞춘 뒤 음높이와 시작 박이 4분음표의 ±1/16 이내인 음표를 일대일로 대응한다. 인쇄 순서가 주 지표이고 반복을 펼친 연주 순서는 보조 지표다. 두 영상에는 건반 센서 정답이 없다. [사전등록](field-input-lockbox.json) · [레이블 음원 1](https://www.youtube.com/watch?v=Rad6UvoGHV8) · [레이블 음원 2](https://www.youtube.com/watch?v=3Hp1Y8R_dCw) · [원전 스캔과 KernScores 전사](https://github.com/craigsapp/joplin/tree/ad0840eb97e89fac7e89a94325a3d7526b0dc200)

| 신규 공식 전곡 | 길이 | 기본 PDF | 원전 인쇄 순서 F1, 0.4.1과 0.5.0 | 첫 방문 연습보 F1 |
| --- | ---: | ---: | ---: | ---: |
| Maple Leaf Rag | 200.1초 | 145마디·5쪽 | 21.35% (434 / 원전 1,489 / 출력 2,576) | 98.90% (1,477 / 1,489 / 1,498) |
| The Entertainer | 304.8초 | 152마디·6쪽 | 4.04% (85 / 원전 1,572 / 출력 2,636) | 별도 연습보 없음 |

두 곡 기본 PDF 평균은 두 버전 모두 12.70%였다. Maple Leaf Rag에서 Noctave가 Mutopia의 1899년 John Stark 초판 기반 전사를 안내판으로 제공했고, 독립 채점에는 Craig Sapp 전사를 사용했다. Entertainer에서는 공개 판본 정렬을 채택하지 못해 음원에서 박과 마디를 추정했다. [0.4.1 원시 결과](field-ragtime-baseline.json) · [0.5.0 원시 결과](field-ragtime-results.json)

0.5.1에서도 두 URL을 처음부터 다시 변환했다. 각 전송본을 디코딩한 PCM SHA-256은 0.5.0과 같았다. Maple Leaf Rag는 2,576타건 중 하나의 시작, Entertainer는 2,636타건 중 하나의 끝이 각각 약 0.52ms 달랐다. 건반·세기·페달은 같았고 기본 악보의 음높이·시작·음가·보표·붙임줄도 일치했다. Maple Leaf Rag의 반복을 펼친 원전과 조판기를 대조한 음표 수는 **937개에서 2,544개**로 늘었다(원전 2,568개, 출력 2,576개). [실제 0.5.1 YouTube 재실행](field-ragtime-051-results.json) · [잇단음표 수정과 Entertainer 사후 실험](broader_notation_ragtime.md)

기존 6개 YouTube 링크도 독립판 및 최초 채점을 그대로 사용해 전곡 변환했다. 세 〈물의 요정〉과 골드베르크 제1변주, 쇼팽 Op.29와 Op.10 No.4에서 출력된 기본 PDF는 합계 65쪽이다. 0.5.0의 녹음별 기보 평균은 이전과 같은 **63.43%**, 새 래그타임 2개를 함께 세면 8개 링크 평균은 **50.74%**였다. 여러 연주가 있는 한 작품에 동일 가중치를 준 전체 작품 평균은 종합 보고서에 별도로 기록했다. [기존 링크 재검증](field-historical-results.json) · [26작품 종합](release-051.md)

## 시간축을 확인하는 방법

- **파일에 남은 시각**은 FFprobe의 디코딩된 오디오 프레임 시작 시각과 프레임의 실제 샘플 수로 검사한다. 50ms 이상의 점프와 작은 프레임 차이의 누적을 구별한다. 10ms짜리 패킷 하나마다 시계만 0.5% 늘려 만든 쇼팽 실연에서는 누적 차이 0.595초를 검출했다. 손실된 구간을 복원할 때는 프레임의 양의 공백을 무음으로 채워 뒷부분의 시각을 보존한다. 점진적인 시계 차이는 보고하고 재생 속도는 유지한다. [FFprobe 프레임](https://ffmpeg.org/ffprobe.html#Main-options) · [FFmpeg의 타임스탬프 보정](https://ffmpeg.org/ffmpeg-resampler.html#Resampler-Options)
- **음원 사이의 실제 차이**는 두 녹음의 파형으로 확인한다. 곡에 고르게 놓은 최대 21개 지점에서 1.8초씩 12개 주파수 대역의 변화를 맞춘다. 한 지점에서 짧은 파형 7개를 다시 대조하고, 고유한 대응이 곡 길이의 60% 이상을 덮으면 측정값을 낸다. 보고서의 오프셋은 입력 시각에서 비교본 시각을 뺀 초다. 일치한 구간들 사이의 변화가 직선으로 설명되는지와 남은 오차를 따로 기록한다. 한 파일만 주어졌을 때 타임스탬프가 연속이어도 원본 편집 여부는 알 수 없다. [검사 코드](../src/piano_scribe/recording_clock.py)
- **컨테이너의 시작 지연**은 영상 첫 프레임과 오디오 트랙의 시작이 다른 경우다. 무음 샘플을 넣은 녹음과 별도로, 오디오 스트림이 실제 1.4초 뒤에 시작하는 영상을 만들어 전곡·도입부 일부·첫음 이후 구간을 검사했다. 스트림 지연이 5초를 넘으면 보고서의 `decoded_zero_source_seconds`에서 입력 타임라인상의 시작점을 확인할 수 있다. [구간 회귀 검사](../tests/test_input_quality.py)
- **전송 중 손실**은 조각 다운로드 단계에서 검사한다. 로컬 HTTP 서버의 HLS 재생목록에서 중간 조각을 제거한 실험에서 yt-dlp의 기본 설정은 짧아진 파일을 돌려줬다. 제품은 빠진 조각을 건너뛰지 않고 완전한 단일 파일을 다시 시도한다. 대조 시험에서 복구 파일은 서버가 제공한 전체 M4A와 바이트 단위로 같았다. [yt-dlp의 다운로드 옵션](https://github.com/yt-dlp/yt-dlp#download-options) · [실제 네이티브 다운로더를 사용하는 검사](../tests/test_input_quality.py)

## 같은 연주와 다른 테이크

키미코 이시자카의 바흐 골드베르크 제1변주 2012년 발매 원본은 96kHz, 24비트, 스테레오 FLAC이다. 같은 음반에서 발행한 영상과 2011년 캠페인 준비 때 연주한 영상 하나씩을 사전 지정했다. 둘은 같은 작품·같은 피아니스트의 연주다. 음향 구간이 맞아야 시각을 비교한다. 인위적으로 만든 지연·재생속도 변경·중간 삽입·절단은 이 실제 녹음에 FFmpeg로 각각 적용한 통제 시험이다. [연주자 프로젝트](https://opengoldbergvariations.org/) · [무손실 배포본](https://archive.org/details/OpenGoldbergVariations) · [2012년 음반의 영상](https://www.youtube.com/watch?v=T7J_MHLgRt4) · [2011년 다른 테이크](https://www.youtube.com/watch?v=8c8Bn0T4RFo)

| 비교 입력 | 검증 구간 | 비교 원본에 대한 시각 측정 |
| --- | ---: | --- |
| 2012년 음반의 YouTube Opus | 21 | 시작 차이 0초, 관측한 시계 차이 0 ppm |
| 2011년 같은 피아니스트의 앞선 연주 | 0 | 같은 테이크로 확인되지 않음 |
| 2012년 음반 앞에 무음 1.370초 추가 | 20 | 고정 지연 +1.370초 |
| 44,100Hz 샘플을 44,320Hz로 재생 | 20 | −4,976 ppm, 관측 구간에서 −0.565초 |
| 피치를 유지하고 속도를 1.005배로 변경 | 21 | −5,021 ppm, 관측 구간에서 −0.570초 |
| 55초에 1초 삽입 / 54~56초 삭제 | 각각 21 | 두 경우 모두 국소 시간 변화 |

스튜디오 FLAC와 그 YouTube 전송본은 같은 독립 Mutopia 기준판에서 모두 99.91%였다. 1,102개 음이 일치했고 출력에는 1,104개가 있었다. 이전 테이크의 같은 지표는 99.64%였다. 세 녹음 모두 기본 출력 64마디·3쪽이고, 이 자료에서는 Opus로 바뀌어도 기보 성적이 같았다. [0.4.1 대조 PDF 기록](field-timing-baseline.json) · [0.5.0 음원과 시각별 파형 대응](field-timing-results.json)

## 다시 측정하기

저장소 루트에서 아래 명령을 실행하면 SHA-256이 고정된 채점판과 비교 음원을 받아 실제 URL 또는 FLAC에서 PDF를 생성한다. 실행마다 새 출력 폴더와 JSON 파일을 지정한다. 이미 생성한 고정 제목의 PDF를 다시 열어 채점할 때는 `--score-only`를 추가한다. 다운로드·추론·PDF 생성 실패는 해당 녹음의 점수를 0으로 기록한다. 기준 파일이 없거나 해시가 다르면 실험이 중단된다.

```sh
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 python benchmarks/field_inputs.py ragtime --output outputs/replay/ragtime --json outputs/replay/ragtime.json
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 python benchmarks/field_inputs.py timing --output outputs/replay/timing --json outputs/replay/timing.json
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 python benchmarks/field_inputs.py historical --output outputs/replay/historical --json outputs/replay/historical.json
```
