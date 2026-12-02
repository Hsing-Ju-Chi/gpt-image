#!/usr/bin/env python3
"""GPT 生圖 skill：用 OpenAI 官方 Image API 生圖，生完回報這張花多少錢。

只用 Python 內建功能，不用另外安裝任何套件。
金鑰放在同一個資料夾的 api-key.txt（OPENAI_API_KEY=sk-...），程式不會印出金鑰。

常用：
  python3 gen.py --setup                      第一次：建立金鑰檔並用文字編輯打開
  python3 gen.py --check                      確認金鑰能用（不生圖、不花錢）
  python3 gen.py "提示詞"                      生一張（預設 gpt-image-2.5-flare、中畫質、1:1）
  python3 gen.py "提示詞" --ratio 4:5          IG 輪播直式
  python3 gen.py "提示詞" --ref 產品照.jpg      放參考圖（例如產品照）
  python3 gen.py "提示詞" --model gpt-image-2.6-flare --quality high
  python3 gen.py --month                      這個月花了多少
"""
import argparse
import base64
import csv
import datetime as dt
import json
import mimetypes
import os
import platform
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY_FILE = HERE / "api-key.txt"
LOG_FILE = HERE / "usage-log.csv"

DEFAULT_MODEL = "gpt-image-2.5-flare"
DEFAULT_QUALITY = "medium"
USD_TWD = 32.0  # 換算台幣用的匯率，想改就改這個數字

# OpenAI 官方價目表（每 100 萬 token，美元），2026-11-11 查 developers.openai.com/api/docs/pricing
PRICES = {
    "gpt-image-2.6-sunburst": (5.00, 8.00, 30.00),
    "gpt-image-2.6-flare": (5.00, 8.00, 30.00),
    "gpt-image-2.5-sunburst": (5.00, 8.00, 30.00),
    "gpt-image-2.5-flare": (5.00, 8.00, 30.00),
    "gpt-image-2": (5.00, 8.00, 30.00),
}  # (文字輸入, 圖片輸入, 圖片輸出)

RATIOS = {
    "1:1": "1024x1024",   # 電商主圖、IG 方形貼文
    "4:5": "1088x1360",   # IG 輪播、直式貼文
    "16:9": "1920x1088",  # 網站 banner、YouTube 縮圖
    "9:16": "1088x1920",  # 限動、Reels 封面
    "A4": "1088x1536",    # 直式 DM、海報（A4 比例）
}


def say(msg):
    print(msg, flush=True)


def fail(msg):
    say("❌ " + msg)
    sys.exit(1)


# ---------- 金鑰 ----------

def setup():
    if not KEY_FILE.exists():
        KEY_FILE.write_text("OPENAI_API_KEY=", encoding="utf-8")  # 不換行：游標停在等號後面
        try:
            os.chmod(KEY_FILE, 0o600)
        except OSError:
            pass
        say(f"已建立金鑰檔：{KEY_FILE}")
    else:
        say(f"金鑰檔已經存在：{KEY_FILE}")
    opened = open_in_editor(KEY_FILE)
    say("請在打開的文字檔裡，把金鑰貼在 OPENAI_API_KEY= 後面（同一行、不要空格），存檔後關掉。")
    if platform.system() == "Darwin":
        say("沒看到視窗的話：點 Dock 上的「文字編輯」；或在 Finder 按 ⌘⇧G（前往檔案夾），"
            f"貼上 {KEY_FILE} 再按 Return。這個資料夾平常是隱藏的，直接找會找不到。")
    if not opened:
        say(f"（沒辦法自動打開，請自己用記事本或文字編輯打開這個檔案：{KEY_FILE}）")


def open_in_editor(path):
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.run(["open", "-e", str(path)], check=True)
        elif system == "Windows":
            subprocess.Popen(["notepad.exe", str(path)])
        else:
            subprocess.run(["xdg-open", str(path)], check=True)
        return True
    except Exception:
        return False


def load_key():
    text = ""
    if KEY_FILE.exists():
        text = KEY_FILE.read_text(encoding="utf-8-sig", errors="replace")
    for raw in text.splitlines():
        line = raw.strip().strip("﻿")
        if not line or line.startswith("#"):
            continue
        if "=" in line and line.split("=", 1)[0].strip().upper() == "OPENAI_API_KEY":
            line = line.split("=", 1)[1]
        line = line.strip().strip('"').strip("'").strip()
        if line.startswith("sk-"):
            return line
    env = os.environ.get("OPENAI_API_KEY", "").strip()
    if env.startswith("sk-"):
        return env
    if not KEY_FILE.exists():
        fail("還沒有金鑰檔。請先執行：python3 gen.py --setup")
    fail(f"金鑰檔裡還沒有金鑰（金鑰是 sk- 開頭的一長串）。請打開 {KEY_FILE}，"
         "貼在 OPENAI_API_KEY= 後面、存檔後再試一次。")


