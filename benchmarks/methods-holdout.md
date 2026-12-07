# 새 SMD 전곡 세 곡에 대한 0.4.0 독립 시험

실제 연주와 악장을 대조한 세 곡에서 기본 악보의 곡별 평균 F1은 0.3.3 42.72%와 0.4.0 42.72%였다. 0.4.0에서 99%를 넘긴 작품은 0/3곡이며, 모든 음표를 합친 F1은 29.62%였다. 같은 세 녹음의 음향 건반 검출 평균은 98.84%였다. [등록 원문](lockbox-methods-2026-12-07.json) · [개별 건수와 파일 해시](methods-results.json)

세 녹음 모두 기존에 점수를 확인한 11개 작품과 겹치지 않는다. 연주자가 다른 두 명이고 같은 SMD 디스크라비어 환경을 쓴다. 작품은 무작위 추출하지 않았다. 채보 코드 동결 전 개발팀에는 등록 SHA-256과 파일·악장 식별상의 정정 사실만 공개했고 작품명과 성적은 공개하지 않았다. [데이터와 판본 계보](methods-cases.json) · [SMD 배포처](https://zenodo.org/records/24585449)

## 전곡 점수

| 작품 | WAV | 음향 F1 | 기본 0.3.3 | 기본 0.4.0 | 0.4.0 계보 제외 | 0.4.0 참조 끔 | Rubato 별도 PDF | 기본 일치 / 정답 / 출력 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 쇼팽 전주곡 Op. 28 No. 11 | 38초 | 99.36% | 91.38% | 91.38% | 91.38% | 91.38% | 10.26% | 281 / 306 / 309 |
| 베토벤 소나타 Op. 27 No. 1, III Adagio | 176초 | 99.40% | 7.40% | 7.40% | 7.40% | 7.40% | 39.06% | 61 / 820 / 828 |
| 라흐마니노프 회화적 연습곡 Op. 39 No. 1 | 196.7초 | 97.77% | 29.39% | 29.39% | 29.39% | 29.39% | 7.46% | 876 / 3,006 / 2,956 |
| 곡별 평균 | | 98.84% | 42.72% | 42.72% | 42.72% | 42.72% | 18.93% | |

음향 F1은 센서 MIDI의 같은 건반 시작점에서 ±50ms까지 허용한다. 기본 F1은 PDF와 같은 MusicXML에서 같은 음높이의 인쇄 시작점을 4분음표의 ±1/16 안에서 한 번씩 맞춘다. 처음 실음만 정렬해 이후 박 밀림을 그대로 센다. 장식음과 타이의 계속 음을 빼고 인쇄된 각 마디를 한 번만 읽는다. PDF가 빠지거나 유효한 페이지가 없으면 일치 0개, 해당 곡 0점으로 남긴다. 자세한 값에는 연주 순서로 반복을 펼친 보조 점수, 일치음 중 같은 보표ㆍ길이 수도 있다. [채점 코드](catalogue_evaluation.py)

## 음원과 독립 판본 확인

1. 쇼팽은 쇼팽연구소의 라이프치히 브라이트코프 운트 헤르텔 초판 Humdrum으로 채점했다. 프로그램 목록에 든 같은 곡은 스노툼이 파리 카틀랭 초판을 새로 입력한 Mutopia 판본에서 왔다. 두 디지털 입력과 원출판물을 대조해 이 후보는 계보 제외 조건에서도 허용했다. [폴란드 쇼팽연구소 판본](https://github.com/pl-wnifc/humdrum-chopin-first-editions/blob/95dfb105c1669c72d10b04088566154f12d3dc1c/kern/028-1-BH-011.krn) · [Noctave의 변환 출처](https://noctavepiano.com/en/free-library/chopin-prelude-11-op-28/) · [카틀랭 1839년 판본](https://chopinonline.ac.uk/cfeo/browse/sourceinformation/18036/)

2. 베토벤의 SMD 트랙 `-02`와 DCML의 악장 II를 처음에 같은 악장으로 등록했다. SMD에는 이 소나타의 파일이 세 개, DCML에는 네 악장이 있다. 녹음의 센서 첫 화음은 MIDI 32·44·51·56·60이고 다음 세 번은 32·44다. III Adagio와 모두 일치하며, II Allegro의 첫 세 옥타브는 36·48, 39·51, 43·55다. 연주 마지막 14음도 III와 순서대로 일치했다. 기준판을 원래 정답으로 채점한 뒤 이 문제가 드러나, 후보 채점과 III에 대한 첫 채점 전에 정정 원문을 별도 동결했다. 음원은 그대로다. [악장 정정 원문](lockbox-methods-movement-correction-2026-12-07.json) · [SMD 원래 트랙 목록](https://www.audiolabs-erlangen.de/resources/MIR/SMD/midi) · [DCML III의 음표](https://raw.githubusercontent.com/DCMLab/beethoven_piano_sonatas/ea7181bff88abc8713257234f7ec4033178c57a9/notes/13-3.notes.tsv) · [원래 등록한 II의 음표](https://raw.githubusercontent.com/DCMLab/beethoven_piano_sonatas/ea7181bff88abc8713257234f7ec4033178c57a9/notes/13-2.notes.tsv)

   처음부터 작품·판본 짝이 맞았던 쇼팽과 라흐마니노프 두 곡의 기본 평균은 60.38%였다. 잘못 등록한 베토벤 II를 그대로 써서 계산한 3곡의 산술 평균 41.46%도 원시 파일에 보존했다. 이 수치는 서로 다른 악장 간 비교를 포함해 제품 정확도로 해석할 수 없다. 정정한 베토벤 III를 포함한 표의 3곡 평균은 정답 정정 이력이 있는 추정치다.

3. 라흐마니노프의 CC0 채점판은 PDMX 원배포의 MuseScore #6249454(BladesOfGrass), 피아노 78마디다. Zenodo의 1.89 GB 압축본에서 직접 꺼낸 MXL과 개별 미러 파일의 55,130바이트가 모두 같았다. MusicXML의 음높이 머리 3,026개에서 타이 계속 20개를 빼면 3,006개이며 채점기의 입력 수도 정확히 같았다. 25~32마디가 정규 마디보다 조금 길게 인코딩되어 music21이 정규 마디 경계를 적용한 경고가 있다. 해당 마디를 제외하거나 수작업으로 박을 당기지 않았다. SMD 원래 등록에서 날짜의 오타 한 곳을 바로잡았다. 해당 작품·연주자에 맞는 파일은 하나이며 추론 전이었다. [판본·라이선스 메타데이터](https://musescore.com/bladesofgrass/scores/6249454) · [PDMX 원배포](https://zenodo.org/records/15571083) · [날짜 정정 원문](lockbox-methods-date-correction-2026-12-07.json)

베토벤 III의 정답은 3/4박자 26마디인데 기본 출력은 4/4박자 41마디다. 라흐마니노프의 정답 78마디에는 4/4가 64개, 3/4가 8개, 2/4가 6개 있다. 기본 출력에서는 147마디 모두 2/4가 됐다. 이 두 곡에서는 건반을 잡은 뒤 마디와 박을 잘못 추정하는 오차가 크다. 쇼팽은 양쪽이 6/8박자 27마디였다. 별도 사후 대조에서 파리 판본 자체의 음표도 라이프치히 채점판과 306개 중 297개(97.06%)가 일치했다. [원시 건수](methods-results.json)

라흐마니노프의 센서에서는 1초에 최대 51건, 동시에 최대 9건반이 눌렸다. 쇼팽 기본 1쪽, Rubato 1쪽 · 베토벤 기본 2쪽, Rubato 2쪽 · 라흐마니노프 기본 8쪽, Rubato 9쪽으로 출력됐다.

## 판본 검색과 별도 음원 모델

2,441개 판본 목록을 작품·악장·디지털 출처로 확인했다. 베토벤의 해당 악장과 라흐마니노프의 이 연습곡은 목록에 없었다. 쇼팽의 다른 초판을 포함해 채점판과 같은 출처로 차단할 항목은 이 표본에서는 0개다. 계보 제외 실험은 빈 사용자 보관함과 같은 전곡에서 생성한 MIDI로 실행했고, 참조 끔 실험은 같은 MIDI에 `--no-reference`를 지정했다. 표본의 버전별 주 출력과 검색 후보가 원시 파일에 있다. [판본 출처와 제외 목록](methods-cases.json)

Rubato 비교 악보는 `--compare-rubato`를 켜고 같은 WAV 세 개를 다시 프로그램의 일반 진입점으로 입력해 생성했다. 기본 악보의 성적에 합산하지 않았다. Rubato의 곡별 평균은 18.93%이며 99% 이상은 0/3곡이다. 원 플래그 실행과 비교 플래그 실행 각각의 주 출력에 대해 MIDI, 음표 사건, PDF 페이지를 대조한 결과를 남겼다. [연구팀의 공개 모델](https://github.com/nctamer/rubato-transcription) · [독립 채점 결과](methods-results.json)

Rubato의 XML에서 기입한 음과 쉼표로 채운 길이가 박자표와 달랐던 마디는 쇼팽 4/14, 베토벤 15/32, 라흐마니노프 69/134개였다. 여기에는 못갖춘마디도 포함된다. 사후 검산에서는 처음 못갖춘마디와 명시적 불완전 마디를 제외하고 박자표 길이로 다음 마디를 시작했다. 이때 비교보 F1은 각각 10.60%, 39.44%, 13.39%였고 기본 세 곡은 일치 음 수가 그대로였다. 표는 모두 사전 지정한 같은 채점기를 사용한 수치다. [마디 길이 검산 코드](methods_meter_audit.py)

## 채점기와 재현

DCML은 장식음이 없는 작품에서 `gracenote` 열 자체를 생략한다. 이 열이 없을 때 빈 값으로 읽도록 고치고, `next`에 명시된 후속 마디를 차례대로 방문해 반복 대조도 지원했다. 등록한 II의 인쇄 149마디가 214개 방문으로 펼쳐지는 순서가 배포자의 ms3 2.7.0 `next2sequence`와 마디별로 일치했다. 기존에 채점한 DCML 두 판본의 인쇄·반복 음표 배열은 이전 채점기와 동일했다. 깨진 PDF와 누락 PDF가 실제로 0점을 받는 것도 별도로 확인했다. 이 변경은 유효한 출력의 허용 오차나 일치 판정을 바꾸지 않는다. [DCML 표 설명](https://dcmlab.github.io/beethoven_piano_sonatas/) · [ms3 공식 반복 순서 코드](https://ms3.readthedocs.io/en/stable/_modules/ms3/utils/functions.html#next2sequence)

원음·센서와 참조판은 체크섬으로 내려받고, 동결된 `src`에서 실행한다. 기준판에는 `--rubato`를 붙이지 않는다. 출력 폴더는 실행마다 새 경로를 사용한다. macOS에서 두 버전을 같은 기기로 검증했다.

```sh
mkdir -p .benchmark-cache/repro-040-src .benchmark-cache/repro-033-src
git archive 76674ac87a0be2f09176ac79b61dbcd3e216ebac src | tar -x -C .benchmark-cache/repro-040-src
git archive 701b6d11d1692d61ca5f7f8e7f65aa1209099fca src | tar -x -C .benchmark-cache/repro-033-src
python3 benchmarks/methods_reproduce.py .benchmark-cache/repro-040-src/src .benchmark-cache/methods-data outputs/repro-040 --rubato
python3 benchmarks/methods_reproduce.py .benchmark-cache/repro-033-src/src .benchmark-cache/methods-data outputs/repro-033
```

## 0.4.1 공개 후 재검증

0.4.1 동결 커밋 `85b4b0cd64b6`에서 세 원본 WAV를 다시 실행했다. 개발팀이 세 작품과 0.4.0 성적을 확인한 뒤, 라벨 〈물의 요정〉의 특정 ASAP 판본에만 다른 연주들의 박 위치를 적용하는 기능을 추가했다. 이 세 곡은 0.4.1의 회귀 검증에 사용했으며, 새로 선정한 미공개 표본으로 세지 않았다. 세 곡의 검색 후보에는 해당 판본이 없어 이 기능의 적용은 0건이었다. [동결한 변경](../src/piano_scribe/performance_templates.py) · [원시 결과](methods-results.json)

| 작품 | 0.4.0 기본 | 0.4.1 기본 | 일치 / 정답 / 출력 | 실제 PDF |
|---|---:|---:|---:|---:|
| 쇼팽 전주곡 Op. 28 No. 11 | 91.38% | 91.38% | 281 / 306 / 309 | 1쪽 |
| 베토벤 소나타 Op. 27 No. 1, III | 7.40% | 7.40% | 61 / 820 / 828 | 2쪽 |
| 라흐마니노프 회화적 연습곡 Op. 39 No. 1 | 29.39% | 29.39% | 876 / 3,006 / 2,956 | 8쪽 |

기본 F1은 곡별 평균 42.72%, 전체 음표 합산 29.62%(1,218/4,132/4,093)이며 99% 이상은 0/3곡이었다. 0.4.0과 원음에서 검출한 MIDI 바이트, 독립 채점판, 인쇄 음표 사건, 박ㆍ음높이 일치 건수 및 각 쪽의 96dpi RGB 픽셀이 세 곡 모두 같았다. PDF 11쪽을 각 버전에서 다시 열고 렌더링했다. 0.4.1은 기본 옵션으로 수행했고 위 0.4.0의 Rubato·참조 끔·계보 제외 결과는 처음 측정한 값이다. [0.4.1 검증 데이터](methods-results.json)

앞 절에서 확보한 동일한 음원으로 0.4.1의 기본 PDF 세 개만 재생성할 수 있다.

```sh
mkdir -p .benchmark-cache/repro-041-src
git archive 85b4b0cd64b6c60157552c2eb4d4358a2c2fec85 src | tar -x -C .benchmark-cache/repro-041-src
for n in 1 2 3; do
  PYTHONPATH="$PWD/.benchmark-cache/repro-041-src/src" uv run --frozen python -m piano_scribe.cli \
    ".benchmark-cache/methods-data/x${n}.wav" --title "Case ${n}" -o outputs/repro-041 --debug
done
```
