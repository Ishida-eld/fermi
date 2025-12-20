import json
import os
import google.generativeai as genai

class ScriptEngine:
    def __init__(self):
        # Gemini API設定
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

    def generate_script(self, source_text):
        """
        Gemini APIを使用して教育動画用の台本を生成
        
        Args:
            source_text: トピックまたはURL
            
        Returns:
            dict: 台本データ（title, segments）
        """
        print(f"Generating script for topic: '{source_text[:50]}...'")
        
        prompt = f"""
あなたは教育系YouTube動画の台本作成AIです。以下のトピックについて、CameronとTakeruの2人のキャラクターによる会話形式の台本を作成してください。

【トピック】
{source_text}

【台本の要件】
1. 文字数: 1000文字程度（±200文字）
2. 形式: CameronとTakeruの対話形式
3. 構成:
   - 冒頭: Displayによる章タイトル（例: 【第1章】〇〇〇）
   - 本編: 8〜12セグメントの会話
   - 結論: Displayによる結論タイトル（例: 【結論】〇〇〇）

【キャラクター設定】
- Cameron: 知的で落ち着いた女性。データや事実を提示する役割。
- Takeru: 元気で素直な男性。驚いたり質問したりする役割。
- Display: ナレーション。章タイトルや結論のみ。

【出力形式】
必ずJSON形式で出力してください。以下の形式に従ってください:

{{
  "title": "トピックを表す短いタイトル（英語、スペースなし、例: Sleep_Deprivation）",
  "segments": [
    {{
      "speaker": "Display",
      "line": "【第1章】〇〇〇",
      "emotion": "none",
      "background": "black"
    }},
    {{
      "speaker": "Cameron",
      "line": "セリフ内容",
      "emotion": "question/normal/confident",
      "background": "simple_blue"
    }},
    {{
      "speaker": "Takeru",
      "line": "セリフ内容",
      "emotion": "thinking/surprised/normal",
      "background": "simple_blue"
    }},
    ...
    {{
      "speaker": "Display",
      "line": "【結論】〇〇〇",
      "emotion": "none",
      "background": "black"
    }}
  ]
}}

【重要】
- 必ずJSON形式のみを出力してください（説明文は不要）
- 会話は自然で教育的な内容にしてください
- データや統計を含めると効果的です
- 合計文字数が1000文字程度になるようにしてください
"""
        
        try:
            response = self.model.generate_content(prompt)
            response_text = response.text.strip()
            
            # JSONブロックを抽出（```json ... ``` の場合に対応）
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()
            
            script = json.loads(response_text)
            
            # バリデーション
            if "title" not in script or "segments" not in script:
                raise ValueError("Invalid script format: missing 'title' or 'segments'")
            
            if len(script["segments"]) < 3:
                raise ValueError("Script too short: needs at least 3 segments")
            
            print(f"✓ Script generated successfully: {len(script['segments'])} segments")
            return script
            
        except json.JSONDecodeError as e:
            print(f"Error: Failed to parse JSON response from Gemini API")
            print(f"Response text: {response_text[:200]}...")
            raise
        except Exception as e:
            print(f"Error generating script: {e}")
            raise

if __name__ == "__main__":
    # Test execution
    engine = ScriptEngine()
    test_topic = "Habit Stats"
    print("Generating test script...")
    script = engine.generate_script(test_topic)
    print(json.dumps(script, indent=2, ensure_ascii=False))