# ---------- 連線 ----------

def explain_http_error(code, detail):
    low = detail.lower()
    if code == 401:
        return "金鑰不對或已經被刪掉。請到 OpenAI 後台重新建立一把，貼進 api-key.txt。"
    if code == 403 and ("verif" in low or "organization" in low):
        return ("OpenAI 要求先完成「組織驗證」才能用生圖模型。到 platform.openai.com 的 "
                "Settings → Organization → General 按 Verify Organization，驗證完通常要等一下才生效。")
    if code == 403:
        return "這把金鑰沒有權限用這個模型（403）。確認金鑰的權限是 All，或到後台檢查組織驗證。"
    if code == 429 and ("quota" in low or "billing" in low or "credit" in low):
        return "帳戶裡的額度用完了，或還沒儲值。到 platform.openai.com 的 Billing 儲值後再試。"
    if code == 429:
        return "短時間內送太多次了，等一分鐘再試。"
    if code == 400 and "safety" in low:
        return "這個提示詞被 OpenAI 的安全系統擋下來了，換個說法再試。被擋下來的不會收費。"
    if code == 400:
        return "參數有問題（400），常見原因是尺寸不合規定或參考圖格式不支援。"
    if code >= 500:
        return "OpenAI 那邊暫時出問題，等幾分鐘再試。"
    return f"OpenAI 回傳錯誤 {code}。"


def request(url, key, body=None, content_type=None, method="POST"):
    headers = {"Authorization": f"Bearer {key}"}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r), time.time() - t0
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        try:
            msg = json.loads(detail).get("error", {}).get("message", "")
        except Exception:
            msg = detail[:300]
        msg = re.sub(r"sk-[A-Za-z0-9_\-*]+", "sk-…（已遮住）", msg or "")
        fail(explain_http_error(e.code, detail) + (f"\n   OpenAI 原文：{msg}" if msg else ""))
    except urllib.error.URLError as e:
        reason = str(e.reason)
        if "CERTIFICATE_VERIFY_FAILED" in reason:
            fail("Python 找不到網路憑證。Mac 用 python.org 安裝的 Python 常見這個問題：到「應用程式 → Python 3.x」"
                 "資料夾，連點兩下「Install Certificates.command」，跑完再試一次。")
        fail(f"連不上 OpenAI（{reason}）。確認網路正常再試。")


def multipart(fields, files):
    boundary = uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, path in files:
        ctype = mimetypes.guess_type(path.name)[0] or "image/png"
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; '
                      f'filename="{path.name}"\r\nContent-Type: {ctype}\r\n\r\n').encode())
        parts.append(path.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def check():
    key = load_key()
    request("https://api.openai.com/v1/models", key, method="GET")
    say("✅ 金鑰可以用（這一步沒有生圖，不花錢）。")


# ---------- 花費 ----------

def cost(model, usage):
    d = usage.get("input_tokens_details") or {}
    text_in = d.get("text_tokens", 0)
    image_in = d.get("image_tokens", 0)
    image_out = usage.get("output_tokens", 0)
    p_text, p_img_in, p_img_out = PRICES.get(model, PRICES[DEFAULT_MODEL])
    usd = (text_in * p_text + image_in * p_img_in + image_out * p_img_out) / 1e6
    return usd, image_out


def log_row(row):
    new = not LOG_FILE.exists()
    with LOG_FILE.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["時間", "模型", "尺寸", "畫質", "參考圖", "輸出token", "美元", "台幣", "檔案"])
        w.writerow(row)


def month_total(prefix=None):
    prefix = prefix or dt.datetime.now().strftime("%Y-%m")
    count, twd, usd = 0, 0.0, 0.0
    if LOG_FILE.exists():
        with LOG_FILE.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["時間"].startswith(prefix):
                    count += 1
                    usd += float(r["美元"])
                    twd += float(r["台幣"])
    return count, usd, twd


# ---------- 生圖 ----------

def check_size(size):
    try:
        w, h = [int(x) for x in size.lower().split("x")]
    except ValueError:
        fail(f"尺寸要寫成 寬x高，例如 1024x1024（收到的是 {size}）")
    problems = []
    if w % 16 or h % 16:
        problems.append("寬和高都要是 16 的倍數")
    if max(w, h) > 3840:
        problems.append("最長邊不能超過 3840")
    if not (1 / 3 <= w / h <= 3):
        problems.append("長寬比要在 1:3 到 3:1 之間")
    if not (655360 <= w * h <= 8294400):
        problems.append("總像素要在 655,360 到 8,294,400 之間")
    if problems:
        fail(f"尺寸 {size} 不合 OpenAI 規定：" + "、".join(problems))
    return w, h


