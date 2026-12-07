# 참조 악보 없이 박과 기보를 복원한 실험

샤마유의 라벨 《물의 요정》(Ondine)에서 독립 판본의 마지막 타건은 첫 타건 뒤 **324.02개의 4분음표**에 있다. 같은 녹음에서 DuET는 626, PM2S 정식 변환기는 604, MIDI2ScoreTransformer는 776을 출력했다. 음원에서 박을 직접 찾는 Beat This! 대형 모델은 774박을 검출했다. 모델을 교체해도 샤마유의 전곡 음높이·악보 위치 F1은 1.28~5.26%였다. 공개한 11곡의 SMD 녹음에도 같은 방법을 적용했다. 가장 나은 두 모델 합의 규칙은 이 11곡의 순수 자동 채보 평균을 21.11%에서 29.71%로 올렸다. 개선된 곡은 바흐 푸가 한 곡이었다. [곡별 분자·분모 및 체크섬](rhythm-model-results.json)

## 전곡 결과

SMD 11곡은 v0.3.3에서 이미 공개한 `catalogue` 5곡, `structure` 4곡, `navigation` 2곡이다. 샤마유는 별도 열에 표시했다. 녹음마다 첫 타건을 0으로 옮긴 뒤 같은 MIDI 음높이와 악보 위치 ±1/16 4분음표를 일대일 대응했다. 모든 반복, 긴 휴지, 실패한 구간을 원래 위치에 두었다. 평균은 각 곡에 같은 가중치를 주었고, 합산 F1은 모든 곡의 일치 수와 양쪽 타건 수로 계산했다. 11곡 및 샤마유 모두 개발자가 성적을 이미 알고 있던 녹음이다. [0.3.3 평가 목록](release-033-results.json) · [채점 코드](rhythm_model_trials.py)

| 입력과 방법 | SMD 11곡 평균 F1 | SMD 합산 F1 | 샤마유 전곡 F1 | 샤마유 일치 / 출력 타건 |
| --- | ---: | ---: | ---: | ---: |
| 연주 MIDI → 현행 DuET 기반 순수 자동 채보 | 21.11% | 13.91% | 4.79% | 232 / 4,592 |
| 음원 → Beat This! `small0` → 프로젝트 리듬 격자 | 6.47% | 5.68% | 5.08% | 246 / 4,592 |
| 음원 → Beat This! `final0` → 같은 격자 | 9.49% | 6.54% | 5.08% | 246 / 4,592 |
| 연주 MIDI → PM2S 박 추적기 → 같은 격자 | 13.04% | 7.60% | 5.26% | 255 / 4,592 |
| 연주 MIDI → PM2S 정식 네 모델 → 기보 MIDI | 12.04% | 6.70% | 4.44% | 215 / 4,592 |
| 연주 MIDI → Nakamura의 `RT_NoteHMM` | 1.71% | 1.53% | 1.28% | 62 / 4,592 |
| 연주 MIDI → MIDI2ScoreTransformer → 공식 후처리 MusicXML | 20.23% | 10.91% | 4.81% | 231 / 4,507 |
| DuET와 독립 음원·MIDI 모델의 박 배율 합의 | 22.52% | 14.39% | 4.79% | 232 / 4,592 |
| Rubato와 MIDI2ScoreTransformer의 전체 악보 합의 | 29.71% | 16.97% | 4.79% | 232 / 4,592 |

모든 실험에서 Transkun의 실제 출력 MIDI와 각 곡의 원래 녹음을 고정했다. 샤마유 판본에는 채점 대상 타건 5,099개가 있다. 위의 DuET 기준선은 참조 악보 검색을 끈 결과이므로, 악보 검색을 사용하는 제품 기본 경로의 기존 11곡 평균 58.78%와 조건이 다르다. Beat This!와 PM2S 박 추적기의 행은 한 펄스를 4분음표로 놓고 동일한 `score_grid`로 타건을 양자화한 실험이다. PM2S 정식 결과는 박·손·조성·박자표 체크포인트 네 개와 저자의 `convert()`가 내보낸 MIDI를 틱 단위로 다시 읽었다. MIDI2ScoreTransformer는 모든 곡에서 공식 후처리로 생성한 XML을 독립 채점기의 MusicXML 파서로 다시 읽었다.

