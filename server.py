import os
import logging
import json
import asyncio
import uuid
import subprocess
import subprocess
import signal
import shutil
from typing import Dict, Any
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from datetime import datetime, timedelta
from infrastructure.firestore_adapter import FirestoreAdapter
from infrastructure.storage_adapter import StorageAdapter

from fastapi.staticfiles import StaticFiles

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Fermi Auto Video Generator API", version="0.1.0")

# Mount jobs_data directory for static file access
if not os.path.exists("jobs_data"):
    os.makedirs("jobs_data")
app.mount("/jobs_data", StaticFiles(directory="jobs_data"), name="jobs_data")
# Also mount local_storage if it exists
if os.path.exists("local_storage"):
    app.mount("/storage", StaticFiles(directory="local_storage"), name="storage")

# Mount assets directory for serving character and bgm files
if not os.path.exists("assets"):
    os.makedirs("assets")
if not os.path.exists("assets/uploads"):
    os.makedirs("assets/uploads")
app.mount("/assets", StaticFiles(directory="assets"), name="assets")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins (adjust for production if needed)
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],  # Allow all headers
)

# Initialize Adapters
# For Phase 2/3, we rely on Env Vars or Default (False)
db = FirestoreAdapter()
storage = StorageAdapter()

JOBS_DIR = "jobs_data"

class JobRequest(BaseModel):
    topic: str
    script_url: str | None = None
    script_content: str | None = None # Manual script content (JSON or Text)
    stop_after_images: bool = True # Default to Review Mode
    target_chars: int = 3000 # Default to Standard
    bgm_volume: int = 15 # BGM volume percentage (1-100)
    char_settings: Dict[str, Any] | None = None # Incoming character settings overrides
    speaker_configs: Dict[str, Dict[str, Any]] | None = None # Speaker configs for manual mode

class RegenerateRequest(BaseModel):
    prompt_override: str | None = None
    text_override: str | None = None

# Global process tracker for cancellation
running_processes: Dict[str, subprocess.Popen] = {}

