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

# Preferred Regional Companies & Locations (Rhine-Neckar Area)
LOCAL_LOCATIONS = [
    "heidelberg", "mannheim", "walldorf", "ludwigshafen", 
    "weinheim", "schwetzingen", "eppelheim", "wiesloch", "leimen"
]

TARGET_KEYWORDS = [
    "werkstudent", "working student", "hiwi", "research assistant", 
    "wissenschaftliche hilfskraft", "intern", "internship", "economics", "data"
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
    """Uses Gemini to summarize the role and verify fit for an M.Sc. Economics student."""
    if not client:
        return {"relevant": True, "summary": "AI skipped (No API Key).", "role_type": "Student Role"}

    prompt = f"""
    You are a career counselor for an M.Sc. Macroeconomics student at Heidelberg University.
    Analyze this job opening:
    - Title: {title}
    - Company: {company}
    - Location: {location}
    - Description: {description[:1000]}

    Evaluate if this is a student position (Werkstudent, Working Student, HiWi, Research Assistant, Internship) 
    related to Economics, Finance, Data Analysis, Business, Quantitative Research, or Policy.

    Respond in EXACT JSON format:
    {{
        "relevant": true/false,
        "role_type": "Werkstudent / Research Assistant / Internship / Other",
        "description_summary": "A concise 2-sentence summary of what this job involves and the main tasks.",
        "economics_fit": "1 sentence explaining why it fits an economics background."
    }}
    """
    try:
        # Updated to the latest stable model endpoint
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = response.text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception as e:
        return {
            "relevant": True, 
            "role_type": "Student Role", 
            "description_summary": "Summary unavailable.", 
            "economics_fit": f"Parse fallback: {e}"
        }

def fetch_jobs():
    seen_jobs = load_seen_jobs()
    local_matches = []
    remote_matches = []
    
    print("🔎 Searching active job feeds for Student/Werkstudent positions...")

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

                # Filter strictly for student roles matching keywords
                is_student_role = any(kw in title_lower for kw in TARGET_KEYWORDS)
                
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
                        
                        # Categorize into Local (Heidelberg area) vs Remote
                        if any(loc in location for loc in LOCAL_LOCATIONS):
                            local_matches.append(job_data)
                        elif "remote" in location or "deutschland" in location:
                            remote_matches.append(job_data)
                            
                        seen_jobs.add(job_id)
    except Exception as e:
        print(f"❌ Network/Fetch error: {e}")

    save_seen_jobs(seen_jobs)
    return local_matches, remote_matches

def send_daily_email(local_jobs, remote_jobs):
    total_found = len(local_jobs) + len(remote_jobs)
    if total_found == 0:
        print("ℹ️ No new relevant student positions found in this run.")
        return

    body = f"<h2>🎯 Daily Economics Student Job Digest ({total_found} New Roles)</h2>\n"

    # SECTION 1: Local Positions (Heidelberg, Mannheim, Walldorf, SAP, BASF, etc.)
    body += "<h2 style='color: #1a5f7a; border-bottom: 2px solid #1a5f7a;'>📍 Heidelberg & Rhine-Neckar Area Positions</h2>\n"
    if local_jobs:
        for job in local_jobs:
            ai = job.get("ai_info", {})
            body += f"""
            <div style="border-bottom: 1px solid #ddd; padding-bottom: 12px; margin-bottom: 15px;">
                <h3><a href="{job['url']}">{job['title']}</a> — {job['company']}</h3>
                <p><b>📍 Location:</b> {job['location']} | <b>Type:</b> {ai.get('role_type', 'Werkstudent')}</p>
                <p><b>📝 Description:</b> {ai.get('description_summary', '')}</p>
                <p><b>💡 Economics Fit:</b> {ai.get('economics_fit', '')}</p>
            </div>
            """
    else:
        body += "<p><i>No new local positions found in the last 24 hours.</i></p>\n"

    # SECTION 2: Remote Positions (Germany)
    body += "<h2 style='color: #2b580c; border-bottom: 2px solid #2b580c; margin-top: 30px;'>💻 Remote Germany Positions</h2>\n"
    if remote_jobs:
        for job in remote_jobs:
            ai = job.get("ai_info", {})
            body += f"""
            <div style="border-bottom: 1px solid #ddd; padding-bottom: 12px; margin-bottom: 15px;">
                <h3><a href="{job['url']}">{job['title']}</a> — {job['company']}</h3>
                <p><b>📍 Location:</b> {job['location']} | <b>Type:</b> {ai.get('role_type', 'Werkstudent')}</p>
                <p><b>📝 Description:</b> {ai.get('description_summary', '')}</p>
                <p><b>💡 Economics Fit:</b> {ai.get('economics_fit', '')}</p>
            </div>
            """
    else:
        body += "<p><i>No new remote positions found in the last 24 hours.</i></p>\n"

    try:
        r = resend.Emails.send({
            "from": "onboarding@resend.dev",
            "to": RECIPIENT_EMAIL,
            "subject": f"🎯 {total_found} New Werkstudent & Research Jobs (Heidelberg & Remote)",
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