## 샤마유에서 무너진 위치

독립 PDMX 판본의 첫 보표에는 99마디와 50개의 박자표 표기가 있다. DuET 출력은 314마디이며 첫 2/4를 끝까지 유지한다. MIDI2ScoreTransformer는 340마디를 만들고 첫 박자를 4/8로 썼다. 이 모델은 시작 4분음표 네 개에서 F1 59.50%를 얻었지만, 처음 16개에서 46.65%, 전곡에서 4.81%였다. 도입부를 읽어내는 능력과 변박·루바토를 지나 마지막 마디까지 같은 악보 시간을 유지하는 능력을 서로 구분해 측정할 수 있었다.

PM2S는 603박과 161개 마디 첫 박, Beat This!의 소형·대형은 각각 795박/355개와 774박/335개를 검출했다. 서로 다른 모델에서 나온 펄스는 음원에 실제로 존재하는 빠른 반복을 포착해도 그 반복의 기보 단위가 4분음표인지 보장하지 않는다. 기존 DuET 결과에 곡 전체 배율 1/2를 사후 적용해도 15.07%였다. 그 배율은 판본을 본 진단값이며 자동 선택의 성적에서 제외했다. [샤마유 녹음](https://www.youtube.com/watch?v=h95vM_zxe2M) · [기존 배율·판본 진단](accuracy-upgrade.md)

## 판본을 보지 않고 두 예측을 결합한 결과

- **박 배율.** 연주 MIDI와 DuET 출력에서 타건 수가 같은 음높이만 골라 해당 건반의 n번째 타건끼리 시간순으로 짝지었다. 곡을 같은 시간 길이의 16구간으로 나누고, 각 구간의 MIDI 시각·DuET 기보 위치·외부 모델 박 번호 중앙값을 구했다. 연속 구간의 박 증가량 비율의 10·50·90백분위가 음원 모델과 MIDI 모델 모두에서 1/2 또는 2의 ±0.25옥타브 안에 들 때만 그 배율을 적용했다. 바흐 BWV 888에서 두 중앙값이 0.49963과 0.49988이었고 F1은 3.18%에서 **18.68%**가 됐다. 반 배속으로 다시 조판한 PDF는 두 쪽이고, 내보낸 XML에서 757개의 타건을 모두 보존했다. 나머지 11개 녹음에서는 배율 1을 선택했다.
- **악보 전체.** 음원에서 바로 기보한 Rubato와 MIDI2ScoreTransformer의 실제 XML을 서로 채점했다. 두 결과의 전곡 F1이 90% 이상일 때 두 악보 중 입력 MIDI와 음높이별 타건 수 F1이 높은 쪽을 택했다. 그 외에는 기존 DuET 결과를 택했다. BWV 875에서 두 악보는 98.73% 일치했고 독립 판본에 대한 F1은 3.50%에서 **98.11%**로 올랐다. 나머지 녹음은 자신의 출력끼리도 기준에 도달하지 않았다. 샤마유의 상호 일치는 6.0%, BWV 888은 10.0%였다. 90% 기준과 선택 규칙을 두 출력의 상호 비교 전에 정했다. 서로 다른 입력과 구조로 얻은 예측도 같은 종류의 기보 오류를 낼 수 있다. 이 규칙은 개선 한 곡과 발동하지 않은 11개 개발 녹음까지만 확인했다.
- **기존 속성 보존.** 쇼팽 전주곡 Op. 28 No. 4의 기존 순수 자동 채보 F1은 97.74%다. PM2S 정식 출력은 63.77%, MIDI2ScoreTransformer는 48.03%였다. 두 합의 규칙 모두 해당 곡의 기존 출력을 선택했다. 이 결과와 샤마유에서의 실패를 근거로 이번 실험의 모델 교체와 배율 자동 적용은 벤치마크에서만 제공한다.

## 연구 코드와 실행 조건

| 방법 | 저자 배포물과 로컬 실행 |
| --- | --- |
| PM2S, Liu 외, ISMIR 2022 | MIDI 박 추적기의 효과를 전체 파이프라인과 비교하려고 박 모델 단독 및 네 모델 정식 변환기를 모두 실행했다. 저자의 기준 환경은 Python 3.8/PyTorch 1.12다. macOS arm64의 Python 3.11/PyTorch 2.8 CPU에서 실행했다. 코드 MIT, Zenodo 가중치 CC BY 4.0. [저자 구현](https://github.com/cheriell/PM2S/tree/9586f91cd16aaa50dbb82f720f6a34a3e0186f47) · [가중치](https://zenodo.org/records/10520196) |
| Beat This!, Foscarin·Schlüter·Widmer, ISMIR 2024 | 녹음 파형으로부터 박·마디 첫 박을 찾는 트랜스포머다. `small0`와 `final0`를 저자 기본 후처리로 실행했다. 두 모델 모두 GTZAN을 제외한 저자 학습자료로 학습됐다. 코드 MIT, 공식 서버에서 체크포인트를 따로 받았다. 이 실험에서는 가중치를 재배포하지 않는다. [논문](https://arxiv.org/abs/2407.21658) · [저자 구현 및 다운로드](https://github.com/CPJKU/beat_this/tree/ad7974846029835307ba19a3d5cefbf40b243041) |
| Nakamura·Yoshii·Sagayama, TASLP 2017 | 원저자 C++의 MIDI 변환기와 Note HMM을 전곡에서 실행했다. 별도의 Metrical HMM은 12곡 각각 첫 128타건을 입력해 첫 4개 4분음표에서 평가했다. SMD 평균은 37.33%로 같은 구간의 DuET 54.21%보다 낮았다. Metrical HMM은 128타건에 약 28~32초가 걸렸다. 2성부 Merged-output HMM도 빌드했다. 소스의 2,883,000개 상태 × 타건마다 역추적용 4바이트만 계산해도 샤마유에는 약 49.3 GiB가 필요해 16 GiB 장비에서 전곡 실행 대상에서 제외했다. 제공 ZIP·매뉴얼에 별도 재배포 라이선스가 표시되지 않아 연구용 다운로드 경로를 기록했다. [논문](https://arxiv.org/abs/1701.08343) · [저자 소스·매뉴얼](https://anonymous4721029.github.io/algorithms.html) |
| MIDI2ScoreTransformer, Beyer·Dai, ISMIR 2024 | 훈련은 ASAP와 ACPAS 계열 자료다. 저장소와 GitHub 릴리스 v0.0.1의 389,829,880바이트 체크포인트를 사용했다. 저자가 지정한 music21 포크로 토큰을 MusicXML에 기보했다. 일반 music21 9.9.2에서는 샤마유의 공식 `makeTies`가 실패했고, 저자 포크 9.2.0b3에서 12건 전부 성공했다. CPU float32, 최대 512개 토큰, 직전 64개 문맥, 저자 모델의 greedy/KV 캐시 추론을 사용했다. 저장소에 재배포 라이선스 표시가 없다. [논문](https://arxiv.org/abs/2410.00210) · [소스](https://github.com/TimFelixBeyer/MIDI2ScoreTransformer/tree/115432bda16ca16e0fec2e9465788f2ba369971f) · [가중치](https://github.com/TimFelixBeyer/MIDI2ScoreTransformer/releases/tag/v0.0.1) · [저자 music21](https://github.com/TimFelixBeyer/music21/tree/0ed70bb38f2017dc04cb19aada24e88a141517e2) |

Shibata·Nakamura·Yoshii는 전체곡의 템포와 평균 음가에 대한 장르별 분포로 2배 관계를 판별했다. 발표된 보정은 J-pop의 절반 템포 추정을 대상으로 했고, 해당 논문의 분포에서 고전 피아노의 전곡 정답률을 유도할 수 없다. 이 실험은 두 독립적으로 계산된 박 간격의 합의만 사용했다. 사용한 구성과 모델 가중치는 앱 설치 목록에 추가하지 않았다. [논문 §5.1](https://arxiv.org/html/2008.12710)

## 재현

연구 당시 macOS 26.2 arm64, 16 GiB, Python 3.11, PyTorch 2.8.0 CPU를 사용했다. 각 모델은 등록된 MIDI/WAV만 입력받고, 독립 판본은 추론·조판 이후 채점기에만 전달한다. 전곡 표는 도입부 128타건만 처리한 Metrical HMM을 제외한다. 원자료 준비에는 앞서 공개한 11개 녹음의 wav·판본·실제 `performance.mid`와 샤마유의 같은 공연 디코딩 WAV가 필요하다. 재다운로드한 YouTube 음원은 인코딩이 바뀔 수 있으므로 JSON의 WAV 및 MIDI SHA-256을 대조한다. [이전 검증 자료](release-033-results.json)

프로젝트 루트에서 아래와 같이 `.benchmark-cache/rhythm-models`에 연구 환경을 둔다. `PM2S`, `beat_this`, `MIDI2ScoreTransformer`는 위 표의 정확한 커밋으로 받은 저자 저장소다. `author-music21`은 명시한 저자 포크다. 모델 파일 이름과 SHA-256은 추론 코드에 고정했다. PM2S 박 모델은 `pm2s-beat.pth`, 다른 세 모델은 Zenodo의 원래 파일명, Beat This!는 `beat-this-small0.ckpt`, `beat-this-final0.ckpt`, MIDI2ScoreTransformer는 `midi2score.ckpt`로 둔다. `nakamura/RT`에는 저자 배포 ZIP을 풀고, 프로젝트 가상환경과 별도로 C++14 실행 파일을 빌드한다. [독립 모델 실행·체크섬](rhythm_model_clocks.py)

```sh
assets=.benchmark-cache/rhythm-models
uv pip install --python 3.11 --target "$assets/tools" --no-deps \
  einops==0.8.2 rotary-embedding-torch==0.9.2 soundfile==0.14.0 cffi==2.1.1 \
  pycparser==3.12 einx==0.4.3 frozendict==2.5.1 sympy==1.14.0
uv pip install --python 3.11 --target "$assets/tf-tools" --no-deps \
  transformers==4.39.3 tokenizers==0.15.2 pytorch_lightning==2.2.5 \
  lightning_utilities==0.14.3 torchmetrics==1.4.3 huggingface_hub==0.26.5 \
  setuptools==80.10.2 regex==2026.12.6 PyYAML==6.0.4 tqdm==4.70.1 \
  requests==2.34.2 urllib3==2.8.0 charset-normalizer==3.5.3
(
  cd "$assets/nakamura/RT" || exit 1
  for prog in MIDIToTranscr RT_NoteHMM RT_MetricalHMM; do
    clang++ -O2 -std=c++14 -include algorithm -include cstdio "$prog.cpp" -o "$prog"
  done
)
for method in beat-this-small beat-this-final pm2s pm2s-native nakamura-notehmm nakamura-metrical128 midi2score; do
  uv run --frozen --with remotezip==0.12.3 --with mir-eval==0.8.2 \
    python benchmarks/rhythm_model_trials.py --python .venv/bin/python --run-model "$method"
done
uv run --frozen --with remotezip==0.12.3 --with mir-eval==0.8.2 \
  --with music21==9.9.1 --with pretty-midi==0.2.11.post0 python benchmarks/rhythm_model_trials.py
```

개별 파일에 `rhythm_model_clocks.py METHOD INPUT.mid OUTPUT.npz --assets …`를 사용해도 된다. Beat This!에는 `--wav INPUT.wav`를 더한다. `--render`로 박 모델 또는 MIDI2ScoreTransformer 결과를 PDF까지 만들 수 있다. 샤마유와 두 바흐 푸가에서 박 모델 여섯 XML의 음높이별 타건 수가 MIDI와 일치했으며, 다시 읽은 XML의 전곡 일치 수도 추론 때의 일치 수와 같았다. 샤마유 실험 PDF는 PM2S 박 격자 25쪽, Beat This! 대형 30쪽, MIDI2ScoreTransformer 13쪽이다. 세 방식의 PDF는 모든 페이지에서 PDF 콘텐츠 스트림을 검증했다. 박 격자 PDF에는 비교 조건을 같게 하려고 4/4 마디와 공통 손 나눔을 사용했다. MIDI2ScoreTransformer가 출력한 일부 극단적으로 짧은 음가는 Verovio에서 길이 경고를 냈다. 실제 독보 편의는 별도 인적 평가가 필요하다.