def run_pipeline(job_id: str, topic: str, script_content: str | None = None, stop_after_images: bool = True, assemble_only: bool = False, target_chars: int = 3000, bgm_volume: int = 15, char_settings: Dict[str, Any] | None = None, speaker_configs: Dict[str, Dict[str, Any]] | None = None):
    """
    Executes main.py as a subprocess with streaming output for progress tracking.
    """
    job_dir = os.path.abspath(os.path.join(JOBS_DIR, job_id))
    logger.info(f"Starting job {job_id} in {job_dir}")
    
    # Ensure job directory exists
    if not os.path.exists(job_dir):
        os.makedirs(job_dir)
    
    # Update Status: Processing
    db.update_job(job_id, {
        "status": "processing", 
        "progress": 0, 
        "phase": "Initializing"
    })
    
    try:
        if topic == "UI Test":
            # ... (omitted for brevity, keep existing logic if needed but user didn't ask to change testing)
            pass 

        # Construct command
        
        # 1. Prepare Config (Stateless Injection)
        # Fetch base config from DB (or defaults)
        config = _get_config_from_db()
        
        # Override with Request Settings if provided
        if char_settings:
            logger.info(f"Injecting character settings for job {job_id}")
            current_chars = config.get("characters", [])
            
            # Helper to update/add char
            def update_char(internal_id, new_data):
                # Find existing
                existing = next((c for c in current_chars if c.get("internal_id") == internal_id), None)
                if existing:
                    current_chars.remove(existing)
                    # Merge: New data overrides existing
                    # But we only want to update specific fields like name
                    # actually new_data is the 'source of truth' for this job
                    # If new_data has "name", use it.
                    existing.update(new_data)
                    current_chars.append(existing)
                else:
                    # New entry
                    new_entry = {"internal_id": internal_id, "voice_id": 2 if internal_id == "cameron" else 3}
                    new_entry.update(new_data)
                    current_chars.append(new_entry)

            # Iterate through incoming settings keys ('cameron', 'takeru')
            for char_key, data in char_settings.items():
                # Data comes from frontend state: {name: '...', voice_id: ...}
                # Internal ID is the key
                update_char(char_key, data)
            
            config["characters"] = current_chars

        # Save to local config.json for main.py to consume
        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            logger.info("Synced config.json (with injection) for job execution")
        except Exception as e:
            logger.warning(f"Failed to sync config: {e}")

        cmd = ["python3", "main.py"]
        
        if script_content:
            # Use tempfile to avoid potential file system issues in /app/jobs_data
            # script_content is already saved in DB, so we just need a temp file for processing
            import tempfile
            try:
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', delete=False, suffix='.json') as tmp_f:
                    tmp_f.write(script_content)
                    manual_script_path = tmp_f.name
                
                logger.info(f"Successfully wrote manual script to temp file: {manual_script_path}")
                cmd.extend(["--script-file", manual_script_path, "--skip-gen"])
            except Exception as e:
                logger.error(f"Failed to write manual script to temp file: {e}")
                # We should probably fail here or update job status
                db.update_job(job_id, {"status": "error", "error": f"Failed to setup script file: {str(e)}"})
                return 
        else:
            # Auto Generation
            cmd.append(topic)
            
        if stop_after_images:
            cmd.append("--stop-after-images")
            
        if assemble_only:
            cmd.append("--assemble-only")
            
        cmd.extend([
            "--job-dir", job_dir,
            "--json-output",
            "--target-chars", str(target_chars),
            "--bgm-volume", str(bgm_volume)
        ])

        if speaker_configs:
            # Save speaker configs to job directory for pipeline use
            speaker_configs_path = os.path.join(job_dir, "speaker_configs.json")
            with open(speaker_configs_path, "w", encoding="utf-8") as f:
                json.dump(speaker_configs, f, indent=2, ensure_ascii=False)
            logger.info(f"Saved speaker configs to {speaker_configs_path}")
        
        logger.info(f"Executing command: {cmd}")
        
        # Execute with Popen for streaming
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, # Redirect stderr to stdout to capture everything
            text=True,
            bufsize=1, # Line buffered
            start_new_session=True # Create new process group for killpg
        )
        
        running_processes[job_id] = process
        
        full_output = []
        
        # Stream output
        for line in process.stdout:
            full_output.append(line)
            line = line.strip()
            if not line: continue
            
            logger.info(f"Job {job_id} output: {line}")
            
            # Parse Progress
            progress_data = {}
            if "[Phase 1]" in line:
                 progress_data = {"phase": "Generating Script", "progress": 10}
            elif "[Phase 2]" in line:
                 progress_data = {"phase": "Segmentation", "progress": 30}
            elif "[Phase 2.5]" in line:
                 progress_data = {"phase": "Starting Image Gen", "progress": 40}
            elif "[Progress] Generating image" in line:
                 # Parse X/Y: "[Progress] Generating image 1/5"
                 try:
                     parts = line.split("Generating image ")[1].split("/")
                     current = int(parts[0])
                     total = int(parts[1])
                     # Map image generation to 40-90% range
                     percentage = 40 + int((current / total) * 50)
                     progress_data = {"progress": percentage, "phase": f"Generating Image {current}/{total}"}
                 except:
                     pass
            elif "[Phase 3]" in line:
                 progress_data = {"phase": "Video Assembly", "progress": 90}
            elif "[Success]" in line:
                 progress_data = {"progress": 99, "phase": "Finalizing"}

            if progress_data:
                db.update_job(job_id, progress_data)
        
        # Wait for completion
        return_code = process.wait()
        
        # Remove from running processes
        if job_id in running_processes:
            del running_processes[job_id]

        stdout_content = "".join(full_output)
        
        if return_code == 0:
            logger.info(f"Job {job_id} completed execution")
            
            # 1. Parse Output
            try:
                # Find JSON in output
                stdout_lines = stdout_content.strip().split('\n')
                json_line = None
                
                for line in reversed(stdout_lines):
                    line = line.strip()
                    if line.startswith('{') and line.endswith('}'):
                        json_line = line
                        break
                
                if not json_line:
                    raise ValueError("No JSON output found in stdout")
                
                output_json = json.loads(json_line)
                
                # Check for "waiting_review" status
                output_file = output_json.get("output_file")
                
                # 2. Upload Artifacts to Storage (GCS or Local)
                updated_result = output_json.copy()
                
                # Helper to upload directory
                def upload_directory(local_dir, storage_prefix):
                    for root, dirs, files in os.walk(local_dir):
                        for file in files:
                            local_path = os.path.join(root, file)
                            rel_path = os.path.relpath(local_path, local_dir)
                            storage_path = os.path.join(storage_prefix, rel_path).replace(os.sep, '/')
                            storage.upload_file(local_path, storage_path)

                # Check for "waiting_review" status
                if output_json.get("status") == "waiting_review":
                    # [CRITICAL FIX] Upload images to GCS immediately so they persist
                    try:
                        storage_prefix = f"jobs/{job_id}"
                        logger.info(f"Uploading intermediate artifacts for review to: {storage_prefix}")
                        upload_directory(job_dir, storage_prefix)
                        
                        # Update paths in result to point to storage keys
                        # Images are usually in job_dir/images/
                        if "images" in updated_result:
                             new_image_urls = []
                             for img_path in updated_result["images"]:
                                 # Calculate relative path from job_dir
                                 if job_dir in img_path:
                                     rel_path = os.path.relpath(img_path, job_dir).replace(os.sep, '/')
                                     new_image_urls.append(f"{storage_prefix}/{rel_path}")
                                 else:
                                     # Best effort fallback
                                     new_image_urls.append(img_path)
                             updated_result["image_urls"] = new_image_urls
                             # Remove raw local paths to avoid confusion
                             if "images" in updated_result: del updated_result["images"]
                    except Exception as e:
                        logger.error(f"Failed to upload intermediate artifacts: {e}")

                    db.update_job(job_id, {
                        "status": "waiting_review",
                        "progress": 50,
                        "phase": "Waiting for Review",
                        "result": updated_result # Store with GCS keys
                    })
                    logger.info(f"Job {job_id} waiting for review (artifacts persisted)")
                    return

                try:
                    # Upload everything in job_dir to storage/jobs/{job_id}
                    storage_prefix = f"jobs/{job_id}"
                    logger.info(f"Uploading job artifacts to storage: {storage_prefix}")
                    upload_directory(job_dir, storage_prefix)
                    
                    # Update paths in result to point to storage keys
                    # The storage adapter's get_public_url will handle the actual URL generation
                    # Here we just store the keys (relative paths in storage)
                    
                    if output_file:
                         # output_file is absolute local path. 
                         # We know it's in job_dir.
                         rel_name = os.path.basename(output_file) # usually output_full.mp4
                         updated_result["video_url"] = f"{storage_prefix}/{rel_name}"

                    # Update image paths
                    if "images" in updated_result:
                         # These are absolute local paths
                         new_image_urls = []
                         for img_path in updated_result["images"]:
                             rel_name = os.path.basename(img_path)
                             # Images are usually in job_dir/images/ or job_dir directly?
                             # Let's check where they are relative to job_dir
                             # Actually output_json["images"] might be absolute paths to generated images.
                             # If they are in job_dir/images:
                             if job_dir in img_path:
                                 rel_path = os.path.relpath(img_path, job_dir).replace(os.sep, '/')
                                 new_image_urls.append(f"{storage_prefix}/{rel_path}")
                             else:
                                 # Fallback for assets? No, generated images should be in job dir.
                                 new_image_urls.append(img_path)
                         updated_result["image_urls"] = new_image_urls
                         
                except Exception as e:
                    logger.error(f"Failed to upload artifacts to storage: {e}")
                    # Don't fail the job, just log

                # Handle Images & Video URLs
                # Only use local paths if GCS upload failed (i.e. if keys are not already set)
                
                if "video_url" not in updated_result and output_file and os.path.exists(output_file):
                    rel_path = os.path.relpath(output_file, JOBS_DIR).replace(os.sep, '/')
                    updated_result["video_url"] = f"/jobs_data/{rel_path}"
                
                if "image_urls" not in updated_result:
                    image_urls = []
                    images = output_json.get("images", [])
                    for img_path in images:
                        if os.path.exists(img_path):
                             rel_path = os.path.relpath(img_path, JOBS_DIR).replace(os.sep, '/')
                             image_urls.append(f"/jobs_data/{rel_path}")
                    updated_result["image_urls"] = image_urls
                
                # 3. Update DB
                db.update_job(job_id, {
                    "status": "completed",
                    "progress": 100,
                    "phase": "Completed",
                    "result": updated_result
                })
                logger.info(f"Job {job_id} marked as completed")
                
            except (json.JSONDecodeError, ValueError) as e:
                logger.error(f"Failed to parse JSON for {job_id}: {e}")
                db.update_job(job_id, {
                    "status": "completed_with_parse_error",
                    "raw_output": stdout_content[-1000:]
                })
        else:
            # Check if cancelled (we might set a "cancelled" status before killing)
            # If kill signal sent, return code might be -15 or similar.
            current_status = db.get_job(job_id).get("status")
            if current_status == "cancelled":
                logger.info(f"Job {job_id} was cancelled confirmed.")
                return 

            logger.error(f"Job {job_id} failed with code {return_code}")
            db.update_job(job_id, {
                "status": "failed",
                "error": stdout_content[-1000:]
            })

    except Exception as e:
        if job_id in running_processes:
            del running_processes[job_id]
            
        logger.exception(f"Exception running job {job_id}")
        db.update_job(job_id, {
            "status": "error",
            "error": str(e)
        })



