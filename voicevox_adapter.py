import requests
import json
import os
import time

class VoicevoxAdapter:
    def __init__(self, base_url="http://127.0.0.1:50021"):
        self.base_url = base_url
        # Speaker Mappings (Standard IDs)
        # 2: Shikoku Metan (Normal) -> Teacher/Rin Role (Intelligent)
        # 3: Zundamon (Normal) -> Student/Kenji Role (Naive)
        self.speakers = {
            "Cameron": 2,    # Shikoku Metan
            "Takeru": 3,  # Zundamon
            "Display": 2 # Narrator fallback
        }

    def generate_audio(self, text, filename, speaker_name="Cameron"):
        speaker_id = self.speakers.get(speaker_name, 2)
        
        # 1. Query Creation (Audio Synthesis Query)
        try:
            query_payload = {"text": text, "speaker": speaker_id}
            response = requests.post(f"{self.base_url}/audio_query", params=query_payload)
            response.raise_for_status()
            query_data = response.json()
            
            # Speed adjustment (Fermi is fast)
            query_data["speedScale"] = 1.2 
            
            # 2. Synthesis (Generate Wave)
            synth_payload = {"speaker": speaker_id}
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
