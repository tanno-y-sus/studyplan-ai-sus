"use client";

// ログインボタン（Rive のアニメーション付き・お試し）
// アニメーションの中身は public/rive/login-button.riv（Rive エディタで作ったもの）。
// ホバーで浮く・押すと沈む動きは .riv の State Machine 1 のリスナーが持っているので、
// ここでは canvas を表示するだけでよい（マウスの動きは Rive が canvas から受け取る）。
// 読み込みに失敗したときは、ふつうのボタンを出す。

import { Alignment, Fit, Layout, RuntimeLoader, useRive } from "@rive-app/react-canvas";
import { useState } from "react";

import { Button } from "@/components/ui";

// Rive の本体（rive.wasm）は CDN ではなくこのアプリから配る（社内 LAN だけでも動くように）。
// public/rive/rive.wasm は npm run dev / build のときに scripts/copy-rive-wasm.mjs がコピーする
RuntimeLoader.setWasmUrl("/rive/rive.wasm");

const SRC = "/rive/login-button.riv";
const STATE_MACHINE = "State Machine 1";

export function RiveLoginButton({ label, busyLabel, busy }: { label: string; busyLabel: string; busy: boolean }) {
  const [failed, setFailed] = useState(false);
  const { RiveComponent } = useRive({
    src: SRC,
    stateMachines: STATE_MACHINE,
    autoplay: true,
    layout: new Layout({ fit: Fit.Cover, alignment: Alignment.Center }),
    onLoadError: () => setFailed(true),
  });

  if (failed) {
    return (
      <Button type="submit" className="h-12 w-full text-[15px]" disabled={busy}>
        {busy ? busyLabel : label}
      </Button>
    );
  }

  return (
    // アートボード（500×500）の真ん中にあるボタンの部分だけを切り取って表示する
    <button
      type="submit"
      disabled={busy}
      aria-label={busy ? busyLabel : label}
      className="relative block w-full overflow-hidden rounded-2xl outline-offset-4 disabled:cursor-wait"
      style={{ aspectRatio: "400 / 140" }}
    >
      <RiveComponent
        className="absolute left-1/2 top-1/2 aspect-square w-[125%] -translate-x-1/2 -translate-y-[51%]"
        aria-hidden
      />
      {busy && (
        <span className="absolute inset-0 flex items-center justify-center bg-slate-900/60 text-[15px] font-bold text-white">
          {busyLabel}
        </span>
      )}
    </button>
  );
}