@app.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    """Cancel a running job."""
    if job_id in running_processes:
        try:
            process = running_processes[job_id]
            logger.info(f"Force killing job {job_id} Process Group (PID: {process.pid})")
            
            # Kill the entire process group
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            
            db.update_job(job_id, {"status": "cancelled", "phase": "Cancelled by User"})
            return {"status": "success", "message": "Job cancelled signal sent to Process Group"}
        except Exception as e:
            logger.exception(f"Failed to kill job {job_id}") # Changed to logger.exception
            return {"status": "error", "message": str(e)}
    else:
        logger.warning(f"Cancel requested for {job_id} but process not found in tracker")
        return {"status": "error", "message": "Job not found or not running"}

@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "ok", "message": "Fermi Auto Video Generator API v2 (List Support)"}

@app.post("/jobs")
async def create_job(job: JobRequest, background_tasks: BackgroundTasks):
    """
    Trigger a new video generation job.
    """
    job_id = str(uuid.uuid4())
    
    # Initialize job status in DB
    job_data = {
        "id": job_id,
        "topic": job.topic,
        "status": "queued"
    }
    db.create_job(job_id, job_data)
    
    # Add to background tasks
    background_tasks.add_task(
        run_pipeline, 
        job_id, 
        job.topic, 
        job.script_content,
        job.stop_after_images,
        False, # assemble_only
        job.target_chars,
        job.bgm_volume,
        job.char_settings,
        job.speaker_configs
    )
    
    return {
        "job_id": job_id,
        "status": "queued",
        "topic": job.topic,
        "message": "Job queued successfully"
    }

