import React, { useState } from 'react';

interface JobPanelProps {
    onGenerate: (payload: any) => void;
    jobs: any[];
}

export const JobPanel: React.FC<JobPanelProps> = ({ onGenerate, jobs }) => {
    const [mode, setMode] = useState<'auto' | 'script'>('auto');
    const [topic, setTopic] = useState("");
    const [scriptText, setScriptText] = useState("");
    const [targetChars, setTargetChars] = useState(3000);

    const handleSubmit = () => {
        if (mode === 'auto' && !topic.trim()) return;
        if (mode === 'script' && !scriptText.trim()) return;

        const payload = {
            mode: mode,
            topic: topic,
            script_text: scriptText,
            target_chars: targetChars
        };

        onGenerate(payload);

        // Clear inputs
        if (mode === 'auto') setTopic("");
    };

    const getStatusClass = (status: string) => {
        switch (status) {
            case 'running': return 'status-running';
            case 'completed': return 'status-completed';
            case 'error': return 'status-error';
            default: return 'status-pending';
        }
    };

    return (
        <div className="glass-card">
            <h2>🚀 動画生成を実行</h2>

            <div style={{ marginBottom: '20px' }}>
                <div style={{ display: 'flex', gap: '10px', marginBottom: '10px' }}>
                    <button
                        onClick={() => setMode('auto')}
                        style={{ background: mode === 'auto' ? '#646cff' : 'rgba(255,255,255,0.1)', flex: 1 }}
                    >
                        🤖 トピックから自動生成
                    </button>
                    <button
                        onClick={() => setMode('script')}
                        style={{ background: mode === 'script' ? '#646cff' : 'rgba(255,255,255,0.1)', flex: 1 }}
                    >
                        📝 台本を直接入力
                    </button>
                </div>

                {mode === 'auto' ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        <div style={{ display: 'flex', gap: '10px' }}>
                            <input
                                type="text"
                                placeholder="トピックまたはURLを入力 (例: 量子コンピュータの仕組み)"
                                value={topic}
                                onChange={(e) => setTopic(e.target.value)}
                                style={{ flex: 1 }}
                            />
                            <button onClick={handleSubmit} disabled={!topic}>生成開始</button>
                        </div>
                        {/* Target Character Count Selector */}
                        <div style={{ background: 'rgba(0,0,0,0.2)', padding: '10px', borderRadius: '8px' }}>
                            <label style={{ fontSize: '0.9em', color: '#ccc', display: 'flex', justifyContent: 'space-between' }}>
                                <span>目標文字数 (Target Characters)</span>
                                <span>{targetChars}文字</span>
                            </label>
                            <input
                                type="range"
                                min="1000"
                                max="10000"
                                step="500"
                                value={targetChars}
                                onChange={(e) => setTargetChars(parseInt(e.target.value))}
                                style={{ width: '100%', marginTop: '5px' }}
                            />
                            <div style={{ fontSize: '0.8em', color: '#888', textAlign: 'right' }}>
                                推定時間: 約{Math.round(targetChars / 400)}分
                            </div>
                        </div>
                    </div>
                ) : (
                    <div>
                        <textarea
                            placeholder="完成された台本を入力してください...&#10;形式: キャラクタ名, セリフ&#10;例:&#10;Cameron, こんにちは&#10;Takeru, 今日はいい天気ですね&#10;(※タイトル行は必須ではありません。なくても動きます)"
                            value={scriptText}
                            onChange={(e) => setScriptText(e.target.value)}
                            style={{ width: '100%', height: '150px', background: 'rgba(0,0,0,0.3)', color: 'white', border: '1px solid #444', borderRadius: '8px', padding: '10px', fontFamily: 'monospace' }}
                        />
                        <div style={{ textAlign: 'right', marginTop: '10px' }}>
                            <button onClick={handleSubmit} disabled={!scriptText.trim()}>生成開始 (台本使用)</button>
                        </div>
                    </div>
                )}
            </div>

            <h3>実行履歴</h3>
            <div style={{ maxHeight: '300px', overflowY: 'auto' }}>
                {jobs.length === 0 && <p style={{ color: '#666' }}>履歴はありません。</p>}
                {jobs.slice().reverse().map((job, i) => (
                    <div key={i} style={{ background: 'rgba(0,0,0,0.2)', padding: '10px', marginBottom: '10px', borderRadius: '8px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '5px' }}>
                            <strong>{job.mode === 'script' ? '📝 (台本入力)' : job.topic}</strong>
                            <span className={`status-badge ${getStatusClass(job.status)}`}>
                                {job.status === 'pending' && '待機中'}
                                {job.status === 'running' && '生成中...'}
                                {job.status === 'completed' && '完了'}
                                {job.status === 'error' && 'エラー'}
                            </span>
                        </div>
                        <div style={{ fontSize: '0.8em', color: '#888' }}>
                            {job.created_at}
                        </div>
                        {job.output_file && (
                            <div style={{ marginTop: '5px', color: '#00d4ff' }}>
                                ✅ 完了: <a href={`http://localhost:8000/files/${job.output_file}`} target="_blank" style={{ color: '#00d4ff', textDecoration: 'underline', fontWeight: 'bold' }}>
                                    {job.output_file} (クリックして保存)
                                </a>
                            </div>
                        )}
                        {/* Simple log viewer */}
                        {job.status === 'running' && (
                            <div style={{ fontSize: '0.7em', fontFamily: 'monospace', color: '#aaa', marginTop: '5px', maxHeight: '50px', overflow: 'hidden' }}>
                                {job.log && job.log.slice(-1)[0]}
                            </div>
                        )}
                    </div>
                ))}
            </div>
        </div>
    );
};
