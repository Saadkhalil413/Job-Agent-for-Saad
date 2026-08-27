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

# Regional Employers & Cities near Heidelberg
LOCAL_LOCATIONS = [
    "heidelberg", "mannheim", "walldorf", "ludwigshafen", 
    "weinheim", "schwetzingen", "eppelheim", "wiesloch", "leimen"
]

# Strict filters for student working roles
MUST_INCLUDE_KEYWORDS = [
    "werkstudent", "working student", "hiwi", 
    "research assistant", "wissenschaftliche hilfskraft"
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

def analyze_job_with_ai(title, company, description, location):
    """Summarizes role with Gemini for an M.Sc. Macroeconomics student."""
    if not client:
        return {"relevant": True, "description_summary": "AI skipped.", "economics_fit": "N/A"}

    prompt = f"""
    You are evaluating positions for an M.Sc. Macroeconomics student at Heidelberg University.
    Analyze this student job:
    - Title: {title}
    - Company: {company}
    - Location: {location}
    - Description Snippet: {description[:900]}

    Is this role a Werkstudent, Working Student, HiWi, or Research Assistant role suitable for an Economics/Data profile?

    Respond in EXACT JSON format:
    {{
        "relevant": true/false,
        "role_type": "Werkstudent / Research Assistant / HiWi",
        "description_summary": "Two sentence summary of key responsibilities.",
        "economics_fit": "One sentence explaining why it fits an economics student."
    }}
    """
    try:
        # Standard stable Gemini model
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        return {
            "relevant": True, 
            "role_type": "Student Position", 
            "description_summary": "Description summary temporarily unavailable.", 
            "economics_fit": f"Analysis fallback: {e}"
        }

def fetch_jobs():
    seen_jobs = load_seen_jobs()
    local_matches = []
    remote_matches = []
    
    print("🔎 Searching active job feeds for Heidelberg & Germany Student positions...")

    try:
        res = requests.get("https://www.arbeitnow.com/api/job-board-api")
        if res.status_code == 200:
            for job in res.json().get("data", []):
                job_id = job.get("slug") or job.get("url")
                if job_id in seen_jobs:
                    continue

                title = job.get("title", "")
                title_lower = title.lower()
                location = job.get("location", "").lower()
                company = job.get("company_name", "")

                # Filter strictly for student working roles
                is_student_role = any(kw in title_lower for kw in MUST_INCLUDE_KEYWORDS)

                if is_student_role:
                    eval_res = analyze_job_with_ai(
                        title, company, job.get("description", ""), location
                    )
                    
                    if eval_res.get("relevant", False):
                        job_data = {
                            "title": title,
                            "company": company,
                            "location": job.get("location"),
                            "url": job.get("url"),
                            "ai_info": eval_res
                        }
                        
                        # Priority 1: Heidelberg Area | Priority 2: Remote Germany
                        if any(loc in location for loc in LOCAL_LOCATIONS):
                            local_matches.append(job_data)
                        elif "remote" in location or "deutschland" in location or "germany" in location:
                            remote_matches.append(job_data)
                            
                        seen_jobs.add(job_id)
    except Exception as e:
        print(f"❌ Network error: {e}")

    save_seen_jobs(seen_jobs)
    return local_matches, remote_matches

def send_daily_email(local_jobs, remote_jobs):
    total_found = len(local_jobs) + len(remote_jobs)
    if total_found == 0:
        print("ℹ️ No new Werkstudent or Research Assistant roles found in this run.")
        return

    body = f"<h2>🎯 Heidelberg Economics Werkstudent Digest ({total_found} New Roles)</h2>\n"

    # SECTION 1: Local Heidelberg Area
    body += "<h2 style='color: #1a5f7a; border-bottom: 2px solid #1a5f7a;'>📍 Heidelberg & Rhine-Neckar Area</h2>\n"
    if local_jobs:
        for job in local_jobs:
            ai = job.get("ai_info", {})
            body += f"""
            <div style="border-bottom: 1px solid #ddd; padding-bottom: 12px; margin-bottom: 15px;">
                <h3><a href="{job['url']}">{job['title']}</a> — {job['company']}</h3>
                <p><b>📍 Location:</b> {job['location']} | <b>Position:</b> {ai.get('role_type', 'Werkstudent')}</p>
                <p><b>📝 Job Summary:</b> {ai.get('description_summary', '')}</p>
                <p><b>💡 Profile Fit:</b> {ai.get('economics_fit', '')}</p>
            </div>
            """
    else:
        body += "<p><i>No new Heidelberg area student roles found in the last 24 hours.</i></p>\n"

    # SECTION 2: Remote Germany
    body += "<h2 style='color: #2b580c; border-bottom: 2px solid #2b580c; margin-top: 25px;'>💻 Remote Germany Positions</h2>\n"
    if remote_jobs:
        for job in remote_jobs:
            ai = job.get("ai_info", {})
            body += f"""
            <div style="border-bottom: 1px solid #ddd; padding-bottom: 12px; margin-bottom: 15px;">
                <h3><a href="{job['url']}">{job['title']}</a> — {job['company']}</h3>
                <p><b>📍 Location:</b> {job['location']} | <b>Position:</b> {ai.get('role_type', 'Werkstudent')}</p>
                <p><b>📝 Job Summary:</b> {ai.get('description_summary', '')}</p>
                <p><b>💡 Profile Fit:</b> {ai.get('economics_fit', '')}</p>
            </div>
            """
    else:
        body += "<p><i>No new remote student roles found in the last 24 hours.</i></p>\n"

    try:
        resend.Emails.send({
            "from": "onboarding@resend.dev",
            "to": RECIPIENT_EMAIL,
            "subject": f"🎯 {total_found} New Werkstudent & Research Jobs (10:00 AM Update)",
            "html": body
        })
        print("✅ Daily email digest successfully sent via Resend!")
    except Exception as e:
        print(f"❌ Email sending error: {e}")

def job_pipeline():
    print(f"\n🚀 Execution started at: {datetime.datetime.now()}")
    local_jobs, remote_jobs = fetch_jobs()
    send_daily_email(local_jobs, remote_jobs)

if __name__ == "__main__":
    job_pipeline()
    
    schedule.every().day.at("10:00").do(job_pipeline)
    while True:
        schedule.run_pending()
        time.sleep(60)