@app.get("/jobs/{job_id}/segments")
async def get_job_segments(job_id: str):
    """Get segments for review."""
    job_dir = os.path.join(JOBS_DIR, job_id)
    
    try:
        if not os.path.exists(job_dir):
            os.makedirs(job_dir, exist_ok=True)
            
        segments_path = os.path.join(job_dir, "segments.json")
        
        # 1. Try Local
        if not os.path.exists(segments_path):
            # 2. Try Storage Download
            storage_path = f"jobs/{job_id}/segments.json"
            logger.info(f"Local segments not found. Trying storage: {storage_path}")
            storage.download_file(storage_path, segments_path)
            
        if not os.path.exists(segments_path):
             return [] # Or raise 404? Return empty list for now.

        with open(segments_path, "r", encoding="utf-8") as f:
            segments = json.load(f)
            
        # Enrich image paths to URLs
        for seg in segments:
            visual = seg.get("visual", {})
            if "generated_image_path" in visual:
                abs_path = visual["generated_image_path"]
                
                # Check Local
                if os.path.exists(abs_path):
                     rel_path = os.path.relpath(abs_path, JOBS_DIR).replace(os.sep, '/')
                     visual["image_url"] = f"/jobs_data/{rel_path}"
                else:
                     # Check Storage (Assume path structure jobs/{job_id}/images/...)
                     # We can reconstruct storage key from basename if we assume standard structure
                     # Standard: jobs_data/{job_id}/images/scene_X.png
                     # Storage: jobs/{job_id}/images/scene_X.png
                     filename = os.path.basename(abs_path)
                     # If image is in "images" subfolder
                     storage_image_key = f"jobs/{job_id}/images/{filename}"
                     # Generate Signed URL
                     signed_url = storage.get_public_url(storage_image_key)
                     if signed_url:
                         visual["image_url"] = signed_url
                     else:
                         # Fallback/Broken
                         pass
                     
        return segments
    except Exception as e:
        logger.error(f"Error fetching segments: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/jobs/{job_id}/regenerate/{segment_index}")
