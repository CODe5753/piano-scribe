# 다른 채보 방식의 실제 녹음 검증

## 시험 사전등록

2026년 12월 7일 11시 02분 13초 KST에 새 전곡 세 작품의 원본과 채점 계획을 동결했다. 등록 원문 SHA-256은 `23dd1365ed60065e167ce2e7a127d09095b5c543ec4c518aa355e20d339c9ea8`이다. 당시 저장소 HEAD는 `6079f4eb5e357e704fa5ca7f0fe1322c6db5227f`이며 제품 코드는 0.3.3과 같았다. 작품과 이전 버전의 성적은 후보 소스가 동결될 때까지 평가 담당자만 보관한다. 새 세 작품 모두 기본 설정의 전곡 WAV→PDF, 같은 타건 MIDI로 채점판 계보를 제외한 검색, 참조 없는 채보를 측정한다. 주 지표는 첫 실음을 맞춘 전곡의 음높이·시작 박 일대일 F1이며 ±1/16 4분음표를 허용한다. PDF 생성 실패는 0점이다.

11시 05분 03초 KST에 입력 파일명 하나의 날짜를 공식 SMD 인덱스에 맞췄다. 해당 작품과 연주자에 맞는 전곡 파일은 하나였고 변경은 그 녹음의 추론과 채점 전에 이뤄졌다. 정정 기록의 SHA-256은 `b310cad7644ed10e02e7508304692f6bd70afbd1dc210e369e44d82efe482a19`이다.

