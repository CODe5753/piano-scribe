# 연주 MIDI를 악보로 바꾸는 엔진 비교

두 쇼팽 연주 전곡에 대해 Transkun이 검출한 `performance.mid`를 입력으로 사용했다. 각 엔진이 결과를 저장한 뒤에만 초판과 비교했다. 첫 타건을 0으로 맞춘 뒤 첫 16개 온마디의 음높이와 박 위치가 4분음표의 1/16 이내로 일치하는지를 측정했다.

| 악보 생성 엔진 | 에튀드 Op. 10 No. 4 F1 | 환상즉흥곡 Op. 66 F1 |
| --- | ---: | ---: |
| Shibata·Nakamura·Yoshii, 클래식 학습 파라미터 | 34.06% (149개 일치, 417개 출력) | 6.29% (22개 일치, 342개 출력) |
| 같은 엔진, 기본 대중음악 파라미터 | 61.98% (273/423) | 3.25% (10/258) |
| Liu 외, PM2S CRNN-Joint | 42.68% (188/423) | 4.55% (21/566) |
| Beyer 외, MIDI2ScoreTransformer | 95.96% (427/432) | 3.57% (10/202) |

초판의 기준 음 수는 각각 458개와 358개다. 입력 MIDI는 같은 연주여도 엔진별로 복원한 박 단위와 첫 16마디에 들어오는 음의 수가 달랐다. 이 비교는 두 연주에 대한 결과다.

## 실행 조건

- Shibata 팀의 `Data.zip`을 풀어 `Data/RQ`에서 `./compile.sh`로 C++ 실행 파일 8개를 빌드했다. `PerformanceMIDIToQuantizedMIDI_NL.sh`의 기본 설정과 같은 스크립트에 주석으로 제시된 클래식용 `PolyMetHMM_Transcr_MultiMeter_LooseTempo` 설정을 각각 실행했다. 클래식 조건은 TASLP1의 4/4·3/4·2/4 파라미터를 모두 입력한다. 후속 음가·손·성부 처리를 적용했다. 두 곡에서 non-local 보정 전후의 첫 16마디 타건 일치 수는 같았다. 배포 ZIP의 SHA-256은 `d2a7d5cdd917f13ff1e6c36c8ec07b4f416c6d63e92d04ce6c5e93d869f2508a`이다. [저자 자료](https://audio2score.github.io/)
- PM2S 커밋 `9586f91cd16aaa50dbb82f720f6a34a3e0186f47`과 저자가 배포한 beat·hand part·key signature·time signature 가중치 4종을 사용했다. `demo.ipynb`의 `CRNNJointPM2S` 설정인 `method="dp"`, `prob_thresh=0.5`, `penalty=1.0`, `merge_downbeats=False`, `notes_per_beat=[1, 6, 8]`, `ticks_per_beat=480`으로 `convert`에 전곡 연주 MIDI와 시작 0초, 마지막 이벤트 이후 1초를 끝 시각으로 전달했다. Apple M4 CPU에서 실행했다. [저자 코드와 데모](https://github.com/cheriell/PM2S/tree/9586f91cd16aaa50dbb82f720f6a34a3e0186f47) · [저자 가중치](https://doi.org/10.5281/zenodo.10520196)
- MIDI2ScoreTransformer 커밋 `115432bda16ca16e0fec2e9465788f2ba369971f`와 `v0.0.1` 체크포인트, 저자가 지정한 `music21` 포크 `0ed70bb`를 사용했다. 저자의 `tokenize_midi`, `infer`(512음 단위, 64음 중첩), `detokenize_mxl`, `postprocess_score` 순서로 두 전곡의 MusicXML을 생성했다. 환상즉흥곡의 첫 박자를 12/8로 추정해 초판과 박 위치가 크게 벌어졌다. [저자 저장소](https://github.com/TimFelixBeyer/MIDI2ScoreTransformer/tree/115432bda16ca16e0fec2e9465788f2ba369971f) · [가중치 릴리스](https://github.com/TimFelixBeyer/MIDI2ScoreTransformer/releases/tag/v0.0.1)

`benchmarks/smd.py prepare`로 준비한 초판 파일과 각 엔진이 내보낸 악보 MIDI 또는 MusicXML 경로를 전달하면 수치를 재계산할 수 있다. 같은 음이 겹친 MIDI에서도 모든 타건을 세기 위해 `note_on` 메시지의 틱을 직접 읽는다.

```sh
uv run benchmarks/alternative_scores.py --piece etude /path/to/010-1b-Sm-004.krn /path/to/quantized.mid
uv run benchmarks/alternative_scores.py --piece impromptu /path/to/066-1-Sam.krn /path/to/quantized.mid
```