async def regenerate_segment(job_id: str, segment_index: int, request: RegenerateRequest):
    """Regenerate a specific segment's image."""
    job_dir = os.path.join(JOBS_DIR, job_id)
    if not os.path.exists(job_dir):
        raise HTTPException(status_code=404, detail="Job not found")

    cmd = [
        "python3", "regenerate_image.py",
        job_id, str(segment_index),
        "--job-dir-base", JOBS_DIR
    ]
    
    if request.prompt_override:
        cmd.extend(["--prompt-override", request.prompt_override])
    if request.text_override:
        cmd.extend(["--text-override", request.text_override])
        
    try:
        # Run synchronously to return result immediately
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        # Parse JSON output from stdout
        last_line = result.stdout.strip().split('\n')[-1]
        return json.loads(last_line)
    except subprocess.CalledProcessError as e:
        logger.error(f"Regeneration failed: {e.stderr}")
        raise HTTPException(status_code=500, detail=f"Regeneration failed: {e.stderr}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/jobs/{job_id}/assemble")
async def assemble_job(job_id: str, background_tasks: BackgroundTasks):
    """Start video assembly phase."""
    # Update status to queued/processing
    db.update_job(job_id, {"status": "queued_for_assembly"})
    
    background_tasks.add_task(
        run_pipeline,
        job_id,
        "Assembly Task", # Topic doesn't matter here
        None, # script_content
        False, # stop_after_images
        True   # assemble_only
    )
    return {"status": "success", "message": "Assembly started"}

def enrich_job_with_urls(job):
    """
    Convert storage keys in result (video_url, image_urls) to actual usable URLs (Signed or Static).
    """
    if not job or "result" not in job: return job
    
    res = job["result"]
    
    # Video URL
    if "video_url" in res:
        # If it starts with jobs/ or contains a bucket path, use storage adapter
        # Local paths started with /jobs_data/ which we might want to preserve for legacy?
        # New approach: If it doesn't start with /, assume it's a storage key.
        val = res["video_url"]
        if val and not val.startswith("/"):
             res["video_url"] = storage.get_public_url(val)
    
    # Image URLs
    if "image_urls" in res:
        new_urls = []
        for url in res["image_urls"]:
            if url and not url.startswith("/"):
                new_urls.append(storage.get_public_url(url))
            else:
                new_urls.append(url)
        res["image_urls"] = new_urls
        
    job["result"] = res
    return job

@app.get("/jobs")
def list_jobs(limit: int = 20):
    """
    List recent jobs.
    Also lazily cleans up stale 'processing' jobs (older than 1h).
    """
    jobs = db.list_jobs(limit=limit)
    
    # Lazy Cleanup
    now = datetime.now()
    cutoff = now - timedelta(hours=24)
    
    final_jobs = []
    for job in jobs:
        if job.get("status") == "processing":
            updated_at_str = job.get("updated_at")
            if updated_at_str:
                try:
                    # Handle ISO format variants
                    updated_at = datetime.fromisoformat(updated_at_str)
                    if updated_at < cutoff:
                        logger.info(f"Deleting stale job {job.get('id')} (Last update: {updated_at})")
                        # Delete from DB
                        db.delete_job(job.get('id'))
                        continue # Skip adding to final list
                except Exception as e:
                    logger.warning(f"Failed to parse updated_at for cleanup: {e}")
        
        # Enrich
        final_jobs.append(enrich_job_with_urls(job))
                    
    return final_jobs

@app.get("/jobs/{job_id}")
def get_job_status(job_id: str):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return enrich_job_with_urls(job)

@app.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """Delete a job and all associated data."""
    logger.info(f"Received delete request for job {job_id}")
    
    # 1. Cancel if running
    if job_id in running_processes:
        try:
            # Helper to kill process
            process = running_processes[job_id]
            process.terminate()
            del running_processes[job_id]
        except Exception as e:
            logger.error(f"Failed to cancel process for {job_id}: {e}")

    # 2. Delete from Firestore
    db.delete_job(job_id)
    
    # 3. Delete Local Files
    job_dir = os.path.join(JOBS_DIR, job_id)
    if os.path.exists(job_dir):
        try:
            shutil.rmtree(job_dir)
            logger.info(f"Deleted local job directory: {job_dir}")
        except Exception as e:
            logger.error(f"Failed to delete local job directory: {e}")
            
    # 4. Delete from Storage (GCS)
    # The storage adapter handles "folder" deletion by prefix
    storage_prefix = f"jobs/{job_id}"
    try:
        storage.delete_folder(storage_prefix)
        logger.info(f"Deleted storage artifacts: {storage_prefix}")
    except Exception as e:
        logger.error(f"Failed to delete storage artifacts: {e}")

    return {"status": "success", "message": f"Job {job_id} deleted"}

