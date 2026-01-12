import React, { useState } from 'react';

interface Speaker {
  id: number;
  name: string;
}

interface ConfigPanelProps {
  config: any;
  onUpdate: (newConfig: any) => void;
}

export const ConfigPanel: React.FC<ConfigPanelProps> = ({ config, onUpdate }) => {
  const [localConfig, setLocalConfig] = useState(config);
  const [speakers, setSpeakers] = useState<Speaker[]>([]);

  // Sync with prop changes
  React.useEffect(() => {
    if (config) {
      setLocalConfig(config);
    }
  }, [config]);

  // Fetch speakers on mount
  React.useEffect(() => {
    fetch('http://localhost:8000/speakers')
      .then(res => res.json())
      .then(data => setSpeakers(data))
      .catch(err => console.error("Failed to fetch speakers", err));
  }, []);

  const handleCharChange = (index: number, key: string, value: any) => {
    const newChars = [...localConfig.characters];
    newChars[index] = { ...newChars[index], [key]: value };
    const newConfig = { ...localConfig, characters: newChars };
    setLocalConfig(newConfig);
  };

  const handleImageUpload = async (index: number, file: File) => {
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch('http://localhost:8000/upload/image', {
        method: 'POST',
        body: formData
      });
      const data = await res.json();
      handleCharChange(index, 'image_path', data.path);
      alert("画像をアップロードしました！");
    } catch (e) {
      console.error("Upload failed", e);
      alert("アップロードに失敗しました");
    }
  };

  const handleSave = () => {
    onUpdate(localConfig);
    alert("設定を保存しました！");
  };

  // Early return if config not loaded
  if (!localConfig || !localConfig.characters) {
    return <div className="glass-card">Loading configuration...</div>;
  }

  return (
    <div className="glass-card">
      <h2>⚙️ 設定 (Configuration)</h2>

      <div style={{ textAlign: 'right', marginBottom: '15px' }}>
        <button onClick={handleSave} style={{ background: '#10b981', padding: '8px 20px' }}>
          保存する
        </button>
      </div>

      <div className="grid-cols-2">
        {/* Character Settings */}
        <div>
          <h3>キャラクター設定</h3>
          {localConfig.characters.map((char: any, index: number) => (
            <div key={index} className="char-editor" style={{ flexDirection: 'column', alignItems: 'flex-start' }}>
              <div style={{ display: 'flex', gap: '10px', alignItems: 'center', width: '100%', marginBottom: '10px' }}>
                <img src={`http://localhost:8000/${char.image_path}`}
                  className="char-avatar"
                  alt={char.name}
                  style={{ width: '60px', height: '60px', borderRadius: '50%', objectFit: 'cover' }}
                />
                <div style={{ flex: 1 }}>
                  <label style={{ fontSize: '0.9em', color: '#888' }}>役割名</label>
                  <input
                    type="text"
                    value={char.name}
                    onChange={(e) => handleCharChange(index, 'name', e.target.value)}
                    style={{ width: '100%', background: 'rgba(0,0,0,0.3)', color: 'white', border: '1px solid #444', borderRadius: '4px', padding: '4px' }}
                  />
                </div>
                <div style={{ flex: 1 }}>
                  <label style={{ fontSize: '0.9em', color: '#888' }}>内部ID: {char.internal_id}</label>
                </div>
              </div>

              {/* Voice Model Selector */}
              <div style={{ width: '100%', marginBottom: '10px' }}>
                <label style={{ fontSize: '0.9em', color: '#888' }}>音声モデル</label>
                <select
                  value={char.voice_id}
                  onChange={(e) => handleCharChange(index, 'voice_id', parseInt(e.target.value))}
                  style={{ width: '100%', background: 'rgba(0,0,0,0.3)', color: 'white', border: '1px solid #444', borderRadius: '4px', padding: '4px' }}
                >
                  {speakers.length > 0 ? speakers.map(s => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  )) : <option value={char.voice_id || 2}>Loading...</option>}
                </select>
              </div>

              {/* Image Upload */}
              <div style={{ width: '100%' }}>
                <label style={{ fontSize: '0.9em', color: '#888' }}>画像変更</label>
                <input
                  type="file"
                  accept="image/*"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) handleImageUpload(index, file);
                  }}
                  style={{ width: '100%', fontSize: '0.8em', color: '#ccc' }}
                />
              </div>
            </div>
          ))}
        </div>

        {/* Style Settings */}
        <div>
          <h3>スタイル設定</h3>
          <label>背景テーマ</label>
          <select
            value={localConfig.background_style}
            onChange={(e) => setLocalConfig({ ...localConfig, background_style: e.target.value })}
          >
            <option value="simple_blue">淡青</option>
            <option value="simple_pink">淡ピンク</option>
            <option value="blackboard">黒板</option>
          </select>
        </div>
      </div>
    </div>
  );
};
