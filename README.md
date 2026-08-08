# Heidelberg Economics AI Job Search Agent

An automated AI agent designed for M.Sc. Macroeconomics students at Heidelberg University to aggregate, evaluate, and digest relevant student positions (*Werkstudent*, *Research Assistant / HiWi*, *Internship*, *Data Analyst*) in Heidelberg and within a 40 km radius (Mannheim, Ludwigshafen, Walldorf, Schwetzingen) plus Remote Germany.

## Features
- **Geographic Radius Filtering:** Filters job postings in Heidelberg, Mannheim, Walldorf, and surrounding regions.
- **Gemini AI Qualification:** Uses Google Gemini LLM to evaluate relevance for Economics & Data profiles and generates customized application pitches.
- **De-duplication:** Tracks previously seen postings via `seen_jobs.json` to prevent repeat notifications.
- **Automated Email Notifications:** Sends daily summaries directly via Resend API.
- **GitHub Actions Integration:** Scheduled daily cloud execution at 20:00 CEST.

## Local Setup Instructions
1. **Clone the repository:**
   ```bash
   git clone [https://github.com/Saadkhalil413/job-agent-for-saad.git](https://github.com/Saadkhalil413/job-agent-for-saad.git)
   cd job-agent-for-saad
   * Maintained by Saad Khalil