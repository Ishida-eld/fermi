import requests
import json
import os
import time

class VoicevoxAdapter:
    def __init__(self, base_url=None):
        # Use env var if not provided, default to localhost
        self.base_url = base_url or os.getenv("VOICEVOX_BASE_URL", "http://127.0.0.1:50021")
        # Default Speaker Mappings
        self.speakers = {
            "Cameron": 2,    # Shikoku Metan
            "Takeru": 3,  # Zundamon
            "Display": 2 # Narrator fallback
        }
        
        # Load Config Override
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    for char in config.get("characters", []):
                        internal_id = char.get("internal_id")
                        voice_id = char.get("voice_id")
                        
                        if internal_id and voice_id is not None:
                             # Map internal_id to voice_id
                             self.speakers[internal_id] = int(voice_id)
                             print(f"[VoicevoxAdapter] Mapped internal_id '{internal_id}' -> voice_id={voice_id}")
        except Exception as e:
            print(f"Warning: Failed to load voice config: {e}")
    
    def _reload_config(self):
        """Reload config.json to pick up voice_id changes."""
        try:
            if os.path.exists("config.json"):
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
                    for char in config.get("characters", []):
                        internal_id = char.get("internal_id")
                        voice_id = char.get("voice_id")
                        
                        if internal_id and voice_id is not None:
                            # Map internal_id to voice_id
                            self.speakers[internal_id] = int(voice_id)
        except Exception as e:
            print(f"Warning: Failed to reload voice config: {e}")

    def generate_audio(self, text, filename, speaker_name="Cameron", speaker_id=None):
        # Reload config to pick up voice_id changes
        self._reload_config()
        
        # Priority: Explicit speaker_id > Name Mapping > Default
        if speaker_id is not None:
             final_speaker_id = int(speaker_id)
        else:
             final_speaker_id = self.speakers.get(speaker_name, 2)

        print(f"[VoicevoxAdapter] Generating audio for '{speaker_name}' using speaker_id={final_speaker_id}")
        
        # 1. Query Creation (Audio Synthesis Query)
        try:
            query_payload = {"text": text, "speaker": final_speaker_id}
            response = requests.post(f"{self.base_url}/audio_query", params=query_payload)
            response.raise_for_status()
            query_data = response.json()
            
            # Speed adjustment (Fermi is fast)
            query_data["speedScale"] = 1.2 
            
            # 2. Synthesis (Generate Wave)
            synth_payload = {"speaker": final_speaker_id}
            audio_response = requests.post(
                f"{self.base_url}/synthesis",
                headers={"Content-Type": "application/json"},
                params=synth_payload,
                data=json.dumps(query_data)
            )
            audio_response.raise_for_status()

            with open(filename, "wb") as f:
                f.write(audio_response.content)
            
            return True
            
        except Exception as e:
            print(f"VOICEVOX Error ({text}): {e}")
            return False

if __name__ == "__main__":
    # Test
    adapter = VoicevoxAdapter()
    os.makedirs("temp_test", exist_ok=True)
    adapter.generate_audio("これはテストです。フェルミ自動化、始動します。", "temp_test/test_rin.wav", "Cameron")
    adapter.generate_audio("マジっすか！すげー！", "temp_test/test_kenji.wav", "Takeru")
    print("Test audio generated in temp_test/")
