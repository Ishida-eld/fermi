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
【重要】以下の要件を必ず守ってください：

1. 文字数: 3000文字程度（2800〜3500文字）
   - 短すぎる台本は不合格です
   - 各セリフは長めの解説を含めてください
   
2. セグメント数: 25〜35個
   - 冒頭の章タイトル: 1個
   - 本編の会話: 23〜33個
   - 結論タイトル: 1個
   
3. 形式: CameronとTakeruの対話形式
   
4. 構成: 【黄金の対話パターン】
   - 導入(Hook): Takeruがトピックに対する「素朴な疑問」や「ネガティブな反応」を示す。
   - 共感(Empathy): Cameronがそれを否定せず、「気持ちはわかる」「普通はそう思うよね」と一度**全肯定**する（心理的安全性の確保）。
   - 転換(Re-framing): Cameronが「しかし、実は〜という視点がある」「もし〜だとしたら？」と、新しい視座や意外な事実を提示して興味を惹く。
   - 解決(Solution): 納得したTakeruと共に、具体的な結論へ向かう。

5. 必須テクニック（トピック不問）
   - ★抽象的な表現の禁止: 「すごい」「やばい」ではなく、そのトピック特有の具体的な単語（固有名詞、数値、専門用語）を使うこと。
   - ★共感の徹底: いかなるトピック（歴史、科学、ニュース等）であっても、Cameronは必ずTakeruの感情（驚き、退屈、疑い）に寄り添ってから解説を始めること。

【キャラクター設定：役割の固定】
- Cameron（ガイド役）：
   - 性格: 知的で落ち着いた女性だが、完璧ではない。「私も昔は勘違いしていた」等の自己開示を交え、上から目線を回避する。
   - 役割: Takeruを否定せず、隣に並んで同じ方向を見ながら、新しい景色（知識）を指差すように導く。
- Takeru（プロキシ役）：
   - 性格: 元気で素直な男性。トピックに対して視聴者が抱くであろう「率直な反応（へぇ〜！、難しそう、本当？）」を代弁する。
   - 役割: ただの聞き役ではなく、適度な疑いや反論を挟むことで、解説の深掘りを誘発する。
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
- 合計文字数が3000文字程度になるようにしてください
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