def _get_config_from_db():
    config = db.get_config("main")
    if not config:
        # Fallback to local file if DB empty (migration) or return default
        if os.path.exists("config.json"):
            try:
                with open("config.json", "r", encoding="utf-8") as f:
                    config = json.load(f)
            except:
                config = {}
        else:
            config = {}
    return config

def _save_config_to_db(config):
    # Save to Firestore
    db.save_config(config, "main")
    
    # Also save Config to local file for read-consistency in this process 
    # (though typically we should just rely on DB, main.py needs file)
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

def update_char_config(internal_id: str, image_path: str | None = None, name: str | None = None, role: str | None = None, tone: str | None = None, personality: str | None = None, first_person: str | None = None):
    """Update config.json to point to custom image or update name and details."""
    
    config = _get_config_from_db()
    
    chars = config.get("characters", [])
    # Find existing
    existing = next((c for c in chars if c.get("internal_id") == internal_id), None)
    
    if existing:
        chars.remove(existing)
        new_entry = existing.copy()
    else:
        # Default fallback
        new_entry = {
            "internal_id": internal_id, 
            "voice_id": 2 if internal_id == "cameron" else 3
        }
    
    if image_path is not None:
        if image_path == "": # Reset
            if "image_path" in new_entry: del new_entry["image_path"]
        else:
            new_entry["image_path"] = image_path
            
    if name is not None:
        new_entry["name"] = name
    if role is not None:
        new_entry["role"] = role
    if tone is not None:
        new_entry["tone"] = tone
    if personality is not None:
        new_entry["personality"] = personality
    if first_person is not None:
        new_entry["first_person"] = first_person
        
    chars.append(new_entry)
        
    config["characters"] = chars
    
    _save_config_to_db(config)

class CharInfoRequest(BaseModel):
    name: str | None = None
    role: str | None = None
    tone: str | None = None
    personality: str | None = None
    first_person: str | None = None
    image_path: str | None = None

class CreatePresetRequest(BaseModel):
    name: str # Preset Name
    character_id: str # 'cameron' or 'takeru'
    character_data: CharInfoRequest

@app.post("/settings/character/{internal_id}/info")
async def update_character_info(internal_id: str, info: CharInfoRequest):
    update_char_config(internal_id, name=info.name, role=info.role, tone=info.tone, personality=info.personality, first_person=info.first_person, image_path=info.image_path)
    return {"status": "success", "message": f"Updated info for {internal_id}"}

# --- Preset Management ---
def get_presets_from_config():
    config = _get_config_from_db()
    return config.get("presets", [])

def save_preset_to_config(preset: dict):
    config = _get_config_from_db()
    presets = config.get("presets", [])
    
    # Filter by character_id to check limit
    char_id = preset.get("character_id")
    current_char_presets = [p for p in presets if p.get("character_id") == char_id]
    
    # Limit to 5 per character
    if len(current_char_presets) >= 5:
        raise HTTPException(status_code=400, detail=f"Max 5 presets allowed for {char_id}")
        
    presets.append(preset)
    config["presets"] = presets
    
    _save_config_to_db(config)

def delete_preset_from_config(preset_id: str):
    config = _get_config_from_db()
    presets = config.get("presets", [])
    presets = [p for p in presets if p.get("id") != preset_id]
    config["presets"] = presets
    
    _save_config_to_db(config)

@app.get("/settings/presets")
def list_presets():
    return get_presets_from_config()

