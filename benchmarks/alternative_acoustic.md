# Kong 모델로 누락된 타건 검증하기

Saarland Music Data의 쇼팽 에튀드 Op. 10 No. 4와 환상즉흥곡 Op. 66 전곡에 Kong의 원본 모델을 실행했다. 비교 기준은 같은 연주에서 동시에 기록한 Disklavier 센서 MIDI다. 두 모델의 결과로 추가할 음을 먼저 결정한 뒤, 센서와 음높이가 같고 타건 시각이 50ms 이내인 음을 일대일로 대응시켰다. 건반을 뗀 시각도 평가할 때는 50ms와 실제 음 길이의 20% 중 큰 값을 허용했다.

| 음 검출 방식 | 에튀드 일치 / 오검출 / 누락 | 타건 F1 | 타건·해제 F1 | 환상즉흥곡 일치 / 오검출 / 누락 | 타건 F1 | 타건·해제 F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Transkun 원본 디코딩 | 2172 / 5 / 30 | 99.20% | 88.42% | 3000 / 1 / 13 | 99.77% | 82.54% |
| Kong | 2153 / 64 / 49 | 97.44% | 50.06% | 2984 / 48 / 29 | 98.73% | 8.44% |
| Transkun에 Kong의 추가 검출 전체 반영 | 2179 / 68 / 23 | 97.95% | 87.12% | 3004 / 48 / 9 | 99.06% | 81.91% |
| Kong에서 신뢰도가 높은 추가 검출만 반영 | 2175 / 15 / 27 | 99.04% | 88.21% | 3003 / 7 / 10 | 99.72% | 82.45% |
| 창 중앙을 쓰고 음 검출 사전점수를 1 높인 Transkun | 2183 / 7 / 19 | 99.41% | 88.21% | 3003 / 1 / 10 | 99.82% | 83.26% |
| 원본 Transkun에 중앙 창 Transkun과 Kong이 함께 찾은 음 추가 | 2178 / 6 / 24 | 99.32% | 88.51% | 3004 / 1 / 9 | 99.83% | 82.59% |

마지막 행은 두 모델이 찾은 음의 시작과 끝을 중앙 창 Transkun에서 가져왔다. 센서로 검증한 추가 타건은 에튀드 6개와 환상즉흥곡 4개다. 환상즉흥곡 136.764초의 A♯4는 센서 벨로시티가 17이었다. 음의 타격·해제 시각을 Kong에서 가져오면 마지막 행의 타건 F1은 같고 타건·해제 F1은 각각 88.33%, 82.55%다. 이 두 연주에서 중앙 창 Transkun 단독 실행과 두 모델을 함께 실행했을 때의 우열은 곡과 지표에 따라 달랐다.

첫 31초만 별도로 잘라 추론한 뒤 첫 30초를 평가하면, Kong의 에튀드 타건 F1은 98.25%(504개 일치, 11개 오검출), 환상즉흥곡은 98.02%(420개 일치, 7개 오검출)다. 같은 조건의 원본 Transkun은 각각 99.22%, 99.42%였다.

## 재현

Kong의 저자 배포 추론 패키지 `piano-transcription-inference==0.0.6`(MIT)과 Zenodo의 원본 체크포인트(CC BY 4.0)를 사용했다. 다운로드 파일의 SHA-256은 `c3fa9730725bf4a762f1c14bc80cd5986eacda01b026f5a4a2525cd607876141`이다. Apple M4 CPU에서 16kHz 모노 입력에 저자 기본 설정으로 추론했다. 모델 실행에 걸린 시간은 약 132초 길이의 에튀드에서 48초, 약 311초 길이의 환상즉흥곡에서 120초였다. [저자 추론 패키지](https://github.com/qiuqiangkong/piano_transcription_inference) · [원본 가중치](https://zenodo.org/records/4034264)

```sh
uv run --no-project --python 3.11 --with torch==2.8.0 --with numpy==1.26.4 \
  --with piano-transcription-inference==0.0.6 --with torchlibrosa==0.1.0 --with librosa==0.11.0 \
  python benchmarks/alternative_acoustic.py infer performance.wav original.pth kong.mid

uv run --with remotezip==0.12.3 --with mir-eval==0.8.2 \
  python benchmarks/alternative_acoustic.py compare sensor.mid transkun.mid kong.mid \
  --confidence kong.json --support center-bias1-hop8.mid
```

`infer`에 `--seconds 30`을 주면 31초를 입력으로 쓴다. `compare --seconds 30`은 첫 30초의 타건을 평가한다. 신뢰도 조건은 타건 활성도 0.8 이상, 건반 활성도 0.5 이상, 음 길이 40ms 이상이다. `--support`에는 `benchmarks/acoustic_trials.py`에서 `--center --bias 1 --hop 8`로 생성한 전곡 MIDI를 전달한다.
