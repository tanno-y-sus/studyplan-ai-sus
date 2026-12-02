// 画面の言語（日本語・英語・フランス語・ポルトガル語・中国語・韓国語）。
// 文言は日本語をそのままキーにして tr("日本語の文言") で引く。訳がない文言は日本語のまま表示する。
// 選んだ言語は Cookie（LANG_COOKIE）に保存し、layout.tsx がサーバー側で読んで LanguageProvider に渡す。

import en from "./locales/en.json";
import fr from "./locales/fr.json";
import ko from "./locales/ko.json";
import pt from "./locales/pt.json";
import zh from "./locales/zh.json";

export const LANGS = [
  { code: "ja", label: "日本語", locale: "ja-JP" },
  { code: "en", label: "English", locale: "en-US" },
  { code: "fr", label: "Français", locale: "fr-FR" },
  { code: "pt", label: "Português", locale: "pt-BR" },
  { code: "zh", label: "中文", locale: "zh-CN" },
  { code: "ko", label: "한국어", locale: "ko-KR" },
] as const;

export type Lang = (typeof LANGS)[number]["code"];
export const DEFAULT_LANG: Lang = "ja";
export const LANG_COOKIE = "studyplan_lang";

const DICTS: Record<Exclude<Lang, "ja">, Record<string, string>> = { en, fr, pt, zh, ko };

let current: Lang = DEFAULT_LANG;

export function isLang(value: unknown): value is Lang {
  return LANGS.some((l) => l.code === value);
}

export function setCurrentLang(lang: Lang) {
  current = lang;
}

export function currentLang(): Lang {
  return current;
}

/** 日付・数値の表示に使うロケール（例：ja-JP） */
export function currentLocale(): string {
  return LANGS.find((l) => l.code === current)?.locale ?? "ja-JP";
}

/**
 * 文言を今の言語にする。{0}, {1} … は args で置き換える。
 * 例：tr("{0}件", 3) → 日本語「3件」、英語「3 items」
 */
export function tr(key: string, ...args: unknown[]): string {
  const text = current === "ja" ? key : (DICTS[current][key] ?? key);
  if (!args.length) return text;
  return text.replace(/\{(\d+)\}/g, (m, i) => (Number(i) < args.length ? String(args[Number(i)]) : m));
}
