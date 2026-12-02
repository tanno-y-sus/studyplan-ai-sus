import type { Metadata } from "next";
import { cookies } from "next/headers";

import { LanguageProvider } from "@/components/LanguageProvider";
import { DEFAULT_LANG, LANG_COOKIE, isLang, setCurrentLang, tr, type Lang } from "@/lib/i18n";

import "./globals.css";

async function readLang(): Promise<Lang> {
  const value = (await cookies()).get(LANG_COOKIE)?.value;
  return isLang(value) ? value : DEFAULT_LANG;
}

export async function generateMetadata(): Promise<Metadata> {
  setCurrentLang(await readLang());
  return {
    title: "StudyPlan AI",
    description: tr("待機期間を、計画的な学習期間に。学びたい技術を入力すると、教材と日別スケジュールを AI が提案します。"),
  };
}

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const lang = await readLang();
  return (
    <html lang={lang}>
      <body className="antialiased">
        <LanguageProvider lang={lang}>{children}</LanguageProvider>
      </body>
    </html>
  );
}
