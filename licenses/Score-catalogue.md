# 피아노 판본 색인의 출처

Piano Scribe는 각 악보에서 음높이 다섯 개씩을 해싱해 검색 색인을 만들었다. 색인 항목마다 출처 페이지, 해당 파일의 이용 조건과 저작자 표기, SHA-256이 들어 있다. 녹음에 적용한 판본의 원출처와 변경 사실은 결과 보고서, MusicXML, PDF 문서 속성에 함께 기록한다.

- ASAP v1.2는 Francesco Foscarin, Andrew McLeod, Philippe Rigaux, Florent Jacquemard, Masahiko Sakai의 연구 자료다. 이 컬렉션에서 파생한 색인 항목과 해당 악보의 파생물에는 CC BY-NC-SA 4.0이 적용된다. [공식 배포처](https://github.com/fosfrancesco/asap-dataset) · [원 논문](https://archives.ismir.net/ismir2020/paper/000127.pdf) · [라이선스](https://creativecommons.org/licenses/by-nc-sa/4.0/)
- Noctave의 연습곡 목록과 무료 라이브러리에는 Mutopia, 쇼팽 연구소, MuseScore 등에서 유래한 개별 판본이 있다. 각 파일의 전자판에 적힌 라이선스와 기여자를 색인에 보존한다. [Noctave 악보](https://noctavepiano.com/en/sheet-music/) · [무료 라이브러리](https://noctavepiano.com/en/free-library/)
- Artform이 공개한 기악 MusicXML 가운데 전자판에 이용 조건이 명시된 자료를 사용했다. IMSLP, Mutopia, PDMX 등 상위 자료 및 기여자는 해당 파일의 권리 표기에 따른다. [Artform 공개 악보](https://jamescarterpiano.com/sheet-music/) · [PDMX 프로젝트](https://github.com/pnlong/PDMX)
- 보관된 바흐 푸가 48곡은 Kyle Rother가 2015년 케이프타운 대학교에서 출판한 LilyPond 악보에서 변환했다. 출판처는 CC BY 4.0으로 제공한다. 변환 과정에서 원본의 성부별 음높이와 시작 박을 보존하고 피아노 양손 보표와 이명동음 표기를 재구성했다. [원본 두 권](https://open.uct.ac.za/items/d2a6887b-7196-4fbe-8b56-a469bf557f93) · [라이선스](https://creativecommons.org/licenses/by/4.0/)

- 모차르트 K.265에는 Solángel이 입력한 MuseTrainer의 전곡 판본도 있다. 배포처는 이 판본을 퍼블릭 도메인으로 제공한다. Noctave의 2019년 입력본과 같은 자료를 참고했는지는 확인되지 않아 계보 차단 평가에서는 두 판본을 함께 제외한다. [원본 MusicXML](https://github.com/musetrainer/library/blob/9128876f6164d96997c877a2be843349a32bdabb/scores/12_Variations_of_Twinkle_Twinkle_Little_Star.mxl)

색인 생성기는 공개 악보와 그 판본의 음열만 읽는다. 녹음의 생성·정렬이나 성능 측정을 위해 수집한 연주, 검증용 센서 데이터, 채점 결과는 색인 입력에 포함하지 않는다.
