# 실제 센서 녹음의 음질·재생 시각을 바꾼 전곡 실험

0.4.1은 23조건 중 21개에서 PDF 33페이지를 생성했고, 입력 처리를 개선한 0.5.0 후보는 **23개 모두에서 PDF 36페이지**를 생성했다. 서로 정확히 역상인 두 전곡의 모노 신호가 기존에는 무음이 됐다. 후보는 원본의 모델 입력을 샘플 단위로 복원했다. 쇼팽에서 700ms의 실제 PTS 구멍을 메우자 독립 센서 타건 F1이 **44.50%에서 99.41%**로 올랐다. 두 입력판에서 사용한 23쌍의 디코딩한 스테레오 PCM 해시는 모두 같았다. [원시 분자·분모와 파형 대조](input-stress-results.json)

| 스트레스 조건 | 쇼팽 타건 F1 | 쇼팽 기보 F1 | 바흐 타건 F1 | 바흐 기보 F1 |
| --- | ---: | ---: | ---: | ---: |
| 원본 | 99.75% | 96.73% | 99.94% | 99.50% |
| 같은 신호·동상 | 99.75% | 96.73% | 99.94% | 99.50% |
| Opus 128 | 99.67% | 96.64% | 99.94% | 99.50% |
| AAC 128 | 99.75% | 96.73% | 99.94% | 99.50% |
| 1.5초 선행 무음 | 99.67% | 97.15% | 99.94% | 99.50% |
| 표본시계 드리프트 | 99.75% | 97.57% | 99.94% | 99.50% |
| 4초 삭제 | 99.48% | 95.22% | 99.74% | 3.59% |
| 4초 반복 | 99.76% | 95.00% | 99.76% | 3.40% |
| 저역통과·모노·AAC 24 | 99.58% | 97.06% | 99.94% | 99.50% |
| 정확한 역상 | 0→99.75% | 0→96.73% | 0→99.94% | 0→99.50% |
| 거의 역상 | 99.58→99.75% | 1.01→96.73% | 99.94% | 99.50% |
| 중간 0.7초 패킷 누락·PTS 유지 | 44.50→99.41% | 96.73% | — | — |

한 값은 두 버전의 공통 결과, 화살표는 0.4.1에서 입력 개선 후보로의 변화다. 측정한 음향 타건과 출력 악보의 첫 일반음을 각각 평가했다. 바흐는 구절을 잘라 내거나 반복하면 판본이 탈락해 직접 추정한 52·56마디를 출력했다. 검출된 타건은 높은 정확도를 유지하지만 공통 원판의 기보 박에는 거의 맞지 않았다. 쇼팽의 PTS 조건에서 0.4.1은 살아 있는 센서 타건 596개 중 265개를 원래 시각에 대응시켰다. 후반 시각을 실제 파일과 다르게 700ms 앞당겨 놓으면 593개가 일치한다. 입력을 고친 뒤에는 올바른 시각에서 593개가 일치했다. 양쪽 모두 독립 기보 F1은 96.73%였다. 침묵이 끝나기 약 5–9ms 전에 재검출된 네 건반은 40.31초에 사라진 원 타건의 시각을 복원하지 못했다.

최종 동결 커밋 `1f0d72b`로 23개 입력을 다시 디코딩해 직전 입력 처리판의 모노 PCM SHA-256과 모두 일치함을 확인했다. 음향을 재추론하는 대신 저장해 둔 23개 MIDI를 정식 CLI로 재기보했다. 재기보 전후 MIDI 바이트가 모두 일치했고, 23개 전곡 PDF 36페이지의 내용 스트림을 확인했다. 조건마다 타건·기보·연주 박 시각의 일치 수, 마디 수, PDF 페이지 수, 판본 사용 여부가 이전 0.5.0 입력 시험과 같았다. 원시 표에는 실제 음향 실행 46건에 이 기보 재실행 23건을 더해 69행을 기록했다. [MIDI 재기보와 판본 대조 코드](input_stress_reengrave.py) · [버전별 분자·분모](input-stress-results.json)

## 입력과 독립 정답

