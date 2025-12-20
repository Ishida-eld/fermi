# Fermi Auto - フェルミ漫画大学風動画自動生成システム

## 概要
お題を入力するだけで、フェルミ漫画大学スタイルの解説動画を自動生成するシステム。

## システム構成

### コアモジュール
- `main.py` - メインエントリーポイント
- `script_engine.py` - 台本生成（りん・ケンジの対話形式）
- `segmenter.py` - 台本→映像指示変換（画像生成プロンプト含む）
- `visual_engine.py` - 画像合成エンジン
- `agent_image_adapter.py` - 画像生成アダプター
- `voicevox_adapter.py` - VOICEVOX音声生成
- `video_assembler.py` - 最終動画アセンブリ

### アセット
- `assets/chars/` - キャラクター素材（りん・ケンジ）
- `assets/bg/` - 背景素材

### 生成ファイル
- `script.json` - 生成された台本
- `segments.json` - 詳細な映像指示
- `image_generation_requests.json` - 画像生成リクエストログ
- `generated_images/` - 生成された挿絵
- `temp_assets/` - 一時ファイル（音声・画像）
- `output_full.mp4` - 最終出力動画

## 使用方法

### 基本実行
```bash
./venv/bin/python main.py "お題"
```

### 出力
- `script.json` - 台本
- `segments.json` - 映像指示
- `output_full.mp4` - 最終動画

## 技術スタック
- **台本生成:** Agent（Gemini）による直接生成
- **音声合成:** VOICEVOX（ローカル）
- **画像生成:** Agent主導型（Gemini API）
- **動画編集:** MoviePy

## フェルミ風スタイルガイド
すべての挿絵は以下のスタイルで統一：
- アニメ調イラスト
- クリーンな線画
- ソフトなパステルカラー
- 教育的な雰囲気
- 新海誠風のライティング

## 開発メモ
- `google-generativeai`ライブラリは使用しない（Agent直接実行）
- VOICEVOXはローカルで起動必須（http://127.0.0.1:50021）
- 画像生成はAgent主導型（リクエストをJSONに記録→Agent処理）
