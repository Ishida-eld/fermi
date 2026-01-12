import urllib.request
import json
import time
import ssl

API_URL = "https://fermi-gen-e3j4kmhmea-an.a.run.app"

# Disable SSL verification
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def get_jobs():
    req = urllib.request.Request(f"{API_URL}/jobs")
    with urllib.request.urlopen(req, context=ctx) as response:
        return json.loads(response.read().decode())

def delete_job(job_id):
    req = urllib.request.Request(f"{API_URL}/jobs/{job_id}", method="DELETE")
    try:
        with urllib.request.urlopen(req, context=ctx) as response:
            return True
    except Exception as e:
        print(f"Failed to delete {job_id}: {e}")
        return False

def main():
    print("Fetching jobs...")
    jobs = get_jobs()
    print(f"Found {len(jobs)} jobs.")
    
    for job in jobs:
        job_id = job.get("id")
        print(f"Deleting job {job_id}...")
        if delete_job(job_id):
            print("Deleted.")
        time.sleep(0.1)
        
    print("Cleanup complete.")

if __name__ == "__main__":
    main()
