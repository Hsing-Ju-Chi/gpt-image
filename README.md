# GPT 生圖 gpt-image

讓 Claude Code 直接呼叫 OpenAI 的 GPT Image 生圖。你用中文說要什麼圖，它生好存進你的電腦，再告訴你這張花了多少錢。

## 這是什麼

- 一個 Claude Code 的 skill：`SKILL.md` 是給 Claude 看的說明，`gen.py` 是呼叫 OpenAI 官方 Image API 的小程式。
- 只用 Python 內建的功能，不用裝其他套件，也不經過任何第三方服務。
- 用你自己的 OpenAI API 帳號，生一張算一張的錢。每張生完會回報這張的花費和這個月累計。

## 要先準備

- Claude Code（電腦版 Claude App 的 Code 分頁也算）。Claude Code 只在 Claude 付費方案提供（2026 年 11 月的官方資訊）。
- OpenAI API 帳號：已經儲值、建好金鑰。
- Python 3（Mac 第一次用，可能會跳出要你安裝「命令列開發者工具」的視窗，按安裝就好）。

OpenAI 帳號怎麼開、怎麼儲值、費用試算、電商和社群圖的提示詞範例，都在完整教學頁：

https://hsingdaily.com/resources/claude-code-gpt-image

## 安裝

### 最快的方法：把這段貼給 Claude Code

打開 Claude Code，把下面這段整段貼進去送出，它會自己下載、安裝、帶你設定金鑰，最後生一張測試圖：

```text
請幫我安裝「GPT 生圖」skill：
1. 把 https://github.com/Hsing-Ju-Chi/gpt-image 安裝到我的 ~/.claude/skills/gpt-image/ 資料夾，完成後要有 ~/.claude/skills/gpt-image/SKILL.md。
2. 確認我的電腦有 Python 3 可以用（Windows 上可能叫 python）。沒有的話，一步一步教我裝。
3. 執行 ~/.claude/skills/gpt-image/gen.py --setup。它會建立一個金鑰檔並用文字編輯打開。請叫我把 OpenAI 金鑰貼在 OPENAI_API_KEY= 後面、存檔關掉，再跟你說「好了」。不要叫我把金鑰貼進對話，你也不要打開或讀取金鑰檔。
4. 我說好了之後，執行 gen.py --check 確認金鑰能用。
5. 用低畫質生一張測試圖：「白色背景上的一顆黃色檸檬，寫實商品攝影」，告訴我圖存在哪裡、花了多少錢。
```

Claude Code 會先問你能不能下載檔案、執行指令，看過內容按允許就好。

### 自己裝

會用終端機的話：

```bash
git clone https://github.com/Hsing-Ju-Chi/gpt-image.git ~/.claude/skills/gpt-image
python3 ~/.claude/skills/gpt-image/gen.py --setup
```

不想碰指令：按這個頁面上方綠色的「Code」按鈕 → Download ZIP → 解壓縮，把資料夾改名成 `gpt-image`（一定要是這個名字），放進 `~/.claude/skills/`。接著請 Claude Code 從上面那段的第 2 步開始做。

## 金鑰放在哪

`gen.py --setup` 會在 skill 資料夾裡建立 `api-key.txt`，你自己把金鑰貼進去。這個檔案只在你的電腦上，不會出現在對話裡；`SKILL.md` 也規定 Claude 不能打開它。

金鑰就像帳戶密碼：不要把整個 `gpt-image` 資料夾傳給別人。金鑰外洩時，到 OpenAI 後台的 API keys 頁刪掉那把、建一把新的，再執行 `gen.py --setup` 貼新的。

## 怎麼用

裝好之後開一個新對話，直接用中文說你要什麼圖：

```text
幫我生一張 IG 輪播封面：米白色紙質感背景，上方黑色細明體大標題「把日子過慢一點」，下面放一張清晨窗邊手沖咖啡的底片風照片，大量留白。
```

要放產品照當參考，告訴 Claude 照片在哪裡就好。想知道整個月花多少，問它「這個月生圖花了多少？」

可以調的設定（比例、畫質、模型、一次生幾張）寫在 `SKILL.md`，用中文跟 Claude 說就好，不用記參數。

## 費用

預設是 gpt-image-2.5-flare 中畫質，1024×1024 一張約 0.43 元台幣。各種設定的價格表在 `SKILL.md`，是 2026 年 11 月用作者的 OpenAI API 帳號實際生圖、照 OpenAI 回傳的用量換算的，1 美元以 32 元台幣計。實際扣款以 OpenAI 後台的 Usage 頁為準。

## 出處

阿幸 hsing.daily 製作，免費提供。

- Instagram：[@hsing.daily](https://www.instagram.com/hsing.daily/)
- 資源中心：https://hsingdaily.com