@app.post("/settings/presets")
def create_preset(data: CreatePresetRequest):
    preset_id = str(uuid.uuid4())
    
    # Construct preset data
    char_data_dict = data.character_data.dict(exclude_none=True)
    
    # Critical Fix: Remove any incoming image_path first to avoid propagating broken links/frontend assumptions
    # We will only add it back if we verify/create a valid file.
    if "image_path" in char_data_dict:
        del char_data_dict["image_path"]

    # Logic to handle Image Snapshot
    # 1. Check if source char has an image
    # Note: data.character_data comes from frontend state. 
    # Ideally, we verify with what's on disk or trust frontend. 
    # Safest is to trust frontend's image_path or look it up.
    # Let's look up current config for robust file path
    current_chars = get_character_settings()
    current_char = next((c for c in current_chars if c["internal_id"] == data.character_id), None)
    
    final_image_path = None
    
    # Try to find a valid source path
    src_path = None
    
    # Priority 1: Current Config on Disk (Source of Truth)
    if current_char and "image_path" in current_char and current_char["image_path"]:
         if os.path.exists(current_char["image_path"]):
             src_path = current_char["image_path"]
             
    # Priority 2: Frontend provided path (if config was stale or empty)
    if not src_path and data.character_data.image_path:
        if os.path.exists(data.character_data.image_path):
            src_path = data.character_data.image_path

    if src_path:
        # Create presets dir
        presets_dir = "assets/presets"
        if not os.path.exists(presets_dir):
            os.makedirs(presets_dir)
            
        # Copy file
        ext = os.path.splitext(src_path)[1]
        if not ext: ext = ".png"
        dest_path = f"{presets_dir}/{preset_id}{ext}"
        
        try:
            shutil.copy(src_path, dest_path)
            final_image_path = dest_path
            logger.info(f"Snapshot image for preset {preset_id} created at {dest_path}")
        except Exception as e:
            logger.error(f"Failed to copy preset image: {e}")

    if final_image_path:
        char_data_dict["image_path"] = final_image_path
        
    new_preset = {
        "id": preset_id,
        "name": data.name,
        "character_id": data.character_id, 
        "character_data": char_data_dict
    }
    save_preset_to_config(new_preset)
    return {"status": "success", "preset": new_preset}

@app.delete("/settings/presets/{preset_id}")
def delete_preset(preset_id: str):
    # Find preset to check for image cleanup
    presets = get_presets_from_config()
    target = next((p for p in presets if p["id"] == preset_id), None)
    
    if target:
        img_path = target.get("character_data", {}).get("image_path")
        if img_path and img_path.startswith("assets/presets/"):
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                    logger.info(f"Deleted preset image: {img_path}")
                except Exception as e:
                    logger.error(f"Failed to delete preset image: {e}")

    delete_preset_from_config(preset_id)
    return {"status": "success", "message": "Preset deleted"}

@app.get("/settings/characters")
def get_character_settings():
    """Get current character settings."""
    config = _get_config_from_db()
    return config.get("characters", [])



@app.post("/settings/character/{internal_id}")
async def upload_character_image(internal_id: str, file: UploadFile = File(...)):
    """
    Upload character image (Saves as custom.png).
    """
    valid_ids = ["cameron", "takeru"]
    if internal_id not in valid_ids:
        raise HTTPException(status_code=400, detail=f"Invalid character ID. Must be one of {valid_ids}")
    
    # Target path
    target_dir = f"assets/chars/{internal_id}"
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
        
    # User Custom Image
    target_path = os.path.join(target_dir, "custom.png")
    
    try:
        content = await file.read()
        with open(target_path, "wb") as f:
            f.write(content)
            
        logger.info(f"Updated custom character image for {internal_id} at {target_path}")
        
        # Update Config
        update_char_config(internal_id, target_path)
        
        return {"status": "success", "message": f"Updated custom image for {internal_id}"}
        
    except Exception as e:
        logger.error(f"Failed to save image for {internal_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/settings/character/{internal_id}/reset")
async def reset_character_image(internal_id: str):
    """Reset character to default.png."""
    valid_ids = ["cameron", "takeru"]
    if internal_id not in valid_ids:
        raise HTTPException(status_code=400, detail="Invalid ID")
        
    target_dir = f"assets/chars/{internal_id}"
    custom_path = os.path.join(target_dir, "custom.png")
    
    # Remove custom file
    if os.path.exists(custom_path):
        os.remove(custom_path)
        
    # Update Config (Remove entry)
    update_char_config(internal_id, None)
    
    return {"status": "success", "message": f"Reset {internal_id} to default"}

