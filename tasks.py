# tasks.py
from celery import Celery
from .config import settings
from supabase import create_client
import ffmpeg
import os

# Celery Initialization
celery_app = Celery('tasks', broker=settings.REDIS_URL)

# Supabase Client for the Worker (used for database updates and file access)
supabase_worker = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

@celery_app.task
def process_media_task(job_id: str):
    """ Core task for media processing using FFmpeg and AI analysis. """
    
    # Update status to PROCESSING (Triggers Supabase Realtime update for the client)
    supabase_worker.table("jobs").update({"status": "PROCESSING"}).eq("id", job_id).execute()
    
    job_data = supabase_worker.table("jobs").select("*").eq("id", job_id).single().execute().data
    file_path = job_data['storage_path']
    local_path = f"/tmp/{os.path.basename(file_path)}"
    
    try:
        # 1. Download file locally from Supabase Storage
        downloaded_file = supabase_worker.storage.from_(settings.STORAGE_BUCKET_NAME).download(file_path)
        with open(local_path, "wb") as f:
            f.write(downloaded_file)
            
        # Define output path for the audio track
        audio_path = local_path.replace("raw", "audio").replace(os.path.splitext(local_path)[1], ".wav")
        
        # 2. Processing with FFmpeg (Audio Extraction)
        (
            ffmpeg
            .input(local_path)
            .output(audio_path, acodec='pcm_s16le', ar='16000') # 16kHz sample rate for common AI models
            .run(overwrite_output=True, quiet=True)
        )
        
        # 3. Analysis using AI (Vosk/DeepSpeech integration goes here)
        # Placeholder for AI output
        extracted_text = "Extracted transcript from the media file via AI engine."
        
        # 4. Update results and status to COMPLETED
        supabase_worker.table("jobs").update({
            "status": "COMPLETED",
            "result_text": extracted_text
        }).eq("id", job_id).execute()

    except Exception as e:
        # Log the error and update status to FAILED
        supabase_worker.table("jobs").update({"status": "FAILED", "error": str(e)}).eq("id", job_id).execute()
        
    finally:
        # Cleanup temporary files (Crucial for avoiding disk space issues)
        if os.path.exists(local_path): os.remove(local_path)
        if os.path.exists(audio_path): os.remove(audio_path)