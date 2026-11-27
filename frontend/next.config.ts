import type { NextConfig } from "next";

// 画面からの /api/* をバックエンドに中継する（ブラウザは画面と同じ URL だけにアクセスすればよい）
const backend = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  experimental: {
    // 中継の待ち時間（既定は 30 秒）。プラン作成は AI と検索を何度も呼ぶので 30 秒を超えることがある
    proxyTimeout: 180_000,
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