Yamaha Disklavier로 실제 연주와 건반 센서를 함께 기록한 Saarland Music Data에서 쇼팽 전주곡 Op. 28 No. 4와 바흐 푸가 BWV 875를 골랐다. 두 WAV는 모두 119초, 44.1kHz, 16비트, 실제 스테레오다. 쇼팽은 600타건이며 마지막 음을 116.42초에 뗐다. 바흐는 803타건이며 마지막 음을 117.74초에 뗐다. 실제 건반 시각 변화는 그대로 두고 동일 녹음에 변형을 하나씩 가했다. 각 입력을 FFmpeg로 인코딩하고 정식 CLI로 다시 열어 Transkun V2 검출부터 기본 MusicXML·PDF 조판까지 실행했다. 성공한 PDF는 페이지 수와 각 페이지 내용 스트림을 열어 확인했다. [SMD 원자료와 센서 설명](https://www.audiolabs-erlangen.de/resources/MIR/SMD/) · [실험용 원본과 채점판 해시](catalogue-cases.json)

출력 뒤 별도 판본과 대응했다. 쇼팽 채점판은 폴란드 쇼팽 연구소의 브라이트코프 운트 헤르텔 초판 전사, 바흐는 UCT의 WTC 악보에서 `bwv0875.mxl`을 추출했다. 원본 실행에서 프로그램이 선택한 안내판은 각각 Noctave와 ASAP였다. [쇼팽 채점판](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/028-1-BH-004.krn) · [바흐 채점판 배포처](https://open.uct.ac.za/server/api/core/bitstreams/30a7b504-7756-4cc9-b10f-ef4a5b2f4409/content)

기본 CLI는 바흐 11조건 모두에서 UCT 채점판을 후보 목록에 올렸고, 실제 채택한 경우는 0건이었다. 같은 23개 MIDI를 다시 검사할 때는 쇼팽 연구소 초판 전사를 출처에 명시한 카탈로그 항목 22개, 바흐 UCT·Kyle Rother 항목 48개 및 채점판 SHA-256을 각각 제외했다. 23조건 모두에서 최종 선택이 같았다. 안내판을 사용한 21개 MusicXML은 자동 부여한 파트 식별자를 순서로 통일한 뒤 각 파트의 모든 마디·음표·기호 내용이 일치했다. 바흐 4초 삭제·반복 두 경우는 양쪽 모두 판본을 거절했다. [조건별 제외 범위·채택판·파트 해시](input-stress-results.json)

- **타건 F1**은 같은 MIDI 건반, 센서와 음향 검출 시작시각 ±50ms에서 일대일로 센다. 녹음을 이동·가감속·편집할 때에는 사전에 정해진 좌표 변환을 센서에도 적용한다. 원래 센서 시각을 그대로 둔 값도 별도 기록한다.
- **기보 F1**은 첫 일반음을 맞춘 뒤 같은 건반·기보 시작박 ±1/16에서 센다. 삭제와 반복에서도 공통 원판을 유지한다. 원판과 일부러 다르게 편집한 연주에 대한 판본 충실도까지 이 수치에 들어간다.
- **실제 박 시각**의 보조 측정에는 센서와 독립판을 사용한다. 연속해서 4음 이상 정확히 같은 피치열을 전곡 순서대로 대응하고, 양쪽 근거 사이가 4박 이내인 4분음표 박 시각을 보간한다. 같은 절차로 출력 MusicXML과 검출 MIDI에서 얻은 박을 ±70ms로 대조한다. SMD가 제공하는 센서에는 독립 평가자가 손으로 찍은 박 주석이 없으므로, 이 지표는 정렬 상태에도 영향을 받는다. 출판판·산출물에서 확보한 앵커 수와 평가한 박 수를 원시 결과에 같이 기록했다. [채점 코드](input_stress_grade.py)

원본의 4분음표 박 시각 F1은 쇼팽 **75.56%**(68 / 정답 87 / 추정 93), 바흐 **100.00%**(106 / 106 / 106)였다. 두 녹음에서 센서와 독립판으로 추정한 인접 박 간격의 10·50·90백분위는 각각 0.904·1.064·1.504초와 0.950·1.046·1.126초였다. 바흐의 4초 삭제·반복에서는 참조 박 각각 102개·110개가 모두 맞았지만 출력은 207개·223개 박을 추정해 F1은 66.02%·66.07%였다. [전체 조건의 박 대응 수와 오차](input-stress-results.json)

## 변형과 파형 검증

FFmpeg 8.1.1을 사용했다. 시간 변환의 `t`는 원 녹음의 초다. 8, 26, 52, 74, 98, 107초의 0.4초짜리 파형을 각각 비교해 수식으로 예측한 시각 ±100ms에서 정규화 상호상관의 최댓값을 찾았다. 실제 코덱·표본율·길이, 좌우 채널 RMS와 상관도, 여섯 파형의 위치·상관도와 파일 해시를 기록했다. MKV·WebM에 들어가는 컨테이너 식별자가 달라져도 두 실행에서 디코딩한 스테레오 PCM은 별도로 대조할 수 있다. [FFmpeg 오디오 필터](https://ffmpeg.org/ffmpeg-filters.html) · [생성 및 실험 스크립트](input_stress.py)

| 조건 | 입력에 적용한 변환 | 센서 타건 시각 |
| --- | --- | --- |
| Opus / AAC | WebM Opus VBR 128kb/s·48kHz, MP4 AAC 128kb/s·44.1kHz | `t` |
| 선행 무음 | 두 채널에 1.500초를 추가 | `t + 1.5` |
| 선형 드리프트 | 원 표본 44,100개를 44,320Hz로 재해석한 뒤 44.1kHz로 재표본화 | `t × 44100 / 44320`. 재생이 0.499% 빨라지고 음높이도 약 8.6센트 높아진다. |
| 4초 삭제 | 원본 PCM 표본에서 [40,44)초를 삭제한 뒤 연속 시각으로 연결 | 해당 타건 제외, 44초 이후 `t − 4` |
| 4초 반복 | [40,44)초를 44초 위치에 그대로 한 번 더 삽입 | 해당 타건 한 벌 추가, 이후 `t + 4` |
| 저음질 | 2.4kHz 저역통과, 12kHz 모노, AAC 24kb/s | `t` |
| 동상·역상 | 같은 모노 믹스를 양쪽에 놓고 오른쪽에 +1, −1, −0.98을 곱함 | `t` |
| PCM 패킷 누락 | 쇼팽에서 10ms짜리 Matroska PCM 패킷 70개만 제거, 뒤 패킷의 원래 PTS 유지 | [40.0,40.7)초 타건 4개 제외, 나머지 `t` |

패킷 누락 조건에서는 마지막 정상 패킷의 시각이 39.990초이고 길이는 0.010초다. 다음 패킷의 시각은 40.700초다. 사라진 센서 타건은 40.314583, 40.317708, 40.319792, 40.321875초의 MIDI 66·47·52·57이다. 프레임 시각을 버리고 남은 표본만 모으면 118.3초, PTS로 정한 원래 재생은 119초다. 실제 4초 구절 삭제에서는 편집자가 후속 패킷 시각을 이미 다시 매겼기 때문에 파일의 연속 시각에서 누락 구절을 알 수 없다.

저음질 AAC의 실제 컨테이너 비트율은 두 곡 모두 약 24.54kb/s였다. 왼쪽 채널의 50Hz–4kHz 에너지 중 2.8–4kHz가 차지한 비율은 쇼팽에서 0.0887%→0.0415%, 바흐에서 0.0705%→0.0201%로 떨어졌다. 이 두 스튜디오 녹음에서 얻은 결과로 배경음·청중 소음이 섞인 다른 영상의 정확도를 추정할 수는 없다.

## 같은 루바토를 두 번 측정한 결과

깨끗한 같은 연주를 `--timing-reference`로 제공하자, 두 곡 모두 선행 무음 1.500초를 1.500초로 측정했다. 표본시계의 실제 기울기 차이는 −4,963.90ppm이었다. 프로그램은 쇼팽 −4,974.3ppm, 바흐 −4,976.8ppm으로 추정했다. 같은 박에 있던 원 파형이 98초에서 약 486.5ms 앞선다는 예측도 두 파일의 파형 상호상관과 0.125ms 측정 간격에서 일치했다. 4초를 잘라 내거나 반복한 네 파일은 모두 `local_timing_change`였다. 클린·Opus·AAC는 원래 루바토를 가진 채 대응 파형의 시각이 `consistent`로 나왔다. 최종 동결 커밋으로 23개 시계를 재측정했을 때도 이 결과를 확인했다. PTS로 0.7초를 복구한 쇼팽은 21/21개 창에서 남은 녹음의 시계가 맞았다. 이 시험에서는 **같은 연주 파형의 대응과 독립 센서 시각**으로 편집을 확인했다. 별도 녹음 하나에서 들리는 속도 변화만으로 연주자의 루바토와 편집자의 시간 변형을 구별할 수는 없다. [최종판의 창별 파형 대응](input-stress-results.json)

쇼팽의 35–55초에만 오른쪽 극성을 뒤집은 추가 디코딩 대조에서 최종 모노 입력은 클린 전곡과 샘플 단위로 같았다. PCM 패킷 시각에만 `1.005`를 곱한 별도 Matroska에서는 개별 간격은 50ms보다 작지만 누적 차이가 0.595초였다. 최종 버전은 `clock_divergence`를 보고하고 실제 PCM 샘플은 클린 전곡과 같게 유지했다. 이 두 경우는 모델에 실제 전달할 5,247,900개 모노 샘플의 SHA-256으로 확인한 디코딩 대조다. [두 고정 버전의 모델 입력 대조 코드](input_stress_pcm.py)

## 첫 타건을 놓쳤을 때의 채점 변화

0.4.1은 쇼팽의 거의 역상 입력에서 센서 타건과 99.58% 일치했지만 공식 기보 F1은 1.01%였다. 약박의 첫 B3가 센서에는 0.620초, 원본 음향 검출에는 0.630초에 있었다. 거의 역상에서는 이 건반을 놓쳐 다음 B4가 첫 타건이 됐다. 출력 악보에 두 번째 음은 올바른 0.75박에 있었고, 선택한 Noctave 판본·26개 마디와 마디선도 원본과 같았다. 두 악보의 첫 음을 각각 0으로 놓는 공식 규칙에서만 뒤 음표가 모두 0.75박 이동해 6 / 598 / 593음이 일치했다. 원래 기보 마디의 좌표를 사용해 독립판과 대조하면 575 / 598 / 593음, F1 **96.56%**다. 최종 입력에서 B3가 0박에 복원돼 두 채점 좌표 모두 **577 / 598 / 595음, F1 96.73%**가 됐다. [최종 기보를 포함한 픽업 원시 채점](input-stress-results.json)

## 같은 연주자의 조플린 공식 YouTube 두 건

984e1ca의 실제 `acquire`와 `decode_audio`로 조슈아 리프킨이 연주한 〈Maple Leaf Rag〉 두 업로드를 받았다. 둘 다 Joshua Rifkin – Topic의 48kHz 스테레오 Opus(포맷 251)였다. Nonesuch의 *Scott Joplin Piano Rags*는 ℗1987 Nonesuch, 디코딩 길이 200.1067초였다. Nonesuch는 해당 음반을 1970년대 초 녹음들의 1987년 발매판으로 소개한다. Warner Classics가 공급한 *American Classics: Scott Joplin*은 ℗1980 Angel Records, 187.0800초였다. 이 확인에는 음향만 사용했다. [Nonesuch 공식 음반](https://www.nonesuch.com/albums/scott-joplin-piano-rags) · [Nonesuch 배포 영상](https://www.youtube.com/watch?v=Rad6UvoGHV8) · [Warner 배포 영상](https://www.youtube.com/watch?v=NCuRzlp4La4)

공식 시간 비교기는 Warner→Nonesuch 20개 유효 창과 반대 방향 21개 창 모두에서 두 판본을 연결하는 파형 앵커를 확보하지 못했다. −45dB 기준으로 연속 소리가 있는 범위는 각각 0.45–184.65초와 0–198.85초였다. 이 길이 비율 0.926326로 Warner를 늘려 피치를 유지한 처리와 테이프 속도만 바꾼 처리를 각각 시험해도 Nonesuch와의 앵커는 0개였다. 이 두 업로드의 13.0267초 길이 차이를 특정 오프셋이나 선형 드리프트로 해석할 근거는 확보하지 못했다. [양방향 원시 결과와 녹음별 해시](input-stress-youtube.json)

Warner WAV를 자기 자신과 비교할 때 984e1ca가 2/20개 창만 수락하는 결함도 발견했다. 17개 창에서 상관도의 분모인 참조 에너지가 거의 0인 184.84–185.18초 부근 무음이 가장 좋은 후보로 뽑혔다. 정밀도가 제한된 FFT의 잔차를 매우 작은 수로 나누면 정규화 상관도가 1.21–1.47이 돼, 실제 같은 위치의 상관도 1보다 커졌다. Warner를 AAC 128kb/s로 다시 인코딩한 경우도 4/20개, 여기에 원본 앞 0.500초 무음을 더한 경우는 6/20개여서 기존 비교기가 시계를 확정하지 못했다. 실제로는 정답 시각을 아는 20구간의 재인코딩 파형 상관이 모두 0.99997 이상이고 위치 차이는 4kHz 측정에서 0샘플이었다.

비교기의 기존 입력 창 에너지 하한인 8을 참조 창에도 적용하는 단일 대조를 했다. Warner 자기 자신과 AAC 재인코딩은 각각 **20/20개·시차 0초**, 무음 추가는 **19/20개·시차 +0.500초**로 회복됐다. Nonesuch의 세 양성 대조와 두 레이블 간 0앵커 결과는 그대로였다. 이들은 시계 계측을 검증한 추가 대조이고, 위 23개 전곡 조건의 PDF와 정확도 분모는 그대로다. [실제 다운로드와 파형 검증 스크립트](input_stress_youtube.py)

최종 소스 **1f0d72b**로 두 URL을 새 디렉터리에 다시 취득·디코딩했다. 각 WAV의 SHA-256이 첫 다운로드와 일치했다. 이 코드로 재실행한 원본 자기 비교·AAC 재인코딩·0.500초 지연 재인코딩 여섯 건이 모두 통과했다. Warner의 세 조건에서 각각 20/20·20/20·19/20, Nonesuch에서는 21/21·21/21·19/21개의 창이 대응됐다. 두 레이블 간 교차 비교는 양방향에서 여전히 0개였다. [최종 제품 비교 원시 결과](input-stress-youtube.json)

## 재현

두 버전을 비교할 때 각 버전의 `src`를 별도 경로로 추출한다. 음향 모델은 초기 기준 실험에 두 프로세스를 사용했고, 공간·메모리 제한 이후 및 후보 전곡 실행은 한 번에 하나씩 수행했다. `SOURCE`는 해당 버전의 `src`이며 `LABEL`은 결과 디렉터리 이름이다. `CLOCK_BASELINE_984`와 `FINAL_CHECKOUT`은 각각 984e1ca와 1f0d72b의 소스를 추출할 디렉터리다. 깨끗한 기준 WAV와 시간축을 비교하는 후보 빌드에는 `--with-timing-reference`를 추가한다. 후속 입력 수정 984e1ca와 앞선 1fa583b로 다시 디코딩한 23개 모노 PCM SHA-256은 **23/23 일치**했다. 오디오 트랙과 컨테이너 시작 사이에 50ms 이상의 지연을 적용한 경우도 없었다. [버전별 샘플 수·해시](input-stress-results.json)

```sh
uv run benchmarks/catalogue_cases.py .benchmark-cache/third-lockbox
.venv/bin/python benchmarks/input_stress.py --source "$SOURCE" --label "$LABEL" --piece Chopin
.venv/bin/python benchmarks/input_stress.py --source "$SOURCE" --label "$LABEL" --piece Bach \
  --variants original opus aac lead drift cut repeat low positive antiphase near-antiphase
mkdir -p "$CLOCK_BASELINE_984" "$FINAL_CHECKOUT"
git archive 984e1ca84c7d5e1a7a00c711f538f9f6c41f6121 src/piano_scribe | tar -x -C "$CLOCK_BASELINE_984"
git archive 1f0d72b33093aa4330144e811a47f4b49dc04172 src/piano_scribe | tar -x -C "$FINAL_CHECKOUT"
.venv/bin/python benchmarks/input_stress_pcm.py --before "$CLOCK_BASELINE_984/src" --after "$FINAL_CHECKOUT/src" \
  --comparison-label released-pcm-clocks --with-clock --piece Chopin \
  --variants original opus aac lead drift cut repeat low positive antiphase near-antiphase packet-gap
.venv/bin/python benchmarks/input_stress_pcm.py --before "$CLOCK_BASELINE_984/src" --after "$FINAL_CHECKOUT/src" \
  --comparison-label released-pcm-clocks --with-clock --piece Bach \
  --variants original opus aac lead drift cut repeat low positive antiphase near-antiphase
.venv/bin/python benchmarks/input_stress_reengrave.py --source "$FINAL_CHECKOUT/src" --from-label v050 --label v05final
.venv/bin/python benchmarks/input_stress_reengrave.py --source "$FINAL_CHECKOUT/src" --label v05final --audit-excluded-editions
uv run --frozen --with mir-eval==0.8.2 --with remotezip==0.12.3 \
  python benchmarks/input_stress_grade.py v041 v050 v05final
PYTHONPATH="$CLOCK_BASELINE_984/src" .venv/bin/python benchmarks/input_stress_youtube.py
PYTHONPATH="$FINAL_CHECKOUT/src" .venv/bin/python benchmarks/input_stress_youtube.py --final-product
```