def default_out_dir():
    # 存在目前開著的資料夾（Claude Code 這次對話的資料夾）裡的「GPT生圖」
    return Path.cwd() / "GPT生圖"


def generate(args):
    key = load_key()
    size = args.size or RATIOS[args.ratio]
    w, h = check_size(size)
    refs = [Path(p).expanduser() for p in (args.ref or [])]
    for p in refs:
        if not p.is_file():
            fail(f"找不到參考圖：{p}")
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            fail(f"參考圖要是 PNG、JPG 或 WEBP：{p.name}")
    out_dir = Path(args.out).expanduser() if args.out else default_out_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    if max(w, h) > 2560 or w * h > 2560 * 1440:
        say("提醒：超過 2560×1440 在 OpenAI 官方文件標示為實驗性，畫面可能比較不穩。")

    saved = []
    for i in range(args.count):
        say(f"生圖中（{args.model}、{args.quality}、{size}）⋯通常 10–20 秒")
        if refs:
            fields = {"model": args.model, "prompt": args.prompt, "size": size, "quality": args.quality}
            body, ctype = multipart(fields, [("image[]", p) for p in refs])
            resp, sec = request("https://api.openai.com/v1/images/edits", key, body, ctype)
        else:
            payload = {"model": args.model, "prompt": args.prompt, "size": size, "quality": args.quality}
            resp, sec = request("https://api.openai.com/v1/images/generations", key,
                                json.dumps(payload).encode(), "application/json")
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        name = f"{args.name}_{stamp}" if args.name else stamp
        if args.count > 1:
            name += f"_{i + 1}"
        path = out_dir / f"{name}.png"
        path.write_bytes(base64.b64decode(resp["data"][0]["b64_json"]))
        usd, tokens = cost(args.model, resp.get("usage") or {})
        twd = usd * USD_TWD
        log_row([dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), args.model, size, args.quality,
                 len(refs), tokens, f"{usd:.5f}", f"{twd:.2f}", str(path)])
        saved.append(path)
        say(f"✅ 存好了：{path}")
        say(f"   這張約 {twd:.2f} 元台幣（{usd:.4f} 美元，花了 {sec:.0f} 秒）")
        if args.model not in PRICES:
            say("   （價目表裡沒有這個模型，花費是用 2.5 的價格估的，實際以 OpenAI 後台為準）")

    n, usd_m, twd_m = month_total()
    say(f"   這個月用這個 skill 累計 {n} 張，約 {twd_m:.1f} 元（{usd_m:.2f} 美元）。"
        "實際扣款以 platform.openai.com 的 Usage 頁為準。")
    if args.open and platform.system() == "Darwin":
        subprocess.run(["open", str(saved[-1])])


def main():
    ap = argparse.ArgumentParser(description="用 OpenAI 官方 API 生圖，並回報花費")
    ap.add_argument("prompt", nargs="?", help="提示詞（中文可以）")
    ap.add_argument("--setup", action="store_true", help="建立金鑰檔並打開")
    ap.add_argument("--check", action="store_true", help="確認金鑰能用（不花錢）")
    ap.add_argument("--month", action="store_true", help="看這個月花了多少")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--quality", default=DEFAULT_QUALITY, choices=["low", "medium", "high", "xhigh", "max", "auto"])
    ap.add_argument("--ratio", default="1:1", choices=list(RATIOS))
    ap.add_argument("--size", help="自訂尺寸，例如 2048x2048（會蓋掉 --ratio）")
    ap.add_argument("--ref", action="append", help="參考圖路徑，可以放好幾次")
    ap.add_argument("--count", type=int, default=1, help="同一個提示詞生幾張（每張分開計費）")
    ap.add_argument("--out", help="存圖的資料夾（預設：目前資料夾裡的「GPT生圖」）")
    ap.add_argument("--name", help="檔名開頭，例如 商品主圖")
    ap.add_argument("--open", action="store_true", help="生完直接打開圖（Mac）")
    args = ap.parse_args()

    if args.setup:
        return setup()
    if args.check:
        return check()
    if args.month:
        n, usd, twd = month_total()
        return say(f"這個月用這個 skill 生了 {n} 張，約 {twd:.1f} 元（{usd:.2f} 美元）。")
    if not args.prompt:
        ap.print_help()
        sys.exit(1)
    if not 1 <= args.count <= 10:
        fail("--count 要在 1 到 10 之間")
    generate(args)


if __name__ == "__main__":
    main()
