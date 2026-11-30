# StudyPlan AI

学習条件を入力 → AI スキル診断(3問) → AI が診断結果に応じた教材とスケジュールを提案、のウィザード型アプリ。
構成: Next.js(React/TypeScript) → REST/JSON → FastAPI → PostgreSQL / AI API(差し替え可) / 検索API

## 起動

### バックエンド (http://localhost:8000)
```
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env      # 必要なら編集
.venv\Scripts\uvicorn app.main:app --reload
```
- DB: 既定は SQLite。PostgreSQL は `docker compose up -d db` 後、`.env` の `DATABASE_URL` を有効化。
- AI: 既定 `AI_PROVIDER=mock`(キー不要)。`gemini` / `groq` / `claude` に切替可能(対応するキーを `.env` に設定)。
- 検索: `TAVILY_API_KEY` を設定すると、カタログに無い単元で教材を自動探索。

### フロントエンド (http://localhost:3000) ※ Node.js 18+ が必要
```
cd frontend
npm install
npm run dev
```
`/api/*` は `next.config.js` の rewrites で FastAPI(`BACKEND_URL`、既定 localhost:8000)へ転送します。
node-v26.13.1-x64　ダウンロードし、インストール済み

## 画面と API

| 画面 | パス | 主な API |
|---|---|---|
| 1. 学習条件の入力 | `/new` | `GET /api/topics`, `GET /api/levels/{id}`, `POST /api/availability` |
| 2. スキル診断 | `/new/diagnosis` | `GET /api/diagnosis/{id}`, `POST /api/diagnosis/result` |
| 3. 提案の確認 | `/new/proposal` | `POST /api/plan/propose`, `POST /api/plans` |
| マイプラン | `/plans` | `GET /api/plans` |

## スキル診断の仕様
1. 条件入力画面で「教材とスケジュールを提案してもらう」を押すと、診断画面(`/new/diagnosis`)へ進む(右上「スキップして提案へ」で飛ばすことも可能)。
2. **問題は AI(Gemini)が3問固定で生成**する。自己申告の現在レベルの1つ下〜目標レベルの範囲で、4択(最後は「わからない」)。
   AI が使えない/3問そろわない場合のみ、カタログのレビュー済み問題(先頭3問)で代替。どちらも無ければ診断不可となり、スキップのみ。
3. 3問目のボタンは「次へ」ではなく**「提案へ」**。押すと AI が回答を評価する(推定レベル・得意/苦手分野・講評)。AI 失敗時は採点ロジック(各レベル正答率 2/3 以上の最高レベル)で代替。
4. 評価結果は診断結果画面を挟まず、そのままプラン条件に反映して提案画面へ進む。
   - 現在レベル = `min(推定レベル, 目標レベル - 1)` に更新 → 開始レベルに応じて教材の選定・時間配分が変わる
   - 苦手分野(`weak_areas`)を教材検索(カタログに無い単元)と実践課題の生成プロンプトに渡す
5. 制約: カタログのある単元では、苦手分野は実践課題にのみ影響し、教材の選択・時間配分は変わらない。

## 主なロジック(backend/app)
- `availability.py` 稼働日数(曜日・祝日・年末年始を除外)× 1日の時間 = 総学習可能時間。学習75% / 復習10% / 予備15%。
- `planner.py` 教材選定(カタログ → roadmap.sh/検索のAI提案 → AI生成の実践課題)、日割りスケジュール、診断採点(AI 評価のフォールバック用)。
- `ai.py` Gemini 呼び出し。診断問題の生成・診断結果の評価・教材提案・実践課題の生成。API 失敗時はモック相当にフォールバック。
- `search.py` Tavily 検索と URL 実在確認(`VERIFY_URLS=0` で無効化)。
- `catalog.py` レビュー済み教材・診断問題(現状は EC2/VPC・Python・SQL・Docker)。
