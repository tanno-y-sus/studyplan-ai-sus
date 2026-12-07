// Rive のアニメーションを動かす本体（rive.wasm）を public/rive にコピーする。
// 何もしないと、ブラウザが毎回インターネット上の CDN（unpkg）から取ってくるため、
// 社内 LAN だけの環境では読み込めない。npm run dev / build の前に自動で実行される。
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("public/rive", { recursive: true });
copyFileSync("node_modules/@rive-app/canvas/rive.wasm", "public/rive/rive.wasm");
