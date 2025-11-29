# main.py
from fastapi import FastAPI, UploadFile, File, HTTPException
from supabase import create_client, Client
from .config import settings
from .tasks import process_media_task
import os

# Supabase Initialization
supabase: Client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
app = FastAPI()

@app.post("/api/v1/jobs/upload")
async def create_upload_job(file: UploadFile = File(...)):
    """ Receives the file, uploads it to Supabase, and initiates a Celery job. """
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file name provided")

    file_extension = os.path.splitext(file.filename)[1]
    # Create a unique storage path for the file
    storage_path = f"raw/{os.urandom(8).hex()}{file_extension}"
    
    try:
        # 1. Upload file to Supabase Storage
        file_content = await file.read()
        supabase.storage.from_(settings.STORAGE_BUCKET_NAME).upload(
            storage_path,
            file_content,
            file_options={"content-type": file.content_type}
        )
        
        # 2. Create job record in the database
        # NOTE: Ensure the 'jobs' table exists in your Supabase Postgres schema.
        data = supabase.table("jobs").insert({
            "filename": file.filename,
            "storage_path": storage_path,
            "status": "QUEUED"
        }).execute()
        
        job_id = data.data[0]['id']
        
        # 3. Dispatch job to the Celery worker
        process_media_task.delay(job_id) 
        
        return {"job_id": job_id, "status": "QUEUED", "message": "File uploaded and processing started."}
        
    except Exception as e:
        # Catch exceptions during upload or job creation
        raise HTTPException(status_code=500, detail=f"Failed to initiate job: {e}")