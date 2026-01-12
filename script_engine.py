import json
import os
import google.generativeai as genai
import time

class ScriptEngine:
    def __init__(self):
        # Gemini API設定
        api_key = os.getenv("GEMINI_API_KEY")
        self.gemini_enabled = bool(api_key)
        if self.gemini_enabled:
            genai.configure(api_key=api_key)
            # Switch to reliable high-performance model (User Request: 2.5 Pro)
            self.model = genai.GenerativeModel('gemini-2.5-pro')
        else:
            # Do NOT raise here: allow the service to run in degraded/offline mode
            # and fall back to placeholder/local generation where possible.
            print("[ScriptEngine] Warning: GEMINI_API_KEY not set. Running in offline/placeholder mode.", flush=True)
            self.model = None

    def generate_script(self, source_text, target_chars=3500):
        """
        Iteratively generate script to ensure length.
        target_chars: Total target characters for the script.
        """
        print(f"Generating script for topic: '{source_text[:50]}...' (Target: {target_chars} chars)", flush=True)
        
        # Load Character Config
        chars_config = {
            "cameron": {
                "name": "Cameron",
                "role": "毒舌だが愛のある教師役。知識豊富で論理的。",
                "tone": "「〜なのよ」「〜だわ」「〜かしら」「聞きなさいアンタ」など、強気な女性口調。",
                "personality": "Takeruの甘えや怠慢をビシッと指摘するが、最後は具体的な解決策で救う。姉御肌。",
                "first_person": "私"
            },
            "takeru": {
                "name": "Takeru",
                "role": "視聴者代表。少し怠け者で、楽をしたい一般人。",
                "tone": "「〜っすね」「マジすか」「えー、めんどくさいなあ」「〜なんすか？」など、若者言葉やフランクな敬語。",
                "personality": "素朴な疑問を持つ。難しい話は苦手。常識にとらわれている。",
                "first_person": "俺、僕"
            }
        }
        
        try:
             if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    for char in config.get("characters", []):
                        internal_id = char.get("internal_id")
                        if internal_id in chars_config:
                            # Update only if fields exist and are not empty
                            if char.get("name"): chars_config[internal_id]["name"] = char.get("name")
                            if char.get("role"): chars_config[internal_id]["role"] = char.get("role")
                            if char.get("tone"): chars_config[internal_id]["tone"] = char.get("tone")
                            if char.get("personality"): chars_config[internal_id]["personality"] = char.get("personality")
                            if char.get("first_person"): chars_config[internal_id]["first_person"] = char.get("first_person")
        except Exception as e:
            print(f"Failed to load custom character config: {e}")

        cameron = chars_config["cameron"]
        takeru = chars_config["takeru"]
        
        cameron_name = cameron["name"]
        takeru_name = takeru["name"]
            
        print(f"Using characters: {cameron_name}, {takeru_name}")
        
        try:
            # Determine logic based on length
            if target_chars <= 1000:
                print("Target is Short/Test. Generating 1 Chapter.")
                num_chapters_req = 1
            elif target_chars <= 2500:
                num_chapters_req = 2
            else:
                num_chapters_req = 3

            # 1. Generate Outline
            print("Step 1: Generating Outline...")
            outline = self._generate_outline(source_text, num_chapters_req)
            title = outline.get("title", "Untitled")
            chapters = outline.get("chapters", [])
            print(f"Title: {title}")
            print(f"Chapters: {len(chapters)}")
            
            # Calculate target per chapter
            num_chapters = len(chapters) if len(chapters) > 0 else num_chapters_req
            # Remove minimum floor of 500, use dynamic math
            chars_per_chapter = target_chars // num_chapters
            
            # 2. Generate Segments for each Chapter
            all_segments = []
            
            for i, chapter in enumerate(chapters):
                print(f"Step 2.{i+1}: Generating content for '{chapter}' (Target: {chars_per_chapter} chars)...")
                chapter_segments = self._generate_chapter_content(title, chapter, i, len(chapters), chars_per_chapter, target_chars, cameron, takeru)
                all_segments.extend(chapter_segments)
                time.sleep(1) # Avoid rate limits
            
            return {
                "title": title,
                "segments": all_segments
            }
            
        except Exception as e:
            print(f"Error generating script: {e}")
            raise

    def _generate_outline(self, topic, num_chapters=3):
        # If Gemini is not available, provide a deterministic simple outline fallback
        if not getattr(self, "gemini_enabled", False):
            title = topic.replace(" ", "_")[:40]
            chapters = [f"導入 - {topic}"]
            if num_chapters > 1:
                chapters.append(f"解決 - {topic}")
            if num_chapters > 2:
                chapters.append(f"行動プラン - {topic}")
            return {"title": title, "chapters": chapters}

        # (Original prompt generation when Gemini is available)
        prompt = f"""
You are an expert video structure architect for a popular educational channel (1M+ subs).
Create a structured outline for a video about: {topic}.

Target Audience: People who want to improve their lives but are lazy or stuck.
Goal: To provide shocking insights and actionable solutions.

Requirements:
1. Title: Catchy, short, English filename friendly (e.g. Stop_Procrastinating_Now).
2. Chapters: Exactly {num_chapters} chapter(s) IN JAPANESE.
   - Chapter 1: [Hook & Problem] Analyze the viewer's pain point and deny common beliefs.
   {'- Chapter 2: [Solution & Logic] Explain the mechanism/solution.' if num_chapters > 1 else ''}
   {'- Chapter 3: [Action Plan] The most important part. What to do starting/tomorrow.' if num_chapters > 2 else ''}

  "chapters": ["Chapter 1 Title"{', "Chapter 2 Title"' if num_chapters > 1 else ''}{', "Chapter 3 Title"' if num_chapters > 2 else ''}]
  "chapters": ["Chapter 1 Title"{', "Chapter 2 Title"' if num_chapters > 1 else ''}{', "Chapter 3 Title"' if num_chapters > 2 else ''}]
}}
"""
        print(f"Requesting outline from Gemini (Timeout: 120s)...", flush=True)
        response = self.model.generate_content(prompt, request_options={"timeout": 120})
        print(f"[DEBUG] Outline Response: {response.text[:200]}...", flush=True)
        return self._parse_json_response(response.text)

    def _generate_chapter_content(self, title, chapter_title, chapter_index, total_chapters, target_chars, total_target_chars, cameron_data, takeru_data):
        """
        チャプターごとの詳細な台本を生成（キャラクター性強化版）
        """
        
        cameron_name = cameron_data["name"]
        takeru_name = takeru_data["name"]
        
        # フェルミ流キャラクター定義
        personas = f"""
【キャラクター設定】
1. {cameron_name}
   - 役割: {cameron_data["role"]}
   - 口調: {cameron_data["tone"]}
   - 性格: {cameron_data["personality"]}
   - 一人称: {cameron_data["first_person"]}

2. {takeru_name}
   - 役割: {takeru_data["role"]}
   - 口調: {takeru_data["tone"]}
   - 性格: {takeru_data["personality"]}
   - 一人称: {takeru_data["first_person"]}

3. Display
   - 役割: 画面上のスライドタイトルや要約を表示する。
"""

        # フェルミ流構成ルール
        structure_rules = f"""
【構成ルール: フェルミ流メソッド】
この動画は「面白い漫画動画」です。以下の流れを意識してください：
1. Shocking Hook (導入): 「常識の否定」や「衝撃の事実」から入る。
2. Empathy (共感): {takeru_name}の「あるある」な悩みや、視聴者が抱える痛みを代弁する。
3. Solution (解決): {cameron_name}が「具体的なアクション」や「新しい視点」を提示する。抽象論は禁止。
4. Metaphor (比喩): 難しい概念は「身近な例え話」で説明する。（例：投資→農作物を育てること）

【禁止事項】
- 教科書のような退屈な説明口調。
- 「〜です、〜ます」の単調な繰り返し。
- 専門用語の多用（中学生でもわかるように噛み砕く）。
- セリフの中で相手の名前（「{cameron_name}」「{takeru_name}」等）を呼ぶことは**絶対に禁止**。
- 「あなた」「君」「先生」「お前」などの二人称を使うか、名前を呼ばずに会話を成立させること（キャラ変えに対応するため）。
"""



        prompt = f"""
You are an expert scriptwriter for a popular edutainment channel.
Title: {title}
Chapter: {chapter_title} ({chapter_index + 1}/{total_chapters})
Target Length: {target_chars} chars (approx)

{personas}

{structure_rules}

【IMPORTANT CONSTRAINTS】
1. **NO REPETITION**: Do not repeat the same introductions or definitions. This is Part {chapter_index + 1} of the video. Assume the viewer knows the context.
2. **PROGRESSION**: Move the topic forward immediately.
3. **LENGTH**: Aim for approximately {target_chars} characters for this chapter.
4. **FORMAT**:
   - Use "background_theme" to specify the visual setting (e.g. "Office", "Cafe", "Park", "Cyber", "Living").
   - Segments must be a list of {{ "speaker": "...", "line": "..." }}.

Output JSON ONLY:
{{
  "background_theme": "Cyber",
  "segments": [
    {{ "speaker": "{cameron_name}", "line": "..." }},
    {{ "speaker": "{takeru_name}", "line": "..." }}
  ]
}}
"""

        try:
            # Fallback when Gemini not available
            if not getattr(self, "gemini_enabled", False) or not self.model:
                # Create a simple two-line segment: cameron explains, takeru reacts
                cam_line = f"{cameron_name}: {chapter_title} の解説を短く示す。"
                tak_line = f"{takeru_name}: えー、なるほどね。具体的には？"
                return [
                    {"speaker": cameron_name, "line": cam_line, "background_theme": "Cyber"},
                    {"speaker": takeru_name, "line": tak_line, "background_theme": "Cyber"}
                ]




            print(f"Requesting chapter content from Gemini (Timeout: 120s)...", flush=True)
            response = self.model.generate_content(prompt, request_options={"timeout": 120})
            print(f"[DEBUG] Chapter Response: {response.text[:200]}...", flush=True)
            segments_data = self._parse_json_response(response.text)
            
            chapter_segments = []
            bg_theme = None
            
            # Extract segments and theme
            if isinstance(segments_data, dict):
                bg_theme = segments_data.get("background_theme")
                chapter_segments = segments_data.get("segments", [])
            elif isinstance(segments_data, list):
                chapter_segments = segments_data
            
            # Validation
            if not isinstance(chapter_segments, list):
                print("Warning: Chapter response was not a list, wrapping.")
                chapter_segments = []
                
            # Inject background theme into each segment
            if bg_theme:
                for seg in chapter_segments:
                    seg["background_theme"] = bg_theme
                
            return chapter_segments
        except Exception as e:
            print(f"Error generating chapter content: {e}")
            return []

    def _parse_json_response(self, text):
        try:
            cleaned = text.strip()
            if "```json" in cleaned:
                cleaned = cleaned.split("```json")[1].split("```")[0].strip()
            elif "```" in cleaned:
                cleaned = cleaned.split("```")[1].split("```")[0].strip()
            return json.loads(cleaned)
        except Exception as e:
            print(f"JSON Parse Error: {e}", flush=True)
            print(f"Text(Full): {text}", flush=True)
            return {}

if __name__ == "__main__":
    engine = ScriptEngine()
    script = engine.generate_script("Quantum Computers")
    print(json.dumps(script, indent=2, ensure_ascii=False))
