import os
import json
import time
import datetime
import requests
import schedule
import resend
from dotenv import load_dotenv
from google import genai

load_dotenv()

# API Keys & Email Setup
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
RESEND_API_KEY = os.getenv("RESEND_API_KEY")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL")

resend.api_key = RESEND_API_KEY
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None
SEEN_JOBS_FILE = "seen_jobs.json"

# Geo-Radius Filter (~40 km near Heidelberg + Remote Germany)
TARGET_LOCATIONS = [
    "heidelberg", "mannheim", "ludwigshafen", "walldorf", 
    "weinheim", "schwetzingen", "eppelheim", "dossenheim", 
    "wiesloch", "leimen", "remote", "deutschland"
]

def load_seen_jobs():
    if os.path.exists(SEEN_JOBS_FILE):
        try:
            with open(SEEN_JOBS_FILE, "r") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_seen_jobs(seen_set):
    with open(SEEN_JOBS_FILE, "w") as f:
        json.dump(list(seen_set), f)

def evaluate_job_with_ai(title, company, description, location):
    """Evaluates suitability for an MSc Macroeconomics student at Heidelberg University."""
    if not client:
        return {"relevant": True, "summary": "AI skipped (No API key set)."}

    prompt = f"""
    You are a career counselor for an M.Sc. Macroeconomics student at Heidelberg University.
    Analyze this opening:
    - Title: {title}
    - Company: {company}
    - Location: {location}
    - Description Snippet: {description[:800]}

    Is this role relevant? 
    Consider direct/indirect roles (Economics, Data Analyst, Quantitative Research, Finance, Business Analyst, HiWi/Research Assistant).

    Respond in EXACT JSON format:
    {{
        "relevant": true/false,
        "role_type": "Werkstudent / Research Assistant / Internship / Full-Time",
        "match_score": 1-10,
        "summary": "One sentence explaining why it fits an economics profile."
    }}
    """
    try:
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        return {"relevant": True, "match_score": 5, "summary": f"Parse fallback: {e}"}

def fetch_jobs():
    seen_jobs = load_seen_jobs()
    new_matches = []
    
    print("🔎 Checking active job feeds for Heidelberg region & Remote DE...")

    try:
        res = requests.get("https://www.arbeitnow.com/api/job-board-api")
        if res.status_code == 200:
            for job in res.json().get("data", []):
                job_id = job.get("slug") or job.get("url")
                if job_id in seen_jobs:
                    continue

                location = job.get("location", "").lower()
                title = job.get("title", "")
                
                if any(loc in location for loc in TARGET_LOCATIONS):
                    eval_res = evaluate_job_with_ai(
                        title, job.get("company_name", ""), 
                        job.get("description", ""), location
                    )
                    
                    if eval_res.get("relevant", False):
                        new_matches.append({
                            "title": title,
                            "company": job.get("company_name"),
                            "location": job.get("location"),
                            "url": job.get("url"),
                            "ai_info": eval_res
                        })
                        seen_jobs.add(job_id)
    except Exception as e:
        print(f"❌ Network/Fetch error: {e}")

    save_seen_jobs(seen_jobs)
    return new_matches

def send_daily_email(job_list):
    if not job_list:
        print("ℹ️ No new relevant positions found in the last 24 hours.")
        return

    body = "<h2>🎯 Heidelberg & Remote Economics Job Digest</h2>\n"
    for job in job_list:
        ai = job.get("ai_info", {})
        body += f"""
        <div style="border-bottom: 1px solid #ddd; padding-bottom: 12px; margin-bottom: 12px;">
            <h3><a href="{job['url']}">{job['title']}</a> — {job['company']}</h3>
            <p><b>📍 Location:</b> {job['location']} | <b>Type:</b> {ai.get('role_type', 'N/A')}</p>
            <p><b>🤖 AI Fit ({ai.get('match_score', 'N/A')}/10):</b> {ai.get('summary', '')}</p>
        </div>
        """

    try:
        r = resend.Emails.send({
            "from": "onboarding@resend.dev",
            "to": RECIPIENT_EMAIL,
            "subject": f"🎯 {len(job_list)} New Jobs Found (Heidelberg & Nearby)",
            "html": body
        })
        print("✅ Daily email digest successfully sent via Resend!")
    except Exception as e:
        print(f"❌ Email sending error: {e}")

def job_pipeline():
    print(f"\n🚀 Execution started at: {datetime.datetime.now()}")
    matches = fetch_jobs()
    send_daily_email(matches)

if __name__ == "__main__":
    job_pipeline()

    # Schedule to run continuously locally at 20:00 (8:00 PM)
    schedule.every().day.at("20:00").do(job_pipeline)
    
    print("⏰ Local Agent Scheduler running in background...")
    while True:
        schedule.run_pending()
        time.sleep(60)