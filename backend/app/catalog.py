"""育成担当がレビュー済みの教材・問題カタログ(PostgreSQL 化する場合はここを seed 元にする)。"""

LEVELS = {1: "未経験", 2: "入門", 3: "初級", 4: "中級", 5: "実務"}

LEVEL_GUIDE = {
    "aws-ec2-vpc": {
        2: "リージョン・VPC・EC2 の役割を説明できる",
        3: "手順どおりに EC2 を起動し SSH 接続できる",
        4: "VPC を設計し、パブリック/プライベートサブネットを構成できる",
        5: "可用性・セキュリティを考慮して本番構成を設計・運用できる",
    },
}

# id, 表示名, 説明, 検索キーワード, カタログ有無, 範囲が広い(絞り込み推奨)
TOPICS = [
    {"id": "aws", "name": "AWS(クラウド全般)", "keywords": ["aws", "amazon", "クラウド"], "source": "catalog", "broad": True},
    {"id": "aws-ec2-vpc", "name": "AWS / EC2・VPC(ネットワーク・サーバー)", "keywords": ["aws", "ec2", "vpc", "ネットワーク"], "source": "catalog"},
    {"id": "aws-lambda", "name": "AWS / Lambda(サーバーレス)", "keywords": ["aws", "lambda", "サーバーレス"], "source": "ai"},
    {"id": "python", "name": "Python 基礎", "keywords": ["python", "パイソン"], "source": "catalog"},
    {"id": "sql", "name": "SQL", "keywords": ["sql", "データベース", "db"], "source": "catalog"},
    {"id": "docker", "name": "Docker", "keywords": ["docker", "コンテナ"], "source": "catalog"},
    {"id": "react", "name": "React", "keywords": ["react", "リアクト"], "source": "ai"},
]

ROADMAP_SLUG = {"aws": "aws", "aws-ec2-vpc": "aws", "aws-lambda": "aws", "python": "python",
                "sql": "sql", "docker": "docker", "react": "react"}

# level_from <= 現在レベル かつ level_to > 現在 の教材を、目標までの範囲で採用
MATERIALS = {
    "aws-ec2-vpc": [
        {"title": "AWS 公式ドキュメント:EC2 ユーザーガイド", "url": "https://docs.aws.amazon.com/ec2/",
         "hours": 12, "tags": ["インスタンスの起動", "キーペア", "セキュリティグループ", "EBS"], "from": 1, "to": 3},
        {"title": "AWS 公式ドキュメント:VPC ユーザーガイド", "url": "https://docs.aws.amazon.com/vpc/",
         "hours": 9, "tags": ["サブネット", "ルートテーブル", "インターネットゲートウェイ"], "from": 1, "to": 4},
        {"title": "AWS Well-Architected フレームワーク", "url": "https://docs.aws.amazon.com/wellarchitected/",
         "hours": 10, "tags": ["信頼性", "セキュリティ", "コスト最適化"], "from": 3, "to": 5},
    ],
    "python": [
        {"title": "Python 公式チュートリアル", "url": "https://docs.python.org/ja/3/tutorial/",
         "hours": 14, "tags": ["データ型", "制御構文", "関数", "モジュール"], "from": 1, "to": 3},
        {"title": "Python 標準ライブラリ ツアー", "url": "https://docs.python.org/ja/3/tutorial/stdlib.html",
         "hours": 6, "tags": ["os", "json", "datetime"], "from": 2, "to": 4},
    ],
    "sql": [
        {"title": "PostgreSQL 公式チュートリアル", "url": "https://www.postgresql.jp/document/current/html/tutorial.html",
         "hours": 10, "tags": ["SELECT", "JOIN", "集計"], "from": 1, "to": 3},
        {"title": "PostgreSQL 性能に関するヒント", "url": "https://www.postgresql.jp/document/current/html/performance-tips.html",
         "hours": 8, "tags": ["インデックス", "EXPLAIN"], "from": 3, "to": 5},
    ],
    "docker": [
        {"title": "Docker 公式 Get Started", "url": "https://docs.docker.com/get-started/",
         "hours": 8, "tags": ["イメージ", "コンテナ", "Compose"], "from": 1, "to": 3},
        {"title": "Dockerfile ベストプラクティス", "url": "https://docs.docker.com/build/building/best-practices/",
         "hours": 5, "tags": ["マルチステージ", "レイヤキャッシュ"], "from": 3, "to": 5},
    ],
}

# 診断問題。level = 問題の難易度(2〜4)。answer = 正解 index。最後の選択肢は「わからない」
QUESTIONS = {
    "aws-ec2-vpc": [
        {"id": "q1", "level": 2, "text": "VPC とは何ですか?",
         "choices": ["AWS 上に作る論理的に分離された仮想ネットワーク", "仮想マシンのイメージ", "ストレージサービス", "わからない"], "answer": 0},
        {"id": "q2", "level": 2, "text": "EC2 の説明として正しいものはどれですか?",
         "choices": ["オブジェクトストレージ", "仮想サーバーを提供するサービス", "DNS サービス", "わからない"], "answer": 1},
        {"id": "q3", "level": 3, "text": "EC2 インスタンスに SSH で接続できません。セキュリティグループで最初に確認すべき設定はどれですか?",
         "choices": ["インスタンスタイプ", "インバウンドルールで 22 番ポートが許可されているか", "EBS ボリュームのサイズ", "わからない"], "answer": 1},
        {"id": "q4", "level": 3, "text": "EC2 に接続するための SSH 鍵ペアについて正しいものはどれですか?",
         "choices": ["秘密鍵は AWS から何度でも再ダウンロードできる", "秘密鍵は作成時にしか取得できないため安全に保管する", "鍵は不要でパスワードのみで接続する", "わからない"], "answer": 1},
        {"id": "q5", "level": 4, "text": "インターネットへ出られるパブリックサブネットの条件として必要なのはどれですか?",
         "choices": ["NAT ゲートウェイのみ", "インターネットゲートウェイへのルートを持つルートテーブル", "Elastic IP を 2 つ以上", "わからない"], "answer": 1},
    ],
    "python": [
        {"id": "q1", "level": 2, "text": "リストを表すリテラルはどれですか?",
         "choices": ["(1, 2, 3)", "[1, 2, 3]", "{1, 2, 3}", "わからない"], "answer": 1},
        {"id": "q2", "level": 2, "text": "`len('abc')` の結果は?", "choices": ["2", "3", "4", "わからない"], "answer": 1},
        {"id": "q3", "level": 3, "text": "辞書 d から存在しないキーでも KeyError にせず取得するメソッドは?",
         "choices": ["d.find()", "d.get()", "d.pop()", "わからない"], "answer": 1},
        {"id": "q4", "level": 3, "text": "リスト内包表記 `[x*x for x in range(3)]` の結果は?",
         "choices": ["[0, 1, 4]", "[1, 4, 9]", "[0, 1, 2]", "わからない"], "answer": 0},
        {"id": "q5", "level": 4, "text": "ジェネレータ関数の特徴として正しいものは?",
         "choices": ["return で値を返す", "yield により値を逐次生成する", "必ずリストを返す", "わからない"], "answer": 1},
    ],
}
