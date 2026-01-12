import { useState, useEffect } from 'react'
import './App.css'
import { ConfigPanel } from './components/ConfigPanel'
import { JobPanel } from './components/JobPanel'

const API_BASE = "http://localhost:8000";

function App() {
  const [config, setConfig] = useState<any>(null);
  const [jobs, setJobs] = useState<any[]>([]);

  // Load initial data
  useEffect(() => {
    fetchConfig();
    fetchJobs();
    const interval = setInterval(fetchJobs, 2000); // Polling for job status
    return () => clearInterval(interval);
  }, []);

  const fetchConfig = async () => {
    try {
      const res = await fetch(`${API_BASE}/config`);
      const data = await res.json();
      setConfig(data);
    } catch (e) {
      console.error("Failed to fetch config", e);
    }
  };

  const fetchJobs = async () => {
    try {
      const res = await fetch(`${API_BASE}/jobs`);
      const data = await res.json();
      setJobs(data);
    } catch (e) {
      console.error("Failed to fetch jobs", e);
    }
  };

  const handleUpdateConfig = async (newConfig: any) => {
    setConfig(newConfig);
    try {
      await fetch(`${API_BASE}/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newConfig)
      });
    } catch (e) {
      console.error("Failed to update config", e);
    }
  };

  const handleGenerate = async (payload: any) => {
    try {
      const res = await fetch(`${API_BASE}/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        fetchJobs(); // Update immediately
      }
    } catch (e) {
      console.error("Failed to start generation", e);
    }
  };

  if (!config) return <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', height: '100vh' }}>Loading...</div>;

  return (
    <>
      <h1 style={{ fontSize: '2.5rem', marginBottom: '30px' }}>フェルミ自動動画生成システム</h1>

      <div style={{ maxWidth: '800px', margin: '0 auto' }}>
        <JobPanel onGenerate={handleGenerate} jobs={jobs} />
        <ConfigPanel config={config} onUpdate={handleUpdateConfig} />
      </div>

      <div style={{ marginTop: '50px', fontSize: '0.8em', color: '#666' }}>
        Frontend connected to: {API_BASE}
      </div>
    </>
  )
}

export default App
