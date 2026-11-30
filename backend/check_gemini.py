"""Gemini に実際に問い合わせて、AI が使われているか確認する。  使い方: python check_gemini.py"""
import time

from dotenv import load_dotenv

load_dotenv()
from app import ai  # noqa: E402

print("provider :", ai.provider(), "(gemini ならキー読込OK / mock ならキー未設定)")
t = time.time()
try:
    r = ai._json('Docker の実践課題を JSON {"title":"","summary":""} で1つ日本語で出力')
    print(f"結果     : OK ({time.time() - t:.1f}秒)")
    print("title    :", r["title"])
    print("summary  :", r["summary"])
except Exception as e:
    print("結果     : NG ->", type(e).__name__, str(e)[:200])
