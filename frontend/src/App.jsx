import { useState, useEffect } from 'react';
import './App.css';

const API_URL = import.meta.env.VITE_API_URL || '';

function App() {
  const [jobs, setJobs] = useState([]);
  const [topic, setTopic] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Settings State (Inline Accordion)
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [uploadStatus, setUploadStatus] = useState({});

  // New State for Manual Script
  const [mode, setMode] = useState('auto'); // 'auto' or 'manual'
  const [scriptContent, setScriptContent] = useState('');
  const [targetChars, setTargetChars] = useState(3000); // Default standard length

  // Review Mode State
  const [reviewJob, setReviewJob] = useState(null);
  const [segments, setSegments] = useState([]);
  const [regenModalOpen, setRegenModalOpen] = useState(false);
  const [selectedSegment, setSelectedSegment] = useState(null);
  const [regenPrompt, setRegenPrompt] = useState("");
  const [regenText, setRegenText] = useState("");
  const [regenLoading, setRegenLoading] = useState(false);

  // Character Settings State
  const [charSettings, setCharSettings] = useState({});

  // Preset State
  const [presets, setPresets] = useState([]);
  // Preset Manager State
  const [openManagerCharId, setOpenManagerCharId] = useState(null);
  const [managerNewName, setManagerNewName] = useState("");
  const [bgmVolume, setBgmVolume] = useState(15); // BGM volume 1-100%

  // Backgrounds State
  const [hasCustomBg, setHasCustomBg] = useState(false);
  const [bgTimestamp, setBgTimestamp] = useState(0); // For cache busting

  // Speaker Configuration State (for Manual Script - Dynamic N speakers)
  const [detectedSpeakers, setDetectedSpeakers] = useState([]);
  const [speakerConfigs, setSpeakerConfigs] = useState({}); // {"進行": {voice_id: 2, image_path: "..."}, ...}
  useEffect(() => {
    fetchPresets();
    checkBackgroundStatus();
    fetchJobs();
  }, []);

  // Parse speakers from script content and initialize configs
  useEffect(() => {
    if (mode === 'manual' && scriptContent) {
      // Parse speaker names from script
      const lines = scriptContent.split('\n');
      const speakers = new Set();

      lines.forEach(line => {
        const trimmed = line.trim();
        if (!trimmed) return;

        // Replace various separators with comma
        let normalized = trimmed
          .replace(/、/g, ',')
          .replace(/：/g, ',')
          .replace(/:/g, ',');

        if (normalized.includes(',')) {
          const speaker = normalized.split(',')[0].trim();
          if (speaker && speaker !== 'Display') {
            speakers.add(speaker);
          }
        }
      });

      const speakerList = Array.from(speakers);
      setDetectedSpeakers(speakerList);

      // Initialize configs with defaults for new speakers
      const newConfigs = { ...speakerConfigs };
      speakerList.forEach(sp => {
        if (!newConfigs[sp]) {
          newConfigs[sp] = {
            voice_id: 2, // Default voice
            image_path: null
          };
        }
      });
      setSpeakerConfigs(newConfigs);
    } else {
      setDetectedSpeakers([]);
      setSpeakerConfigs({});
    }
  }, [mode, scriptContent]);

  const checkBackgroundStatus = async () => {
    try {
      const res = await fetch(`${API_URL}/settings/background/status`);
      if (res.ok) {
        const data = await res.json();
        setHasCustomBg(data.exists);
        if (data.exists) setBgTimestamp(Date.now());
      }
    } catch (e) { console.error(e); }
  };

  const fetchJobs = async () => {
    try {
      const response = await fetch(`${API_URL}/jobs`);
      if (response.ok) {
        const data = await response.json();
        setJobs(data);
      }
    } catch (err) {
      console.error("Failed to fetch jobs", err);
    }
  };

  const saveCharacterInfo = async (charId, info) => {
    try {
      await fetch(`${API_URL}/settings/character/${charId}/info`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(info)
      });
    } catch (e) {
      console.error(e);
    }
  };

  const fetchPresets = async () => {
    try {
      const res = await fetch(`${API_URL}/settings/presets`);
      if (res.ok) setPresets(await res.json());
    } catch (e) {
      console.error("Failed to load presets", e);
    }
  };

  const handleSavePresetFromManager = async () => {
    if (!managerNewName.trim() || !openManagerCharId) return;
    const charData = charSettings[openManagerCharId];
    if (!charData) return;

    try {
      const res = await fetch(`${API_URL}/settings/presets`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: managerNewName,
          character_id: openManagerCharId,
          character_data: charData
        })
      });
      if (res.ok) {
        setManagerNewName("");
        // Refresh presets
        fetchPresets();
      } else {
        const err = await res.json();
        alert(`Failed to save: ${err.detail}`);
      }
    } catch (e) {
      alert("Error saving preset");
    }
  };

  const handleLoadPreset = (presetId, charId) => {
    const preset = presets.find(p => p.id === presetId);
    if (!preset) return;

    if (!confirm(`Apply preset "${preset.name}" to ${charId === 'cameron' ? 'Host' : 'Assistant'}? This will overwrite current settings.`)) return;

    const newCharData = { ...preset.character_data };
    setCharSettings(prev => ({
      ...prev,
      [charId]: newCharData
    }));
    saveCharacterInfo(charId, newCharData);
  };

  const handleDeletePreset = async (id) => {
    if (!confirm("Delete this preset?")) return;
    try {
      await fetch(`${API_URL}/settings/presets/${id}`, { method: 'DELETE' });
      fetchPresets();
    } catch (e) { console.error(e); }
  };

  const handleUploadBackground = async (file) => {
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch(`${API_URL}/settings/background`, {
        method: 'POST',
        body: formData
      });
      if (res.ok) {
        checkBackgroundStatus();
      } else {
        const err = await res.json();
        alert(err.detail);
      }
    } catch (e) {
      alert("Upload failed");
    }
  };

  const handleDeleteBackground = async () => {
    if (!confirm("Delete custom background and revert to AI default?")) return;
    await fetch(`${API_URL}/settings/background`, { method: 'DELETE' });
    setHasCustomBg(false);
  };

  // Helper to render Preset Selector
  const renderPresetSelector = (charId) => {
    const charPresets = presets.filter(p => p.character_id === charId);

    return (
      <div className="preset-selector" style={{ marginBottom: '1rem', display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
        <select
          onChange={(e) => {
            if (e.target.value) {
              handleLoadPreset(e.target.value, charId);
              e.target.value = ""; // Reset
            }
          }}
          style={{
            background: 'rgba(0,0,0,0.3)',
            border: '1px solid var(--glass-border)',
            color: 'white',
            padding: '0.4rem',
            borderRadius: '4px',
            fontSize: '0.8rem',
            flex: 1
          }}
        >
          <option value="">-- 設定の読み込み --</option>
          {charPresets.map(p => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>

        <button
          onClick={() => setOpenManagerCharId(charId)}
          title="Manage Presets"
          style={{
            background: 'rgba(255, 255, 255, 0.1)',
            border: '1px solid var(--glass-border)',
            color: 'white',
            padding: '0.4rem 0.6rem',
            borderRadius: '4px',
            cursor: 'pointer',
            fontSize: '0.9rem'
          }}
        >
          ⚙️
        </button>
      </div>
    );
  };

  useEffect(() => {
    fetch(`${API_URL}/settings/characters`)
      .then(res => res.json())
      .then(data => {
        const mapping = {};
        data.forEach(c => mapping[c.internal_id] = c);
        setCharSettings(prev => ({ ...prev, ...mapping }));
      })
      .catch(e => console.error("Settings load failed", e));
  }, []);

  // Handler for Character Input Changes (RESTORED)
  const handleCharChange = (charId, field, value) => {
    setCharSettings(prev => ({
      ...prev,
      [charId]: {
        ...prev[charId],
        [field]: value
      }
    }));
  };

  // Handler for Character Blur (Save) (RESTORED)
  const handleCharBlur = (charId) => {
    const info = charSettings[charId];
    if (info) {
      saveCharacterInfo(charId, info);
    }
  };

  const createJob = async (e) => {
    e.preventDefault();
    if (mode === 'auto' && !topic.trim()) return;
    if (mode === 'manual' && !scriptContent.trim()) return;

    setLoading(true);
    setError(null);

    try {
      let topicTitle = topic.trim();

      // Auto-generate topic from manual script if in manual mode
      if (mode === 'manual') {
        try {
          // Try to parse as JSON first to see if there's a title
          const parsed = JSON.parse(scriptContent);
          if (parsed.title) {
            topicTitle = parsed.title;
          } else {
            topicTitle = scriptContent.slice(0, 20).replace(/\n/g, ' ') + "...";
          }
        } catch (e) {
          // If not JSON, just take first 20 chars
          topicTitle = scriptContent.slice(0, 20).replace(/\n/g, ' ') + "...";
        }

        if (!topicTitle.trim()) {
          topicTitle = "Manual Script Job";
        }
      }

      const payload = mode === 'auto'
        ? { topic: topicTitle }
        : { topic: topicTitle, script_content: scriptContent.trim() };

      // Defaulting to "Review Mode" (stop_after_images: true)
      // If we want this configurable, we can add a checkbox, but per user request, default is Review.
      payload.stop_after_images = true;
      payload.target_chars = targetChars;
      payload.bgm_volume = bgmVolume; // BGM volume percentage
      payload.char_settings = charSettings; // Inject current UI settings statelessly

      // Add speaker configs for manual mode
      if (mode === 'manual' && Object.keys(speakerConfigs).length > 0) {
        payload.speaker_configs = speakerConfigs;
      }

      const response = await fetch(`${API_URL}/jobs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        const errorMsg = errorData.detail || errorData.message || `HTTP ${response.status}: ${response.statusText}`;
        console.error('Job creation failed:', errorMsg, 'Payload:', payload);
        throw new Error(errorMsg);
      }

      const newJob = await response.json();
      setJobs([newJob, ...jobs]);
      setTopic('');
      setScriptContent('');
      setTimeout(fetchJobs, 500);
    } catch (err) {
      console.error('Error creating job:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleFileUpload = async (type, id, file) => {
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    const key = type === 'bgm' ? 'bgm' : id;
    setUploadStatus(prev => ({ ...prev, [key]: 'uploading' }));
    try {
      let url = type === 'bgm' ? `${API_URL}/settings/bgm` : `${API_URL}/settings/character/${id}`;
      const response = await fetch(url, { method: 'POST', body: formData });
      if (!response.ok) throw new Error('Upload failed');
      setUploadStatus(prev => ({ ...prev, [key]: 'success' }));
      // Don't clear BGM status so volume slider stays visible
      if (type !== 'bgm') {
        setTimeout(() => setUploadStatus(prev => ({ ...prev, [key]: null })), 3000);
      }
    } catch (err) {
      setUploadStatus(prev => ({ ...prev, [key]: 'error' }));
    }
  };

  const handleSpeakerImageUpload = async (speaker, file) => {
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);

    const key = `speaker_${speaker}`;
    setUploadStatus(prev => ({ ...prev, [key]: 'uploading' }));

    try {
      const res = await fetch(`/api/upload_speaker_image`, {
        method: 'POST',
        body: formData
      });
      if (!res.ok) {
        const errText = await res.text();
        throw new Error(`Upload failed (${res.status} ${res.statusText}): ${errText}`);
      }
      const data = await res.json();

      setSpeakerConfigs(prev => ({
        ...prev,
        [speaker]: {
          ...prev[speaker],
          image_path: data.image_path
        }
      }));
      setUploadStatus(prev => ({ ...prev, [key]: 'success' }));
      setTimeout(() => setUploadStatus(prev => ({ ...prev, [key]: null })), 2000);
    } catch (e) {
      console.error(e);
      alert("Failed to upload image: " + e.message);
      setUploadStatus(prev => ({ ...prev, [key]: 'error' }));
    }
  };

  const handleResetCharacter = async (id) => {
    if (!confirm("Reset to default image?")) return;
    try {
      const res = await fetch(`${API_URL}/settings/character/${id}/reset`, { method: 'POST' });
      if (!res.ok) throw new Error("Reset failed");
      setUploadStatus(prev => ({ ...prev, [id]: 'reset' }));
      setTimeout(() => setUploadStatus(prev => ({ ...prev, [id]: null })), 1000);
    } catch (e) {
      alert("Reset failed: " + e.message);
    }
  };

  const handleDeleteJob = async (jobId) => {
    if (!confirm("Are you sure you want to delete this job history?")) return;

    // Optimistic UI Update: Remove immediately from list
    setJobs(prev => prev.filter(j => j.id !== jobId));
    if (reviewJob && reviewJob.id === jobId) {
      setReviewJob(null);
    }

    try {
      await fetch(`${API_URL}/jobs/${jobId}`, { method: 'DELETE' });
      // No need to fetchJobs() again if successful, as we already updated UI
      // But maybe fetch silently to sync?
      // fetchJobs(); 
    } catch (e) {
      alert("Failed to delete job on server");
      console.error(e);
      // Revert if failed (optional, but good practice)
      fetchJobs();
    }
  };

  // Review & Regeneration Logic
  const openReview = async (job) => {
    setReviewJob(job);
    try {
      const res = await fetch(`${API_URL}/jobs/${job.id}/segments`);
      if (!res.ok) throw new Error("Failed to load segments");
      const data = await res.json();
      // Show all segments that have generated images
      const visualSegments = data.filter(s => s.visual && s.visual.layout === 'INTEGRATED_SCENE');
      setSegments(visualSegments);
    } catch (e) {
      console.error(e);
      alert("Failed to load review data");
      setReviewJob(null);
    }
  };

  const openRegenModal = (segment) => {
    setSelectedSegment(segment);
    setRegenPrompt(segment.visual.scene_description || "");
    setRegenText(segment.audio?.text || segment.line || "");
    setRegenModalOpen(true);
  };

  const handleRegenerate = async () => {
    if (!selectedSegment) return;
    setRegenLoading(true);
    try {
      // Need full segments to find index
      const resFull = await fetch(`${API_URL}/jobs/${reviewJob.id}/segments`);
      const allSegments = await resFull.json();
      const originalIndex = allSegments.findIndex(s => s.segment_id === selectedSegment.segment_id);

      if (originalIndex === -1) throw new Error("Segment not found");

      const res = await fetch(`${API_URL}/jobs/${reviewJob.id}/regenerate/${originalIndex}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          prompt_override: regenPrompt,
          text_override: regenText
        })
      });

      if (!res.ok) throw new Error("Regeneration failed");
      const data = await res.json();
      const newUrl = `${API_URL}${data.image_url}?t=${Date.now()}`;

      setSegments(prev => prev.map(s => {
        if (s.segment_id === selectedSegment.segment_id) {
          return {
            ...s,
            audio: s.audio ? { ...s.audio, text: regenText } : undefined,
            line: regenText,
            visual: { ...s.visual, image_url: newUrl, scene_description: regenPrompt }
          };
        }
        return s;
      }));
      setRegenModalOpen(false);
    } catch (e) {
      alert("Error regenerating: " + e.message);
    } finally {
      setRegenLoading(false);
    }
  };

  const handleAssemble = async () => {
    if (!reviewJob) return;
    try {
      const res = await fetch(`${API_URL}/jobs/${reviewJob.id}/assemble`, { method: 'POST' });
      if (!res.ok) throw new Error("Failed to start assembly");
      setReviewJob(null);
      fetchJobs();
    } catch (e) {
      alert("Error starting assembly");
    }
  };

  const getStatusColor = (status) => {
    const colors = {
      queued: '#fbbf24',
      processing: '#8b5cf6',
      completed: '#10b981',
      failed: '#ef4444',
      waiting_review: '#f59e0b'
    };
    return colors[status] || '#6b7280';
  };

  // --- REVIEW VIEW ---
  // Add Polling for live updates if processing
  useEffect(() => {
    let interval;
    if (reviewJob && reviewJob.status === 'processing') {
      interval = setInterval(() => {
        // Refresh segments
        fetch(`${API_URL}/jobs/${reviewJob.id}/segments`)
          .then(res => res.json())
          .then(data => {
            const visualSegments = data.filter(s => s.visual && s.visual.layout === 'INTEGRATED_SCENE');
            setSegments(visualSegments);
          })
          .catch(e => console.error("Poll error", e));

        // Refresh Job Status to check if finished
        fetch(`${API_URL}/jobs/${reviewJob.id}`)
          .then(res => res.json())
          .then(updatedJob => {
            if (updatedJob.status !== reviewJob.status) {
              setReviewJob(updatedJob);
            }
          })
          .catch(e => console.error("Job Poll error", e));
      }, 3000);
    }
    return () => clearInterval(interval);
  }, [reviewJob]);

  const handleDownloadImages = async () => {
    if (!reviewJob) return;
    try {
      const res = await fetch(`${API_URL}/jobs/${reviewJob.id}/download_images`);
      if (!res.ok) throw new Error("Failed to zip images");
      const data = await res.json();
      window.open(`${API_URL}${data.download_url}`, '_blank');
    } catch (e) {
      alert("Error downloading images: " + e.message);
    }
  };

  const handleStop = async () => {
    if (!reviewJob) return;
    // Removed confirmation for immediate stopping power
    // if (!confirm("Are you sure you want to stop generation?")) return;

    // Optimistic UI update could go here, but let's wait for ack
    try {
      console.log("Sending stop request for", reviewJob.id);
      await fetch(`${API_URL}/jobs/${reviewJob.id}/cancel`, { method: 'POST' });
      alert("Stop signal sent. Terminating...");
      setReviewJob(null);
      fetchJobs();
    } catch (e) {
      console.error("Stop failed", e);
      alert("Failed to stop: " + e.message);
    }
  };

  if (reviewJob) {
    return (
      <div className="app review-mode">
        {/* ... header ... */}
        <header className="header compact" style={{ padding: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', maxWidth: '95%', margin: '0 auto', gap: '1rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
              <button onClick={() => setReviewJob(null)} className="refresh-btn">← Back</button>
              <h1 style={{ fontSize: '1.5rem', margin: 0 }}>
                {reviewJob.status === 'processing' ? 'Generating...' : 'Review'}: {reviewJob.topic}
              </h1>
            </div>
            {reviewJob.status === 'processing' ? (
              <button onClick={handleStop} style={{ background: 'var(--error)', color: 'white', border: 'none', padding: '0.5rem 1rem', borderRadius: '8px', cursor: 'pointer', fontWeight: 'bold' }}>
                🛑 Stop Generation
              </button>
            ) : (
              <button onClick={handleDownloadImages} style={{ background: 'var(--success)', color: 'white', border: 'none', padding: '0.5rem 1rem', borderRadius: '8px', cursor: 'pointer', fontWeight: 'bold' }}>
                📥 Download All Images (.zip)
              </button>
            )}
          </div>
        </header>

        <main className="container">
          {/* Progress Bar in Review Mode */}
          {reviewJob.status === 'processing' && (
            <div style={{ marginBottom: '2rem' }}>
              <div className="progress-container">
                <div className="progress-bar" style={{ width: `${reviewJob.progress || 5}%` }} />
              </div>
              <div className="progress-phase">{reviewJob.phase}</div>
            </div>
          )}

          <div className="review-grid">
            {segments.map((seg, idx) => (
              seg.visual && seg.visual.layout === 'INTEGRATED_SCENE' && (
                <div key={seg.segment_id || idx} className="review-card">
                  <div className="review-image-wrapper">
                    {seg.visual.generated_image_path ? (
                      <img src={`${API_URL}${seg.visual.image_url || '/placeholder_loading'}`}
                        onError={(e) => {
                          // If image not ready yet (404), show placeholder
                          e.target.style.display = 'none';
                          e.target.nextSibling.style.display = 'flex';
                        }}
                        alt="Scene"
                        style={{ display: seg.visual.image_url ? 'block' : 'none' }}
                      />
                    ) : null}

                    {/* Placeholder / Loading / Error State */}
                    <div className="placeholder" style={{ display: seg.visual.image_url ? 'none' : 'flex' }}>
                      {reviewJob.status === 'processing' ? (
                        <div style={{ textAlign: 'center' }}>
                          <span style={{ fontSize: '2rem' }}>⏳</span>
                          <div style={{ fontSize: '0.8rem', marginTop: '0.5rem' }}>Waiting...</div>
                        </div>
                      ) : (
                        <div style={{ textAlign: 'center', color: '#64748b' }}>
                          {reviewJob.status === 'completed' ? (
                            <>
                              <span style={{ fontSize: '1.5rem' }}>👻</span>
                              <div style={{ fontSize: '0.7rem', marginTop: '0.2rem' }}>File Lost</div>
                            </>
                          ) : "No Image"}
                        </div>
                      )}
                    </div>

                    <div className="card-actions-overlay">
                      <button className="regen-btn-icon" onClick={() => openRegenModal(seg)} disabled={reviewJob.status === 'processing'}>
                        🔄
                      </button>
                      {seg.visual.image_url && (
                        <a href={`${API_URL}${seg.visual.image_url}`} download target="_blank" rel="noopener noreferrer" className="regen-btn-icon" style={{ textDecoration: 'none', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                          ⬇️
                        </a>
                      )}
                    </div>
                  </div>
                  <div className="review-text">
                    <span className="speaker-label">{seg.audio?.speaker || seg.speaker || 'Unknown'}:</span>
                    <p>{seg.audio?.text || seg.line || ''}</p>
                  </div>
                </div>
              )
            ))}
          </div>

          {reviewJob.status !== 'processing' && (
            <div className="review-actions">
              <button className="submit-btn full-width-btn" onClick={handleAssemble}>
                Run Video Generation (Video GO) 🎬
              </button>
            </div>
          )}
        </main>

        {regenModalOpen && (
          <div className="modal-overlay">
            <div className="modal-content">
              <h3>Regenerate Scene</h3>
              <div className="form-group">
                <label>Scene Prompt (Visual)</label>
                <textarea
                  value={regenPrompt}
                  onChange={e => setRegenPrompt(e.target.value)}
                  rows={4}
                  className="large-input" style={{ fontSize: '0.9rem' }}
                />
              </div>
              <div className="form-group">
                <label>Dialogue Text</label>
                <textarea
                  value={regenText}
                  onChange={e => setRegenText(e.target.value)}
                  rows={2}
                  className="large-input" style={{ fontSize: '0.9rem' }}
                />
              </div>
              <div className="modal-actions" style={{ display: 'flex', justifyContent: 'flex-end', gap: '1rem', marginTop: '1rem' }}>
                <button onClick={() => setRegenModalOpen(false)} className="refresh-btn">Cancel</button>
                <button onClick={handleRegenerate} className="submit-btn" style={{ padding: '0.5rem 1.5rem' }} disabled={regenLoading}>
                  {regenLoading ? "Generating..." : "Regenerate 🔄"}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }

  // --- MAIN VIEW ---
  return (
    <div className="app">
      <header className="header">
        <h1>Fermi Auto</h1>
        <p className="subtitle">AI Video Generation Studio</p>
      </header>

      <main className="container">
        {/* Job Creation Form */}
        <section className="card create-card">
          <h2>✨ Create New Video</h2>
          <div className="input-group">
            <div className="tab-header">
              <button
                className={`tab-btn ${mode === 'auto' ? 'active' : ''}`}
                onClick={() => setMode('auto')}
              >
                🔑 Keyword Generate
              </button>
              <button
                className={`tab-btn ${mode === 'manual' ? 'active' : ''}`}
                onClick={() => setMode('manual')}
              >
                📜 Script Generate
              </button>
            </div>

            <form onSubmit={createJob} className="job-form">
              {mode === 'auto' ? (
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  placeholder="Enter a topic..."
                  className="large-input"
                  disabled={loading}
                />
              ) : (
                <div style={{ width: '100%' }}>
                  <textarea
                    value={scriptContent}
                    onChange={(e) => setScriptContent(e.target.value)}
                    placeholder={`Paste script here...`}
                    className="large-input"
                    style={{ minHeight: '120px', fontFamily: 'monospace', resize: 'vertical' }}
                    disabled={loading}
                  />
                </div>
              )}

              {/* Speaker Configuration UI (Manual Script) */}
              {mode === 'manual' && (
                <div style={{ marginBottom: '1rem' }}>
                  <div style={{ background: 'rgba(255,255,0,0.1)', padding: '0.5rem', borderRadius: '4px', marginBottom: '0.5rem', fontSize: '0.8rem', color: '#fef08a' }}>
                    💡 <strong>Speaker Configuration</strong>: Configure voice and image for each detected speaker.
                    <br />
                    Script Format: <code>SpeakerName, Dialogue...</code> (Separator: Comma, Space, Tab)
                  </div>

                  {detectedSpeakers.length > 0 && (
                    <div style={{ background: 'rgba(255,255,255,0.05)', padding: '0.75rem', borderRadius: '4px', border: '1px solid rgba(255,255,255,0.1)' }}>
                      <div style={{ fontSize: '0.85rem', fontWeight: 'bold', marginBottom: '0.75rem', color: '#a5b4fc' }}>
                        Detected Speakers ({detectedSpeakers.length})
                      </div>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                        {detectedSpeakers.map(speaker => (
                          <div key={speaker} style={{ background: 'rgba(0,0,0,0.2)', padding: '0.75rem', borderRadius: '6px' }}>
                            <div style={{ fontWeight: 'bold', marginBottom: '0.5rem', color: '#e0e7ff', fontSize: '0.9rem' }}>
                              {speaker}
                            </div>
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                              {/* Voice Model Selection */}
                              <div>
                                <label style={{ fontSize: '0.75rem', color: '#94a3b8', display: 'block', marginBottom: '0.25rem' }}>
                                  Voice Model
                                </label>
                                <select
                                  value={speakerConfigs[speaker]?.voice_id || 2}
                                  onChange={(e) => setSpeakerConfigs(prev => ({
                                    ...prev,
                                    [speaker]: { ...prev[speaker], voice_id: Number(e.target.value) }
                                  }))}
                                  style={{
                                    width: '100%',
                                    background: 'rgba(255,255,255,0.1)',
                                    border: '1px solid rgba(255,255,255,0.2)',
                                    color: 'white',
                                    padding: '0.5rem',
                                    borderRadius: '4px',
                                    fontSize: '0.85rem'
                                  }}
                                >
                                  <option value="2">四国めたん (Shikoku Metan)</option>
                                  <option value="3">ずんだもん (Zundamon)</option>
                                  <option value="1">春日部つむぎ (Kasukabe Tsumugi)</option>
                                  <option value="8">青山龍星 (Aoyama Ryusei)</option>
                                </select>
                              </div>

                              {/* Image Upload */}
                              <div>
                                <label style={{ fontSize: '0.75rem', color: '#94a3b8', display: 'block', marginBottom: '0.25rem' }}>
                                  Character Image
                                </label>
                                <input
                                  type="file"
                                  accept="image/*"
                                  onChange={(e) => handleSpeakerImageUpload(speaker, e.target.files?.[0])}
                                  style={{
                                    width: '100%',
                                    background: 'rgba(255,255,255,0.1)',
                                    border: '1px solid rgba(255,255,255,0.2)',
                                    color: 'white',
                                    padding: '0.3rem',
                                    borderRadius: '4px',
                                    fontSize: '0.75rem'
                                  }}
                                />
                                {uploadStatus[`speaker_${speaker}`] === 'uploading' && (
                                  <div style={{ fontSize: '0.7rem', color: '#fbbf24', marginTop: '0.25rem' }}>
                                    ⏳ Uploading...
                                  </div>
                                )}
                                {speakerConfigs[speaker]?.image_path && (
                                  <div style={{ fontSize: '0.7rem', color: '#4ade80', marginTop: '0.25rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                                    <span>✓ Image Set</span>
                                    {/* Preview Thumb */}
                                    <img
                                      src={`${API_URL}/${speakerConfigs[speaker].image_path}`}
                                      alt="thumb"
                                      style={{ width: '20px', height: '20px', borderRadius: '50%', objectFit: 'cover' }}
                                    />
                                  </div>
                                )}
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {mode === 'auto' && (
                <div style={{ marginBottom: '1.5rem', background: 'rgba(0,0,0,0.2)', padding: '1rem', borderRadius: '8px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                    <label className="input-label" style={{ margin: 0 }}>Target Length (Characters)</label>
                    <span style={{ fontWeight: 'bold', color: 'var(--primary)' }}>{targetChars} chars</span>
                  </div>
                  <input
                    type="range"
                    min="500"
                    max="10000"
                    step="100"
                    value={targetChars}
                    onChange={(e) => setTargetChars(Number(e.target.value))}
                    style={{ width: '100%', cursor: 'pointer' }}
                  />
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.7rem', color: '#666' }}>
                    <span>Short (500)</span>
                    <span>Long (10000)</span>
                  </div>
                </div>
              )}

              <div style={{ textAlign: 'right', marginTop: '1.5rem' }}>
                <button
                  type="submit"
                  className="submit-btn"
                  disabled={loading || (mode === 'auto' ? !topic.trim() : !scriptContent.trim())}
                >
                  {loading ? 'Starting...' : 'Draft Generation 🚀'}
                </button>
              </div>
            </form>
          </div>

          {mode === 'auto' && (
            <div className="settings-accordion">
              <button
                className={`accordion-header ${isSettingsOpen ? 'active' : ''}`}
                onClick={() => setIsSettingsOpen(!isSettingsOpen)}
              >
                <span>🛠️ Advanced Settings</span>
                <span className="arrow">{isSettingsOpen ? '▼' : '▶'}</span>
              </button>

              {isSettingsOpen && (
                <div className="accordion-content">
                  <div className="char-settings-container">
                    {/* HOST COLUMN */}
                    <div className="char-column">
                      <div className="char-header">
                        <h3>HOST (Cameron)</h3>
                        {renderPresetSelector('cameron')}
                        <div className="char-avatar-section">
                          {/* Dynamic Image Source based on settings */}
                          <img
                            src={charSettings['cameron']?.image_path
                              ? `${API_URL}/${charSettings['cameron'].image_path}?t=${Date.now()}`
                              : `${API_URL}/assets/chars/cameron/custom.png?t=${Date.now()}`
                            }
                            onError={(e) => {
                              e.target.onerror = null;
                              e.target.src = `${API_URL}/assets/chars/cameron/default.png?t=${Date.now()}`;
                            }}
                            className="large-avatar"
                          />
                          <div className="avatar-actions">
                            <div className="file-input-wrapper compact">
                              <label htmlFor="upload-cameron" className="file-label">Change Image</label>
                              <input id="upload-cameron" type="file" accept="image/*"
                                onChange={(e) => handleFileUpload('char', 'cameron', e.target.files[0])} />
                            </div>
                            <button onClick={() => handleResetCharacter('cameron')} className="text-reset-btn">Reset</button>
                          </div>
                        </div>

                        <div className="field-group">
                          <label>Name (Script Speaker Name)</label>
                          <input
                            type="text"
                            value={charSettings['cameron']?.name || 'Cameron'}
                            onChange={(e) => handleCharChange('cameron', 'name', e.target.value)}
                            onBlur={() => handleCharBlur('cameron')}
                            className="settings-input"
                          />
                        </div>

                        {mode === 'manual' && (
                          <div style={{ padding: '0 1rem 1rem', color: '#94a3b8', fontSize: '0.8rem', fontStyle: 'italic' }}>
                            ※ 台本モードでは詳細設定（役割・口調など）は無視されます。名前は台本の演者名と一致させてください。
                          </div>
                        )}

                        {mode === 'auto' && (
                          <div className="char-fields">
                            <div className="field-group">
                              <label>Role (役割)</label>
                              <textarea
                                value={charSettings['cameron']?.role || ''}
                                onChange={(e) => handleCharChange('cameron', 'role', e.target.value)}
                                onBlur={() => handleCharBlur('cameron')}
                                className="settings-textarea"
                                placeholder="例: 毒舌だが愛のある教師役..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>Tone (口調)</label>
                              <textarea
                                value={charSettings['cameron']?.tone || ''}
                                onChange={(e) => handleCharChange('cameron', 'tone', e.target.value)}
                                onBlur={() => handleCharBlur('cameron')}
                                className="settings-textarea"
                                placeholder="例: 「〜なのよ」「聞きなさい」..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>Personality (性格)</label>
                              <textarea
                                value={charSettings['cameron']?.personality || ''}
                                onChange={(e) => handleCharChange('cameron', 'personality', e.target.value)}
                                onBlur={() => handleCharBlur('cameron')}
                                className="settings-textarea"
                                placeholder="例: 姉御肌。甘えを許さない..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>First Person (一人称)</label>
                              <input
                                type="text"
                                value={charSettings['cameron']?.first_person || ''}
                                onChange={(e) => handleCharChange('cameron', 'first_person', e.target.value)}
                                onBlur={() => handleCharBlur('cameron')}
                                className="settings-input"
                                placeholder="例: 私"
                              />
                            </div>
                          </div>
                        )}

                        {/* MOVED VOICE MODEL OUTSIDE OF AUTO CHECK */}
                        <div className="field-group">
                          <label>Voice Model (音声モデル)</label>
                          <select
                            value={charSettings['cameron']?.voice_id || 2}
                            onChange={(e) => handleCharChange('cameron', 'voice_id', parseInt(e.target.value))}
                            onBlur={() => handleCharBlur('cameron')}
                            className="settings-input"
                          >
                            <option value={0}>四国めたん (ノーマル)</option>
                            <option value={2}>四国めたん (あまあま)</option>
                            <option value={4}>四国めたん (ツンツン)</option>
                            <option value={6}>四国めたん (セクシー)</option>
                            <option value={3}>ずんだもん (ノーマル)</option>
                            <option value={1}>ずんだもん (あまあま)</option>
                            <option value={5}>ずんだもん (ツンツン)</option>
                            <option value={7}>ずんだもん (セクシー)</option>
                            <option value={8}>春日部つむぎ (ノーマル)</option>
                            <option value={10}>雨晴はう (ノーマル)</option>
                            <option value={11}>波音リツ (ノーマル)</option>
                            <option value={13}>玄野武宏 (ノーマル)</option>
                            <option value={14}>白上虹梅 (ノーマル)</option>
                            <option value={16}>青山龍星 (ノーマル)</option>
                            <option value={18}>冊島明日菜 (ノーマル)</option>
                            <option value={20}>九州そら (ノーマル)</option>
                            <option value={22}>もち子さん (ノーマル)</option>
                            <option value={23}>剣崎雅 (ノーマル)</option>
                            <option value={27}>フィールド外科医生 (ノーマル)</option>
                          </select>
                        </div>

                      </div>
                    </div>

                    {/* ASSISTANT COLUMN */}
                    <div className="char-column">
                      <div className="char-header">
                        <h3>ASSISTANT (Takeru)</h3>
                        {renderPresetSelector('takeru')}
                        <div className="char-avatar-section">
                          <img
                            src={charSettings['takeru']?.image_path
                              ? `${API_URL}/${charSettings['takeru'].image_path}?t=${Date.now()}`
                              : `${API_URL}/assets/chars/takeru/custom.png?t=${Date.now()}`
                            }
                            onError={(e) => {
                              e.target.onerror = null;
                              e.target.src = `${API_URL}/assets/chars/takeru/default.png?t=${Date.now()}`;
                            }}
                            className="large-avatar"
                          />
                          <div className="avatar-actions">
                            <div className="file-input-wrapper compact">
                              <label htmlFor="upload-takeru" className="file-label">Change Image</label>
                              <input id="upload-takeru" type="file" accept="image/*"
                                onChange={(e) => handleFileUpload('char', 'takeru', e.target.files[0])} />
                            </div>
                            <button onClick={() => handleResetCharacter('takeru')} className="text-reset-btn">Reset</button>
                          </div>
                        </div>

                        <div className="field-group">
                          <label>Name (Script Speaker Name)</label>
                          <input
                            type="text"
                            value={charSettings['takeru']?.name || 'Takeru'}
                            onChange={(e) => handleCharChange('takeru', 'name', e.target.value)}
                            onBlur={() => handleCharBlur('takeru')}
                            className="settings-input"
                          />
                        </div>

                        {mode === 'manual' && (
                          <div style={{ padding: '0 1rem 1rem', color: '#94a3b8', fontSize: '0.8rem', fontStyle: 'italic' }}>
                            ※ 台本モードでは詳細設定（役割・口調など）は無視されます。名前は台本の演者名と一致させてください。
                          </div>
                        )}

                        {mode === 'auto' && (
                          <div className="char-fields">
                            <div className="field-group">
                              <label>Role (役割)</label>
                              <textarea
                                value={charSettings['takeru']?.role || ''}
                                onChange={(e) => handleCharChange('takeru', 'role', e.target.value)}
                                onBlur={() => handleCharBlur('takeru')}
                                className="settings-textarea"
                                placeholder="例: 視聴者代表。少し怠け者..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>Tone (口調)</label>
                              <textarea
                                value={charSettings['takeru']?.tone || ''}
                                onChange={(e) => handleCharChange('takeru', 'tone', e.target.value)}
                                onBlur={() => handleCharBlur('takeru')}
                                className="settings-textarea"
                                placeholder="例: 「〜っすね」「マジすか」..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>Personality (性格)</label>
                              <textarea
                                value={charSettings['takeru']?.personality || ''}
                                onChange={(e) => handleCharChange('takeru', 'personality', e.target.value)}
                                onBlur={() => handleCharBlur('takeru')}
                                className="settings-textarea"
                                placeholder="例: 素朴な疑問を持つ..."
                                rows={2}
                              />
                            </div>
                            <div className="field-group">
                              <label>First Person (一人称)</label>
                              <input
                                type="text"
                                value={charSettings['takeru']?.first_person || ''}
                                onChange={(e) => handleCharChange('takeru', 'first_person', e.target.value)}
                                onBlur={() => handleCharBlur('takeru')}
                                className="settings-input"
                                placeholder="例: 僕"
                              />
                            </div>
                          </div>
                        )}

                        {/* MOVED VOICE MODEL OUTSIDE OF AUTO CHECK */}
                        <div className="field-group">
                          <label>Voice Model (音声モデル)</label>
                          <select
                            value={charSettings['takeru']?.voice_id || 3}
                            onChange={(e) => handleCharChange('takeru', 'voice_id', parseInt(e.target.value))}
                            onBlur={() => handleCharBlur('takeru')}
                            className="settings-input"
                          >
                            <option value={0}>四国めたん (ノーマル)</option>
                            <option value={2}>四国めたん (あまあま)</option>
                            <option value={4}>四国めたん (ツンツン)</option>
                            <option value={6}>四国めたん (セクシー)</option>
                            <option value={3}>ずんだもん (ノーマル)</option>
                            <option value={1}>ずんだもん (あまあま)</option>
                            <option value={5}>ずんだもん (ツンツン)</option>
                            <option value={7}>ずんだもん (セクシー)</option>
                            <option value={8}>春日部つむぎ (ノーマル)</option>
                            <option value={10}>雨晴はう (ノーマル)</option>
                            <option value={11}>波音リツ (ノーマル)</option>
                            <option value={13}>玄野武宏 (ノーマル)</option>
                            <option value={14}>白上虹梅 (ノーマル)</option>
                            <option value={16}>青山龍星 (ノーマル)</option>
                            <option value={18}>冊島明日菜 (ノーマル)</option>
                            <option value={20}>九州そら (ノーマル)</option>
                            <option value={22}>もち子さん (ノーマル)</option>
                            <option value={23}>剣崎雅 (ノーマル)</option>
                            <option value={27}>フィールド外科医生 (ノーマル)</option>
                          </select>
                        </div>

                      </div>
                    </div>
                  </div>

                  {/* BGM Section */}
                  <div className="bgm-section" style={{ marginTop: '2rem', paddingTop: '1rem', borderTop: '1px solid var(--glass-border)' }}>
                    <div className="char-item bgm-item" style={{ maxWidth: '400px' }}>
                      <span className="char-role">Background Music</span>
                      <div className="char-upload-box">
                        <span className="mini-avatar icon">🎵</span>
                        <div className="file-input-wrapper">
                          <label htmlFor="upload-bgm" className="file-label">Choose Audio</label>
                          <input id="upload-bgm" type="file" accept="audio/mp3,audio/wav"
                            onChange={(e) => handleFileUpload('bgm', 'bgm', e.target.files[0])} />
                        </div>
                      </div>
                      {uploadStatus['bgm'] && <span className="status-text">{uploadStatus['bgm']}</span>}

                      {/* BGM Volume Slider */}
                      {uploadStatus['bgm'] === 'success' && (
                        <div style={{ marginTop: '1rem' }}>
                          <label style={{ display: 'block', fontSize: '0.8rem', color: '#aaa', marginBottom: '0.5rem' }}>
                            Volume: {bgmVolume}%
                          </label>
                          <input
                            type="range"
                            min="1"
                            max="100"
                            value={bgmVolume}
                            onChange={(e) => setBgmVolume(parseInt(e.target.value))}
                            style={{
                              width: '100%',
                              accentColor: 'var(--accent-color)'
                            }}
                          />
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Backgrounds Section */}
                  <div className="bgm-section" style={{ marginTop: '2rem', paddingTop: '1rem', borderTop: '1px solid var(--glass-border)' }}>
                    <div className="char-item bgm-item" style={{ maxWidth: '100%' }}>
                      <span className="char-role">Custom Background (Global Override)</span>
                      <p style={{ fontSize: '0.8rem', color: '#94a3b8', marginBottom: '1rem' }}>
                        Upload an image to use as the background for <strong>ALL</strong> scenes. <br />
                        Delete it to revert to the default AI-generated backgrounds.
                      </p>

                      <div className="char-upload-box" style={{ gap: '1rem', alignItems: 'flex-start' }}>

                        <div className="file-input-wrapper">
                          <label htmlFor="upload-bg" className="file-label">
                            {hasCustomBg ? "Replace Image" : "Upload Image"}
                          </label>
                          <input id="upload-bg" type="file" accept="image/png,image/jpeg"
                            onChange={(e) => {
                              if (e.target.files[0]) {
                                handleUploadBackground(e.target.files[0]);
                                e.target.value = ""; // reset
                              }
                            }} />
                        </div>

                        {hasCustomBg && (
                          <div style={{ position: 'relative', borderRadius: '8px', overflow: 'hidden', border: '1px solid var(--glass-border)', width: '150px' }}>
                            <img
                              src={`${API_URL}/settings/background/status?t=${bgTimestamp}`}
                              onError={(e) => e.target.src = `${API_URL}/assets/bg/custom_override.png?t=${Date.now()}`}
                              alt="Custom Background"
                              style={{ width: '100%', height: '85px', objectFit: 'cover', display: 'block' }}
                            />
                            <div style={{
                              position: 'absolute', bottom: 0, left: 0, right: 0,
                              background: 'rgba(0,0,0,0.7)', color: 'white', padding: '0.3rem',
                              fontSize: '0.7rem', display: 'flex', justifyContent: 'center', alignItems: 'center'
                            }}>
                              <button onClick={handleDeleteBackground} style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: '#ef4444', fontWeight: 'bold' }}>Delete / Reset</button>
                            </div>
                          </div>
                        )}

                      </div>
                    </div>
                  </div>

                  {/* Modal Overlay */}
                  {openManagerCharId && (
                    <div className="modal-overlay">
                      <div className="modal-content" style={{ maxWidth: '450px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.5rem' }}>
                          <h3 style={{ margin: 0 }}>
                            Manage Presets: {openManagerCharId === 'cameron' ? 'Host' : 'Assistant'}
                          </h3>
                          <button onClick={() => setOpenManagerCharId(null)} style={{ background: 'none', border: 'none', color: '#999', fontSize: '1.5rem', cursor: 'pointer' }}>×</button>
                        </div>

                        {/* Save New Section */}
                        <div style={{ background: 'rgba(255,255,255,0.05)', padding: '1rem', borderRadius: '8px', marginBottom: '1.5rem' }}>
                          <label style={{ display: 'block', fontSize: '0.8rem', color: '#aaa', marginBottom: '0.5rem', textTransform: 'uppercase' }}>Save Current Settings</label>
                          <div style={{ display: 'flex', gap: '0.5rem' }}>
                            <input
                              type="text"
                              value={managerNewName}
                              onChange={e => setManagerNewName(e.target.value)}
                              placeholder="New Preset Name..."
                              className="large-input"
                              style={{ padding: '0.5rem', fontSize: '0.9rem' }}
                            />
                            <button
                              onClick={handleSavePresetFromManager}
                              className="submit-btn"
                              style={{ padding: '0.5rem 1rem', fontSize: '0.9rem' }}
                              disabled={presets.filter(p => p.character_id === openManagerCharId).length >= 5}
                            >
                              Save
                            </button>
                          </div>
                          {presets.filter(p => p.character_id === openManagerCharId).length >= 5 && (
                            <div style={{ color: '#ef4444', fontSize: '0.8rem', marginTop: '0.5rem' }}>🚫 Max 5 presets reached. Delete one to save new.</div>
                          )}
                        </div>

                        {/* List Section */}
                        <div>
                          <label style={{ display: 'block', fontSize: '0.8rem', color: '#aaa', marginBottom: '0.5rem', textTransform: 'uppercase' }}>Existing Presets</label>
                          <div style={{ maxHeight: '300px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                            {presets.filter(p => p.character_id === openManagerCharId).length === 0 ? (
                              <div style={{ color: '#666', fontStyle: 'italic', padding: '1rem', textAlign: 'center' }}>No presets saved.</div>
                            ) : (
                              presets.filter(p => p.character_id === openManagerCharId).map(p => (
                                <div key={p.id} style={{
                                  display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                                  background: 'rgba(0,0,0,0.2)', padding: '0.8rem', borderRadius: '6px', border: '1px solid var(--glass-border)'
                                }}>
                                  <span style={{ fontWeight: '500' }}>{p.name}</span>
                                  <button
                                    onClick={() => handleDeletePreset(p.id)}
                                    title="Delete Preset"
                                    style={{ background: 'rgba(239, 68, 68, 0.2)', color: '#ef4444', border: '1px solid rgba(239, 68, 68, 0.3)', padding: '0.4rem 0.6rem', borderRadius: '4px', cursor: 'pointer' }}
                                  >
                                    🗑️
                                  </button>
                                </div>
                              ))
                            )}
                          </div>
                        </div>

                        <div className="modal-actions" style={{ marginTop: '1.5rem', display: 'flex', justifyContent: 'flex-end' }}>
                          <button onClick={() => setOpenManagerCharId(null)} className="refresh-btn">Close</button>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </section>

        {error && (
          <div style={{ color: '#ef4444', textAlign: 'center', marginBottom: '2rem', background: 'rgba(239,68,68,0.1)', padding: '1rem', borderRadius: '8px' }}>
            ⚠️ {error}
          </div>
        )
        }

        <section>
          <div className="section-header">
            <h2 style={{ fontSize: '1.5rem', fontWeight: '600' }}>Recent Jobs</h2>
            <button onClick={fetchJobs} className="refresh-btn">🔄 Refresh</button>
          </div>

          {jobs.length === 0 ? (
            <p className="empty-state" style={{ textAlign: 'center', color: '#94a3b8' }}>
              No jobs yet. Create one to get started!
            </p>
          ) : (
            <div className="jobs-grid">
              {jobs.map((job) => (
                <div key={job.id} className="job-card">
                  <div className="job-header">
                    <h3 className="job-topic">{job.topic}</h3>
                    <span className="status-badge" style={{ color: getStatusColor(job.status) }}>
                      {job.status} {job.status === 'waiting_review' && '👀'}
                    </span>
                  </div>

                  <div className="job-details">
                    <div className="detail-row">
                      <span className="label">ID</span>
                      <code className="job-id">{job.id?.substring(0, 8)}</code>
                    </div>
                    <div className="detail-row">
                      <span className="label">Created</span>
                      <span>{new Date(job.created_at).toLocaleString('ja-JP')}</span>
                    </div>

                    {job.status === 'processing' && (
                      <>
                        <div className="progress-container">
                          <div className="progress-bar" style={{ width: `${job.progress || 5}%` }} />
                        </div>
                        <div className="progress-phase">{job.phase} ({job.progress}%)</div>
                      </>
                    )}

                    {/* Review/Live Progress Button - Always visible for log access */}
                    <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem' }}>
                      <button
                        className="download-btn"
                        style={{ background: 'var(--primary)', color: 'white', border: 'None', flex: 1 }}
                        onClick={() => openReview(job)}
                      >
                        {job.status === 'processing' ? '👀 Live View' :
                          job.status === 'waiting_review' ? '🔍 Review & Edit Images' :
                            job.status === 'completed' ? '📝 View Result / Script' :
                              '⚠️ View Log / Partial Result'}
                      </button>

                      <button
                        className="download-btn"
                        style={{
                          background: 'transparent',
                          border: '1px solid #ef4444',
                          color: '#ef4444',
                          flex: 0,
                          padding: '0 0.8rem',
                          minWidth: 'auto'
                        }}
                        onClick={() => handleDeleteJob(job.id)}
                        title="Delete Job"
                      >
                        🗑️
                      </button>
                    </div>

                    {job.result?.video_url && (
                      <div className="media-section">
                        <h4>🎥 Final Video</h4>
                        <div className="video-container">
                          <video
                            controls
                            src={`${API_URL}${job.result.video_url}`}
                            style={{ width: '100%' }}
                            onError={(e) => {
                              e.target.style.display = 'none';
                              e.target.nextSibling.style.display = 'flex';
                            }}
                          />
                          <div className="video-error-placeholder" style={{
                            display: 'none',
                            height: '200px',
                            background: '#1e293b',
                            borderRadius: '8px',
                            flexDirection: 'column',
                            justifyContent: 'center',
                            alignItems: 'center',
                            color: '#94a3b8',
                            gap: '1rem'
                          }}>
                            <span style={{ fontSize: '2rem' }}>👻</span>
                            <div style={{ textAlign: 'center' }}>
                              <p style={{ fontWeight: 'bold', color: '#f87171' }}>File Not Found</p>
                              <p style={{ fontSize: '0.8rem' }}>Files were lost due to server update.</p>
                              <p style={{ fontSize: '0.8rem' }}>Please regenerate this video.</p>
                            </div>
                          </div>
                        </div>
                        <a
                          href={`${API_URL}${job.result.video_url}`}
                          download
                          className="download-btn"
                          onClick={(e) => {
                            // Optional check could go here, but browser handles 404 download mostly
                          }}
                        >
                          Download MP4
                        </a>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </main >
    </div >
  );
}

export default App;
