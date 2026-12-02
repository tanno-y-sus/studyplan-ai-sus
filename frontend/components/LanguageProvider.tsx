"use client";

// 言語の切り替え。layout.tsx が Cookie から読んだ言語を受け取り、tr() が使う言語を描画の前に設定する。

import { useEffect, type ReactNode } from "react";

import { LANG_COOKIE, LANGS, currentLang, setCurrentLang, tr, type Lang } from "@/lib/i18n";

export function LanguageProvider({ lang, children }: { lang: Lang; children: ReactNode }) {
  // 子の描画より先に設定する（サーバー側の描画とブラウザ側の描画で同じ言語にするため）
  setCurrentLang(lang);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  return <>{children}</>;
}

/** 言語を選ぶプルダウン。選ぶと Cookie に保存して画面を読み込み直す（1年間保存） */
export function LanguageSwitcher({ dark = false }: { dark?: boolean }) {
  const lang = currentLang();
  return (
    <label className={`flex items-center gap-2 text-xs ${dark ? "text-slate-400" : "text-slate-500"}`}>
      <span>{tr("言語")}</span>
      <select
        aria-label={tr("言語")}
        value={lang}
        onChange={(e) => {
          const next = e.target.value as Lang;
          document.cookie = `${LANG_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
          window.location.reload();
        }}
        className={`h-8 flex-1 rounded-md border px-2 text-xs ${
          dark ? "border-slate-700 bg-slate-800 text-slate-200" : "border-slate-300 bg-white text-slate-700"
        }`}
      >
        {LANGS.map((l) => (
          <option key={l.code} value={l.code}>
            {l.label}
          </option>
        ))}
      </select>
    </label>
  );
}
