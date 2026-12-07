# 피아노 판본 색인의 출처

Piano Scribe는 각 악보에서 음높이 다섯 개씩을 해싱해 검색 색인을 만들었다. 색인 항목마다 출처 페이지, 해당 파일의 이용 조건과 저작자 표기, SHA-256이 들어 있다. 녹음에 적용한 판본의 원출처와 변경 사실은 결과 보고서, MusicXML, PDF 문서 속성에 함께 기록한다.

- ASAP v1.2는 Francesco Foscarin, Andrew McLeod, Philippe Rigaux, Florent Jacquemard, Masahiko Sakai의 연구 자료다. 이 컬렉션에서 파생한 색인 항목과 해당 악보의 파생물에는 CC BY-NC-SA 4.0이 적용된다. [공식 배포처](https://github.com/fosfrancesco/asap-dataset) · [원 논문](https://archives.ismir.net/ismir2020/paper/000127.pdf) · [라이선스](https://creativecommons.org/licenses/by-nc-sa/4.0/)
- Noctave의 연습곡 목록과 무료 라이브러리에는 Mutopia, 쇼팽 연구소, MuseScore 등에서 유래한 개별 판본이 있다. 각 파일의 전자판에 적힌 라이선스와 기여자를 색인에 보존한다. [Noctave 악보](https://noctavepiano.com/en/sheet-music/) · [무료 라이브러리](https://noctavepiano.com/en/free-library/)
- Artform이 공개한 기악 MusicXML 가운데 전자판에 이용 조건이 명시된 자료를 사용했다. IMSLP, Mutopia, PDMX 등 상위 자료 및 기여자는 해당 파일의 권리 표기에 따른다. [Artform 공개 악보](https://jamescarterpiano.com/sheet-music/) · [PDMX 프로젝트](https://github.com/pnlong/PDMX)
- 보관된 바흐 푸가 48곡은 Kyle Rother가 2015년 케이프타운 대학교에서 출판한 LilyPond 악보에서 변환했다. 출판처는 CC BY 4.0으로 제공한다. 변환 과정에서 원본의 성부별 음높이와 시작 박을 보존하고 피아노 양손 보표와 이명동음 표기를 재구성했다. [원본 두 권](https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93) · [라이선스](https://creativecommons.org/licenses/by/4.0/)

- 모차르트 K.265에는 Solángel이 입력한 MuseTrainer의 전곡 판본도 있다. 배포처는 이 판본을 퍼블릭 도메인으로 제공한다. Noctave의 2019년 입력본과 같은 자료를 참고했는지는 확인되지 않아 계보 차단 평가에서는 두 판본을 함께 제외한다. [원본 MusicXML](https://github.com/musetrainer/library/blob/9128876f6164d96997c877a2be843349a32bdabb/scores/12_Variations_of_Twinkle_Twinkle_Little_Star.mxl)

색인 생성기는 공개 악보와 그 판본의 음열만 읽는다. 녹음의 생성·정렬이나 성능 측정을 위해 수집한 연주, 검증용 센서 데이터, 채점 결과는 색인 입력에 포함하지 않는다.

## 라벨 《물의 요정》의 연주 기반 기보 위치

Piano Scribe는 Maurice Ravel의 《Gaspard de la nuit》 제1곡 〈Ondine〉에 대해 ASAP가 공개한 피아노 연주 MIDI와 박·마디 주석을 변환했다. 원자료 저자는 Francesco Foscarin, Andrew McLeod, Philippe Rigaux, Florent Jacquemard, Masahiko Sakai다. 이 파생 데이터에는 원자료와 같은 **CC BY-NC-SA 4.0**이 적용된다. [공식 자료와 일곱 연주](https://github.com/fosfrancesco/asap-dataset/tree/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/Ravel/Gaspard_de_la_Nuit/1_Ondine) · [저자의 라이선스 표기](https://github.com/fosfrancesco/asap-dataset/blob/afc815c75c42e83a79c03feb6da8a35e77d4c6b8/README.md#license) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

ASAP의 연주 식별자는 `Albright01`, `GarritsonL05`, `KharselM09`, `KotysV11`, `Ladid03`, `LiYZ08`, `WangY09`이다. 이들의 타건 31,649개를 화음 안의 음높이 순서로 정리하고 각 타건의 기보 위치를 4분음표의 1/48 단위로 반올림했다. 배포 파일에는 연주별 음높이·기보 위치, 연주 식별자, 동일 MIDI 대조용 타건 지문을 담았다. 대상 연주 자신의 지문과 중복 지문은 제외하며, 다른 연주자 세 명 이상이 같은 기보 위치를 지지해야 결과에 사용할 수 있다.

원자료는 커밋 `afc815c75c42e83a79c03feb6da8a35e77d4c6b8`의 연주 MIDI 7개, 연주 주석 7개, 악보 MIDI·그 주석·MusicXML까지 17개다. 빌더는 각 파일의 크기와 SHA-256을 확인한 뒤, 검증된 파일만 별도 디렉터리에 옮겨 작업한다. 대상 판본 MusicXML의 SHA-256은 `b5d4c208aa1824dceeea9e223d36a27a7dac347c1eeef338d31c9fe13b3fe143`이다. 독립 빌드 두 번에서 배포 NPZ는 60,839바이트, SHA-256 `558b1b2adb0e2dfbc2c2c6eadc9d458ac5ccb0d461ba9022f73652cbd9d28b1d`로 일치했다. 프로젝트 루트에서 `uv run --frozen python scripts/build_performance_templates.py`로 재생성할 수 있다. [17개 입력 목록](../benchmarks/performance_transfer_manifest.json) · [빌더](../scripts/build_performance_templates.py)

## 공개 피아노 컬렉션 확장

추가 색인에는 1,294판본이 있다. 입력 녹음의 음열로 검색하며 각 컬렉션의 선정 기준은 전체 자료에 동일하게 적용한다. 원 판본의 보표·박 위치를 빌린 결과물에는 실제 사용한 판본의 출처와 변경 사실을 표기한다.

- **ATEPP v1.1, 292판본.** Huan Zhang, Jingjing Tang, Syed Rifat Mahmud Rafee, Simon Dixon, George Fazekas, Geraint Wiggins가 공개한 319개 악보를 검사했다. 저자 배포본의 라이선스는 CC BY 4.0이다. 판본에 명시한 저작권 및 원본 링크는 색인에 보존한다. 편곡 금지·권리 유보가 명시된 판본은 제외했고, PDMX와 MuseScore 원본 식별자가 같으면 개별 공개 라이선스가 있는 PDMX 파일을 우선했다. 배포 색인에는 원본 SHA-256과 공식 ZIP의 범위를 담는다. 조회 시 해당 판본의 바이트만 내려받아 확인한다. [저자 배포본과 라이선스](https://zenodo.org/records/7182820) · [연구 및 저자 정보](https://tangjjbetsy.github.io/ATEPP/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **PDMX, 977판본.** Phillip Long, Zachary Novack, Taylor Berg-Kirkpatrick, Julian McAuley가 공개한 254,077행에서 클래식 장르, 평가가 있는 중복 제거본, 유효 자료, 라이선스 충돌 없음, MIDI 피아노 프로그램만 쓰는 1~2트랙, 150음 이상을 선택했다. 1,112개 후보의 CSV와 각 원본 JSON에서 지정된 라이선스를 일치시켰다. 피아노 보표와 검색 가능한 음열을 가진 977개 원본 MXL을 오프라인 묶음에 보존했다. 881개는 CC0 1.0, 96개는 원본 메타데이터의 Public domain 표기다. 각 출판자의 이름, MuseScore 페이지, 원본 SHA-256을 판본별로 제공한다. [데이터 및 첨부 파일](https://zenodo.org/records/15571083) · [저자 저장소](https://github.com/pnlong/PDMX) · [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)
- **하이든 피아노 소나타, 25악장.** Craig Stuart Sapp이 Universal Edition의 1901년 악보를 Humdrum `**kern`으로 전사한 공개 저장소의 `kern/*.krn` 전체다. 각 파일의 `!!!YEM`에서 CC BY-NC-SA 4.0을 확인했다. 파일은 고정 커밋과 원본 해시로 식별하며, 반복 표지를 보존하도록 Verovio에서 MEI로 읽는다. [고정 원본 25개](https://github.com/craigsapp/haydn-piano-sonatas/tree/299abc8f11eed4982f9fcddf2fc519b7b50b6214/kern) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

`public-score-index.json.gz`는 1,029,071바이트이며 SHA-256은 `d7853a9d767afaf4080325dfab48433cd103ea71e120f14cc9383506a93ee915`다. `pdmx-classical.zip`은 32,461,042바이트이며 SHA-256은 `b828967326536903130571c4849bf1b1ec9d99c22aa08fadbb41928dbecad7a3`이다. ATEPP의 `ATEPP-1.1.zip`, PDMX의 `PDMX.csv`, `mxl.tar.gz`, `metadata.tar.gz`를 한 디렉터리에 저장한 뒤 프로젝트 루트에서 `uv run --frozen python scripts/build_public_piano_catalogue.py SOURCE_DIRECTORY OUTPUT_DIRECTORY`로 재현할 수 있다. [색인 빌더](../scripts/build_public_piano_catalogue.py)