@app.post("/settings/bgm")
async def upload_bgm(file: UploadFile = File(...)):
    """
    Upload and replace BGM (supports mp3 and wav).
    """
    target_dir = "assets/bgm"
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
    
    # Get file extension
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ['.mp3', '.wav']:
        raise HTTPException(status_code=400, detail="Only MP3 and WAV files are supported")
    
    # Remove old BGM files (both mp3 and wav)
    for old_file in ['default.mp3', 'default.wav']:
        old_path = os.path.join(target_dir, old_file)
        if os.path.exists(old_path):
            os.remove(old_path)
    
    target_path = os.path.join(target_dir, f"default{file_ext}")
    
    try:
        content = await file.read()
        with open(target_path, "wb") as f:
            f.write(content)
            
        logger.info(f"Updated BGM at {target_path}")
        return {"status": "success", "message": "Updated BGM"}
        
    except Exception as e:
        logger.error(f"Failed to save BGM: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# --- Background Management (Global Override) ---
@app.get("/settings/background/status")
def get_background_status():
    """Check if custom background exists."""
    target_path = "assets/bg/custom_override.png"
    if os.path.exists(target_path):
        return {"exists": True, "url": f"{target_path}?t={int(time.time())}"} # Add timestamp to bust cache
    return {"exists": False}

@app.post("/settings/background")
async def upload_background(file: UploadFile = File(...)):
    """Upload the global custom background image."""
    target_dir = "assets/bg"
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)
        
    filename = "custom_override.png"
    target_path = os.path.join(target_dir, filename)
    
    try:
        content = await file.read()
        with open(target_path, "wb") as f:
            f.write(content)
            
        logger.info(f"Saved global background override to {target_path}")
        return {"status": "success", "message": "Background updated"}
        
    except Exception as e:
        logger.error(f"Failed to upload background: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/settings/background")
def delete_background():
    """Delete the global custom background."""
    target_path = "assets/bg/custom_override.png"
    if os.path.exists(target_path):
        try:
            os.remove(target_path)
            logger.info("Deleted global background override")
            return {"status": "success", "message": "Background deleted"}
        except Exception as e:
            logger.error(f"Failed to delete background: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    return {"status": "success", "message": "No background to delete"}

@app.get("/jobs/{job_id}/download_images")
async def download_images_zip(job_id: str):
    """Create and return zip of images."""
    job_dir = os.path.join(JOBS_DIR, job_id)
    images_dir = os.path.join(job_dir, "images")
    
    if not os.path.exists(images_dir):
        raise HTTPException(status_code=404, detail="No images found")
        
    zip_base_name = os.path.join(job_dir, f"images_{job_id}")
    
    try:
        shutil.make_archive(zip_base_name, 'zip', images_dir)
        zip_filename = f"images_{job_id}.zip"
        rel_path = os.path.join(job_id, zip_filename).replace(os.sep, '/')
        download_url = f"/jobs_data/{rel_path}"
        return {"status": "success", "download_url": download_url}
    except Exception as e:
        logger.error(f"Failed to zip images: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# --- SPA Serving ---
# This must be at the end to avoid capturing API routes

# Determine path to build artifacts
# In Docker, we might put it in /app/frontend/dist
# Locally, it is frontend/dist
frontend_dist = os.path.join(os.path.dirname(__file__), "frontend/dist")

if os.path.exists(frontend_dist):
    logger.info(f"Serving frontend from {frontend_dist}")
    
    # Mount ui-assets
    ui_assets_path = os.path.join(frontend_dist, "ui-assets")
    if os.path.exists(ui_assets_path):
        app.mount("/ui-assets", StaticFiles(directory=ui_assets_path), name="ui-assets")

@app.post("/api/upload_speaker_image")
async def upload_speaker_image(file: UploadFile = File(...)):
    """
    Upload a generic speaker image for manual script assignment.
    Saves to assets/uploads/{uuid}.png and returns path.
    """
    try:
        # Generate persistent ID
        image_id = str(uuid.uuid4())
        ext = os.path.splitext(file.filename)[1]
        if not ext: ext = ".png"
        
        filename = f"{image_id}{ext}"
        target_dir = "assets/uploads"
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
        target_path = os.path.join(target_dir, filename)
        
        content = await file.read()
        with open(target_path, "wb") as f:
            f.write(content)
            
        logger.info(f"Uploaded speaker image to {target_path}")
        return {"status": "success", "image_path": target_path}
    except Exception as e:
        logger.error(f"Failed to upload speaker image: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Serve index.html for root and other non-api paths
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    if full_path.startswith("jobs_data") or full_path.startswith("assets") or full_path.startswith("storage"):
        raise HTTPException(status_code=404)
        
    if full_path.startswith("api/") or full_path.startswith("jobs") or full_path.startswith("settings"):
            raise HTTPException(status_code=404, detail="API Endpoint not found")

    return FileResponse(os.path.join(frontend_dist, "index.html"))

@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(frontend_dist, "index.html"))



if __name__ == "__main__":
    import uvicorn
    import os # Added for os.environ.get
    import uuid # Added for uuid.uuid4()
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
