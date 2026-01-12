import os
import json
from google.cloud import texttospeech

class TTSAdapter:
    """
    Text-to-Speech adapter that supports multiple TTS engines:
    - VOICEVOX (local server)
    - Google Cloud Text-to-Speech
    - OpenAI TTS (future)
    
    Usage:
        tts = TTSAdapter()
        tts.generate_audio("こんにちは", "output.wav", "Cameron")
    """
    
    def __init__(self):
        self.tts_type = os.getenv("TTS_TYPE", "voicevox")
        print(f"[TTSAdapter] Initializing with TTS_TYPE={self.tts_type}")
        
        if self.tts_type == "voicevox":
            from voicevox_adapter import VoicevoxAdapter
            self.voicevox = VoicevoxAdapter()
            
        elif self.tts_type == "google":
            self.client = texttospeech.TextToSpeechClient()
            
            # キャラクターごとの声設定
            self.voice_config = {
                "Cameron": {
                    "language_code": "ja-JP",
                    "name": "ja-JP-Neural2-B",  # 女性の声（明るい）
                    "ssml_gender": texttospeech.SsmlVoiceGender.FEMALE,
                    "pitch": 2.0,  # 少し高め
                    "speaking_rate": 1.2  # Fermiスタイルで速め
                },
                "Takeru": {
                    "language_code": "ja-JP",
                    "name": "ja-JP-Neural2-C",  # 男性の声（若い）
                    "ssml_gender": texttospeech.SsmlVoiceGender.MALE,
                    "pitch": 0.0,  # 標準
                    "speaking_rate": 1.2  # Fermiスタイルで速め
                },
                "Display": {
                    "language_code": "ja-JP",
                    "name": "ja-JP-Neural2-B",  # ナレーター（女性）
                    "ssml_gender": texttospeech.SsmlVoiceGender.FEMALE,
                    "pitch": 0.0,
                    "speaking_rate": 1.1
                }
            }
            
        elif self.tts_type == "openai":
            # Future: OpenAI TTS integration
            raise NotImplementedError("OpenAI TTS is not yet implemented")
            
        else:
            raise ValueError(f"Unknown TTS_TYPE: {self.tts_type}")
    
    def generate_audio(self, text, filename, speaker_name="Cameron", speaker_id=None):
        """
        Generate audio from text and save to file.
        
        Args:
            text (str): Text to convert to speech
            filename (str): Output WAV file path
            speaker_name (str): Speaker name (Cameron, Takeru, Display)
            speaker_id (int, optional): Explicit Voice ID to use (overrides name mapping)
            
        Returns:
            bool: True if successful, False otherwise
        """
        if self.tts_type == "voicevox":
            return self.voicevox.generate_audio(text, filename, speaker_name, speaker_id)
            
        elif self.tts_type == "google":
            return self._generate_google_tts(text, filename, speaker_name)
            
        return False
    
    def _generate_google_tts(self, text, filename, speaker_name):
        """Generate audio using Google Cloud Text-to-Speech."""
        try:
            # 音声設定を取得（デフォルトはCameron）
            voice_cfg = self.voice_config.get(speaker_name, self.voice_config["Cameron"])
            
            # リクエスト作成
            synthesis_input = texttospeech.SynthesisInput(text=text)
            
            voice = texttospeech.VoiceSelectionParams(
                language_code=voice_cfg["language_code"],
                name=voice_cfg["name"],
                ssml_gender=voice_cfg["ssml_gender"]
            )
            
            audio_config = texttospeech.AudioConfig(
                audio_encoding=texttospeech.AudioEncoding.LINEAR16,
                speaking_rate=voice_cfg["speaking_rate"],
                pitch=voice_cfg["pitch"]
            )
            
            # 音声生成
            print(f"[GoogleTTS] Generating audio for: {text[:50]}... (speaker: {speaker_name})")
            response = self.client.synthesize_speech(
                input=synthesis_input,
                voice=voice,
                audio_config=audio_config
            )
            
            # WAVファイルとして保存
            with open(filename, "wb") as f:
                f.write(response.audio_content)
            
            print(f"[GoogleTTS] ✅ Audio saved to: {filename}")
            return True
            
        except Exception as e:
            print(f"[GoogleTTS] ❌ Error generating audio for '{text[:50]}...': {e}")
            return False


if __name__ == "__main__":
    # テスト
    import sys
    
    print("=== TTS Adapter Test ===")
    print(f"TTS_TYPE: {os.getenv('TTS_TYPE', 'voicevox')}")
    
    os.makedirs("test_tts", exist_ok=True)
    
    tts = TTSAdapter()
    
    # テスト1: Cameron
    print("\n[Test 1] Cameron")
    success1 = tts.generate_audio(
        "こんにちは！私はキャメロンです。フェルミ漫画大学へようこそ！",
        "test_tts/test_cameron.wav",
        "Cameron"
    )
    print(f"Result: {'✅ Success' if success1 else '❌ Failed'}")
    
    # テスト2: Takeru
    print("\n[Test 2] Takeru")
    success2 = tts.generate_audio(
        "やあ！僕はタケルだよ。一緒に学んでいこう！",
        "test_tts/test_takeru.wav",
        "Takeru"
    )
    print(f"Result: {'✅ Success' if success2 else '❌ Failed'}")
    
    print("\n=== Test Complete ===")
    print(f"Audio files saved in: test_tts/")
    
    if success1 and success2:
        print("✅ All tests passed!")
        sys.exit(0)
    else:
        print("❌ Some tests failed")
        sys.exit(1)
