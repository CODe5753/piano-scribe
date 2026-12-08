# ![Piano Scribe](docs/assets/cover.png)

[![Version 0.6.0](https://img.shields.io/badge/version-0.6.0-326B59)](pyproject.toml) [![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](.python-version) [![PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/licence-PolyForm%20Noncommercial-326B59)](LICENSE)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · **繁體中文** · [更新紀錄](CHANGELOG.md) · [貢獻指南](CONTRIBUTING.md)

Piano Scribe 能把鋼琴獨奏轉寫成雙手鋼琴譜。輸入 YouTube 連結或本機音訊、影片、演奏 MIDI 檔案，就能匯出適合 A4 列印的 PDF、可編輯的 MusicXML，以及記錄觸鍵時刻、力道和踏板動作的演奏 MIDI。

![在自己電腦上執行的 Piano Scribe](docs/assets/gui-preview.png)

[觀看檔案轉成 PDF 的過程](docs/assets/gui-demo.gif) · [下載專案 ZIP](https://github.com/CODe5753/piano-scribe/archive/refs/heads/main.zip)

## 用瀏覽器製作樂譜

請先依下方說明安裝作業系統所需的工具，再解壓縮 ZIP 並開啟啟動檔。第一次執行時需要連上網路，下載轉譜所需的軟體。

在 macOS 上按兩下 `Open Piano Scribe.command`，在 Windows 上按兩下 `Open Piano Scribe.cmd`。在 Linux 上，請在解壓縮後的資料夾執行 `sh "Open Piano Scribe.sh"`。

貼上 YouTube 連結或選擇錄音檔。轉譜期間請保持啟動視窗開啟，完成後即可開啟 PDF 或儲存可編輯的 MusicXML。想先試一小段錄音，可以選擇解壓縮資料夾中的 `docs/examples/promises-to-keep.mp3`。

範例曲目是巴哈《郭德堡變奏曲》第一變奏。Piano Scribe 根據 Kimiko Ishizaka 2012 年的錄音，參照 Noctave 以 OpenGoldberg 為底本編訂的樂譜，自動產生了這份三頁的 PDF。範例採用 CC BY 4.0 授權。[檢視範例樂譜](docs/examples/goldberg-variation-1.pdf) · [錄音、譜本與署名](docs/examples/README.md)

想看看沒有參考譜時的效果，可以聽聽 Kevin MacLeod 的《Promises to Keep》開頭 40 秒，再對照程式僅憑這段錄音產生的樂譜。[試聽片段](docs/examples/promises-to-keep.mp3?raw=true) · [檢視未經人工修改的樂譜](docs/examples/promises-to-keep.pdf) · [錄音來源與重現步驟](docs/examples/README.md#promises-to-keep)

## 安裝

指令列工具支援 Apple 晶片 Mac、Linux（x86-64、ARM64）和 Windows x64。這段巴哈錄音的 YouTube 版本在 macOS 和 Debian 12 ARM64 上都產生了三頁 PDF。Ubuntu 24.04 x86-64 和 Windows Server 2022 x64 已在原生環境中驗證了從本機檔案產生 PDF 的流程。[各平台測試](https://github.com/CODe5753/piano-scribe/actions/workflows/platform-check.yml)

先按作業系統安裝所需工具，再按下文步驟產生第一份樂譜。用 Git 下載專案原始碼，uv 設定 Python 3.11 環境，FFmpeg 解碼音訊。下載 YouTube 音訊時還需要 Deno 執行 JavaScript。

**macOS · Apple 晶片**　用 Homebrew 安裝指令列工具和 Cairo。[Homebrew](https://brew.sh/)

```sh
brew install git uv ffmpeg deno cairo
```

**Linux · Debian 或 Ubuntu，x86-64 或 ARM64**　以下指令會安裝 FFmpeg 和排印曲名、署名所需的字型，並為目前的使用者安裝 uv 和 Deno。[uv 安裝指南](https://docs.astral.sh/uv/getting-started/installation/) · [Deno 安裝指南](https://docs.deno.com/runtime/getting_started/installation/)

```sh
sudo apt update
sudo apt install git ffmpeg curl unzip build-essential fonts-noto-cjk
curl -LsSf https://astral.sh/uv/install.sh | sh
curl -fsSL https://deno.land/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.deno/bin:$PATH"
```

**Windows · x64**　在 PowerShell 中執行以下指令，然後重新開啟終端機，讓新的 PATH 生效。曲名含有中、韓文時，請安裝相應的系統字型，例如中文用微軟正黑體，韓文用 Malgun Gothic。

```powershell
winget install -e --id Git.Git
winget install -e --id astral-sh.uv
winget install -e --id Gyan.FFmpeg
winget install -e --id DenoLand.Deno
```

### 產生第一份樂譜

```sh
git clone https://github.com/CODe5753/piano-scribe.git
cd piano-scribe
uv sync --frozen
```

下載第一變奏的 FLAC 檔案，以 `goldberg-variation-1.flac` 為名儲存到剛下載的專案資料夾中。演奏者 Kimiko Ishizaka 已將這份錄音貢獻給公共領域。[下載 FLAC](https://archive.org/download/OpenGoldbergVariations/Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2002%20Variatio%201%20a%201%20Clav..flac) · [在 YouTube 試聽](https://youtu.be/T7J_MHLgRt4) · [錄音專案](https://opengoldbergvariations.org/)

```sh
uv run --frozen piano-scribe 'goldberg-variation-1.flac'
```

要轉寫 YouTube 影片，請將 `YOUTUBE_URL` 換成影片連結。下載前請確認平台條款和權利人的使用條件允許下載音訊並按你的用途使用。[YouTube 服務條款](https://www.youtube.com/static?template=terms&hl=zh-TW)

```sh
uv run --frozen piano-scribe 'YOUTUBE_URL'
```

轉換完成後，終端機會顯示 PDF 的路徑。預設儲存位置是系統「音樂」資料夾下的 `Piano Scribe/<title>/`。用 `-o` 可另選輸出目錄，加上 `--open` 可自動開啟 PDF。同一標題再次轉換時，新的輸出資料夾會自動編號。Mac 使用者也可以在 Finder 中按兩下 **Piano Scribe.command** 啟動程式。

音訊分析在本機完成。首次使用 DuET 時需要下載約 428 MB 的模型權重，之後可從快取讀取。獲取 YouTube 音訊或尚未快取的公開譜本也需要聯網。

想離線確認安裝是否成功，可以把專案附帶的 MIDI 範例轉成 PDF。範例只有四個音符，產生的樂譜應為一頁。[離線測試步驟](docs/examples/README.md#four-note-installation-check)

## 常用轉譜方式

```sh
# 從本機錄音的 1:20 處開始，轉寫 30 秒。
uv run --frozen piano-scribe 'recital.m4a' --start 1:20 --duration 30 --title 'Excerpt'

# 指定自己的參考譜，按譜面位置記下實際彈奏的音。
uv run --frozen piano-scribe 'recital.wav' --reference 'my-edition.musicxml'

# 根據已知拍號和固定速度（以四分音符為一拍），將儲存的 MIDI 重新制譜。
uv run --frozen piano-scribe 'performance.mid' --meter 3/4 --bpm 110
```

遇到速度有伸縮（rubato）的演奏，先用預設設定。如果整段音符的時值都縮短為應有的一半，或都延長為兩倍，可用儲存的 MIDI 加上 `--beat-scale 2` 或 `--beat-scale 1/2` 重新制譜。執行 `uv run --frozen piano-scribe --help` 可檢視全部選項。

## 輸出檔案

| 檔案 | 內容 |
| --- | --- |
| `score.pdf` | 完整演奏的 A4 鋼琴譜，採用大譜表，標有小節線和踏板記號。反覆段落每一遍的變化都會保留。 |
| `score.musicxml` | 用樂譜編輯軟體開啟，可調整音高、節奏、聲部、左右手分配和小節線。 |
| `performance.mid` | 記錄按鍵和松鍵的時刻、觸鍵力道與踏板動作。可用它嘗試不同的記譜設定。 |
| `report.json` | 列出所選錄音片段、參考譜本、轉寫方法、音符數、各階段耗時，以及需要複核的段落。 |
| `practice.pdf`、`practice.musicxml` | 如果參考譜含有反覆段落，而且每遍奏法有所不同，程式會另存一份較短的練習譜，每小節只取首次演奏的內容。 |

## 匹配譜本與錄音

Transkun 識別演奏中的觸鍵，Piano Scribe 按觸鍵順序在本機的譜庫索引中查詢匹配的版本。索引收錄了 3,735 份譜本。確認匹配後，程式按譜本確定每個音記在哪一拍、時值多長、寫在哪一行譜表上，同時保留演奏者加的裝飾音和反覆時的變化。遇到沒有匹配譜本的作品（例如原創曲或改編曲），則由 DuET 根據演奏推斷節拍、聲部和譜表分配。兩個聲部共用同一個音時，一次觸鍵也可能記成兩個符頭。[譜本來源與使用條款](licenses/Score-catalogue.md) · [程式如何處理反覆與跳回記號](benchmarks/printed-returns.md)

| 用途 | 操作 |
| --- | --- |
| 使用自己的譜本 | 用 `--reference` 指定 MusicXML、MXL、Humdrum KERN 檔案或整個資料夾。放在系統「音樂」資料夾下 `Piano Scribe References/` 中的譜本會自動參與匹配。 |
| 只按演奏記譜 | `--no-reference` 會同時關閉公開譜庫和本機參考譜庫。 |
| 比較同一次錄音的不同發行版本 | `--timing-reference 'master.flac'` 會逐段比對波形，並在報告中記錄可確認的時間差異，如開頭延遲、隨時間累積的偏移或區域性剪輯。 |
| 用另一種模型從音訊產生對照譜 | 加上 `--compare-rubato` 可得到 `rubato.pdf` 和 `rubato.musicxml`。首次使用時會額外下載約 816 MB 的模型權重。 |

## 校對樂譜

快速樂句可能會漏記音符。遇到連音符或速度伸縮明顯的樂句，音符也可能落在錯誤的拍點上。對照錄音核對這些小節，再在 `score.musicxml` 中調整音高、節奏或小節線。

演奏者可能會改變裝飾音，或在反覆時略改樂句。完整樂譜按實際演奏順序展開，因此小節號有時與印刷版不同。基準測試分別考察觸鍵識別是否準確、產生的樂譜與參考譜有多吻合。[評估方法與結果](benchmarks/README.md)

## 授權條款與元件

Piano Scribe 的原創程式碼可供查閱，程式碼及配套文件均採用 **PolyForm Noncommercial 1.0.0** 授權條款。根據條款，可以出於非商業目的使用、修改和再分發。授權條款列明的機構無論經費來源如何，均可使用。用本程式提供收費制譜服務須另行獲得授權。分享產生的樂譜前，請確認曲目及所用譜本的許可條件。[授權條款全文](LICENSE) · [適用範圍與第三方宣告](licenses/Scope.md)

yt-dlp 獲取音訊，FFmpeg 解碼，Transkun 識別觸鍵，DuET 和 music21 負責記譜，再由 Verovio 排版。產生 PDF 時，macOS 使用 Cairo 和 Quartz，Linux 和 Windows 使用隨附的 Typst 引擎。[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [FFmpeg](https://ffmpeg.org/) · [Transkun](https://github.com/Yujia-Yan/Transkun) · [DuET](https://github.com/wei-zeng98/DuET) · [music21](https://github.com/cuthbertLab/music21) · [Verovio](https://github.com/rism-digital/verovio)

- **Transkun V2** 的程式碼採用 MIT 授權條款。2.0.1 發行包附帶模型權重，未為權重單列授權條款。[MIT 宣告](licenses/Transkun.txt) · [上游發行包](https://pypi.org/project/transkun/2.0.1/)
- **DuET** 的程式碼採用 MIT 授權條款，模型權重採用 **CC BY-NC 4.0**。如需將權重用於商業用途，須另行取得許可。[程式碼授權條款](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE) · [模型授權條款](https://github.com/wei-zeng98/DuET/blob/ba5a21466fba4c70c60e851cff65ae47c96de963/LICENSE-MODEL)
- **Rubato** 是可選元件。使用 `--compare-rubato` 可從同一段音訊產生一份對照譜。首次使用時，uv 會在獨立環境中安裝指定版本的上游指令列工具，並下載約 816 MB 的模型權重。程式碼和模型權重均採用 AGPL-3.0。預設安裝不含 Rubato。[Rubato 發行版](https://github.com/nctamer/rubato-transcription/releases/tag/v1) · [分發許可範圍](licenses/Scope.md)
- **譜本與標註**各有使用條款。源自 ASAP 的《水妖》（*Ondine*）節拍時間標註採用 CC BY-NC-SA 4.0。報告以及 MusicXML、PDF 的後設資料均記錄了參考譜本的署名。《郭德堡變奏曲》範例 PDF 和封面中的樂譜節選採用 CC BY 4.0 授權。[譜本許可宣告](licenses/Score-catalogue.md) · [範例署名](docs/examples/README.md)

執行 `uv run --frozen pytest -q` 即可執行迴歸測試。