실제 YouTube 경로에서는 0.3.3부터 오류를 분석한 베르트랑 샤마유의 라벨 〈물의 요정〉을 개발용으로 쓴다. 별도로 같은 작품의 삼손 프랑수아 녹음을 선정했다. 이 녹음의 프로그램 결과는 후보 동결 이후에 처음 확인하고 같은 PDMX 판본으로 채점한다. 두 영상에는 실연 정답 MIDI가 없다. [프랑수아의 워너 클래식스 녹음](https://www.youtube.com/watch?v=NwMr_hVBQGQ) · [개발 녹음의 기존 성적과 채점판](accuracy-upgrade.md#실제-youtube-전곡)

11시 15분 39초 KST에 평가 담당자가 한 녹음의 기관 트랙 순번과 악장 번호가 다른 것을 발견했다. 녹음의 센서 MIDI와 악보 양 끝의 음열로 같은 연주에 맞는 악장을 확인했다. 정정 문서 SHA-256은 `c134dc3e352f56f58314647d469b932a612166ee9c9d7c39b209c67f0cbaec1e`이다. 원등록 전부, 처음부터 대응한 두 곡, 정답 악장만 바로잡은 세 곡을 각각 보고하기로 정하고 후보 동결 전에 기록했다.

## 음원에서 악보를 직접 만드는 방법

Rubato의 공개 추론 코드와 816,004,751바이트 가중치의 SHA-256을 확인했다. Apple M4의 Metal(MPS)에서 40초 창을 20초씩 옮기며 전체 음원을 처리했다. 출력 InterMo에 적힌 박과 두 보표를 MusicXML로 바꾸고 A4 PDF를 만들었다. 두 번째 실험에서는 같은 모델의 시각과 악보 위치로 Transkun이 찾은 타건을 배치했다. Rubato의 입력은 원본 음원 하나다. 논문의 학습 데이터에는 ASAP 실연 및 PDMX 합성음이 있어 이 시험의 악보 전체가 저자의 학습 자료와 독립인지 확인할 수 없다. 논문의 주 지표 OMR-NED는 이 프로젝트의 전곡 F1과 단위가 다르다. [논문과 학습 자료](https://arxiv.org/html/2605.24291v1) · [실행한 코드](https://github.com/nctamer/rubato-transcription/tree/3aa170555dc36d6c6265a0a589e7ef3cd4f15773) · [가중치 및 체크섬](https://github.com/nctamer/rubato-transcription/releases/tag/v1)

| 개발 중 확인한 실연 | Rubato 직접 기보 | Rubato 박 위치 + Transkun 타건 |
| --- | ---: | ---: |
| 이전 전곡 시험 11개, 곡별 평균 | 23.48% | 23.42% |
| 바흐 푸가 BWV 875 | 97.10% | 97.57% |
| 바흐 푸가 BWV 888 | 99.33% | 99.07% |
| 쇼팽 에튀드 Op.10 No.4, SMD 센서 피아노 | 37.15% | 37.07% |
| 라벨 〈물의 요정〉, 샤마유 YouTube | 4.72% | 4.43% |

각 방법으로 전곡 13개의 PDF를 생성하고 모든 페이지의 콘텐츠 스트림을 읽었다. 두 방법 모두 샤마유 영상에서 박의 단위를 풀지 못했다. 직접 채보는 189마디와 일반음 4,513개를 적었고, 독립판의 5,099음 중 227음이 같은 음높이·시작 박에 대응했다. BWV 888에서는 같은 방식이 747개를 적어 기준 753음 중 745음을 맞혔다. 기본 프로그램에 추가한 `--compare-rubato` 옵션은 원본 녹음에서 두 결과를 나란히 저장한다. [13곡의 PDF 해시·일치 개수](audio-score-methods.json) · [직접 기보·타건 결합·독립 채점 코드](audio_to_score_trial.py)

## 원음과 출판 악보를 직접 정렬한 실험

Sync Toolbox 1.4.2의 전곡 오디오–악보 예제를 적용했다. 녹음에서 추출한 음계열 에너지와 타건 시작 특징(quantized chroma와 DLNCO)을, 별도의 ASAP 판본으로 만든 같은 특징에 대응시켰다. 다중 해상도 동적 시간 정렬(MRMSDTW)이 찾은 시간축에 Transkun 타건과 페달을 배치했다. 샤마유의 가이드에는 표준 88건반 범위를 벗어난 음 10개가 있어 음향 특징에서 그 음들만 제외했다. 라벨과 쇼팽 모두 출판판이 있다는 전제의 실험이다. [저자 예제](https://github.com/groupmm/synctoolbox/blob/49b1f128c719883e0b007f5948efde985445199f/sync_audio_score_full.ipynb) · [특징 추출과 정렬](audio_score_sync_trial.py) · [정렬을 사용한 PDF 생성](audio_score_guidance.py)

| 실연과 독립 채점판 | 입력판과 연결한 실제 타건 | 독립판 일치 / 기준 / 출력 | 전곡 F1 |
| --- | ---: | ---: | ---: |
| 샤마유 〈물의 요정〉, PDMX | 4,338 / 4,592 | 1,067 / 5,099 / 4,610 | 21.98% |
| 쇼팽 에튀드 Op.10 No.4, NIFC 초판 | 2,144 | 2,157 / 2,242 / 2,208 | 96.94% |

〈물의 요정〉의 두 디지털 판본은 각각 일반음이 5,099개와 4,955개다. 한 출력음이 두 판본에서 동시에 맞으려면 두 기준음이 같은 건반이고 시작 박 차이가 허용오차의 두 배 이하여야 한다. 반올림 여유까지 줘도 가능한 공통 짝은 최대 3,229개다. 가능한 모든 출력 음표 수에 대해 두 판본 점수의 평균을 최대로 잡으면 **84.83% 이하**다. 이 상계는 이 두 디지털 입력을 현행 전곡 좌표로 동시에 만족시키는 경우에 해당한다. 특정 한 판본이나 일반 피아노 채보의 한계로 확대할 수 없다. [계산 코드](edition_bound.py) · [입력 자료와 결과](audio-score-methods.json)

### 재현

프로젝트 루트에서 `uv sync --frozen` 후 실행한다. `performance.mid`는 같은 WAV를 기본 프로그램에서 변환해 생성한 타건 파일이다. 독립판은 마지막 채점 단계에만 사용한다.

```sh
uv run --frozen python -m rubato.cli rubato-v1.ckpt piece.wav --mode score --device mps --slots 5 --enc-batch 2 --threads 2 --out-dir predicted
uv run --frozen --with "rubato-transcription @ git+https://github.com/nctamer/rubato-transcription.git@3aa170555dc36d6c6265a0a589e7ef3cd4f15773" python benchmarks/audio_to_score_trial.py render predicted/piece.score.txt performance.mid output
uv run --with mir-eval --with remotezip python benchmarks/audio_to_score_trial.py grade independent.musicxml output
uv run --frozen python benchmarks/audio_score_guidance.py piece.wav performance.mid supplied-asap.musicxml sync-output
```

## 곡과 판본을 분리한 결과

동결한 0.4.0에서 원래의 YouTube 전곡 네 개를 링크부터 다시 변환했다. 곡별 평균은 0.3.3의 69.55%에서 77.46%로 올랐다. 바흐 골드베르크 제1변주 99.64%, 쇼팽 즉흥곡 Op.29 78.83%, 브루스 리우의 쇼팽 에튀드 Op.10 No.4 94.95%는 그대로였다. 샤마유 〈물의 요정〉의 4.79% → 36.43%가 평균 변화를 설명한다. 기존 센서 녹음 11개의 고정 타건 MIDI로 22개 주 PDF를 다시 만들었을 때 기본 평균은 58.78%, 채점판의 계보를 차단한 평균은 51.14%였다. 모차르트 K.265에서는 Noctave와 MuseTrainer 두 SHA를 모두 차단해 앞선 판본의 조건을 재현했다. [악보·PDF·실연 MIDI 해시와 원시 개수](release-040-results.json)

샤마유에게 쓴 ASAP 판본의 박을 복원하면서 95마디 PDF가 만들어졌다. 공개 Parangonar DualDTW는 독립판 F1 36.13%, 선택한 국소 복원은 36.43%였다. 단순히 수락 문턱만 내린 대조도 36.43%였지만, 실제 연주로 만든 잘못된 반복·절단 등의 대조 12건 중 2건을 수락했다. 국소 복원은 12건 모두 거절했다. [네 방식과 잘못된 구간 대조](local-alignment.md)

같은 샤마유 타건에 목표 PDMX 판본을 `--reference`로 직접 지정한 별도 진단에서는 99마디·17쪽을 만들고 그 판본의 5,099음 중 4,661음을 맞혔다. 출력 일반음은 4,715개, F1은 94.99%다. 앱에 판본을 준 상태의 충실도다. 프랑수아에게 같은 판본을 지정했을 때는 자동 정렬을 기각해 2.40%였다. 두 진단은 독립 평균 집계에서 제외했다. [정답판을 공급한 대조의 파일과 해시](release-040-results.json)

실제 PDF의 샤마유 제9쪽에는 촘촘한 보조선과 192잇단음 표기가 있다. 부정확한 음가나 ASAP판의 세 보표를 두 보표로 옮길 때 생긴 가독성 저하는 음높이·시작 박 F1에 반영되지 않는다. 바흐 BWV 888에서는 CLI로 만든 Rubato 2쪽과 주 악보 3쪽의 페이지 콘텐츠를 확인했다.

PM2S, Beat This!, Nakamura의 note-HMM, MIDI2ScoreTransformer 원저자 구현으로 다른 실험을 수행했다. 전곡 MIDI2ScoreTransformer와 Rubato가 90% 이상 서로 같은 악보를 생성한 경우에만 추론을 바꿔 보는 방법은 기존 11곡의 참조 없는 평균을 21.11%에서 29.71%로 올렸다. 기여한 작품은 바흐 BWV 875 한 곡이었다. 이 합의를 모든 작품에 적용할 근거는 부족했다. [가중치·PDF·12개 실연별 결과](rhythm-model-trials.md)

0.4.0까지 개발에 쓰지 않은 세 작품에서는 기본 평균 42.72%, 참조 없는 Rubato 별도 PDF는 18.93%였다. 베토벤 Op.27 No.1 제3악장은 3/4박자 26마디인데 기본 출력은 4/4박자 41마디였다. 라흐마니노프 Op.39 No.1에서는 초당 최고 51타를 검출했지만 원전의 세 박자표가 기본 PDF에서 2/4 하나로 단순화됐다. [녹음·악장 정정·원시 집계](methods-holdout.md) · [다른 피아니스트를 이용한 후속 연구](transfer-validation.md)
