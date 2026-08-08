import requests

def fetch_heidelberg_jobs():
    print("🔎 Searching for student/internship positions in Germany...")
    
    # Using an open API that permits automated queries
    url = "https://www.arbeitnow.com/api/job-board-api"
    
    try:
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            jobs = data.get("data", [])
            print(f"✅ Successfully fetched {len(jobs)} total active postings!\n")
            
            matches = 0
            for job in jobs:
                title = job.get("title", "")
                location = job.get("location", "")
                company = job.get("company_name", "")
                url = job.get("url", "")
                
                # Check for Heidelberg/Mannheim region or remote roles
                if any(city in location.lower() for city in ["heidelberg", "mannheim", "remote"]):
                    matches += 1
                    print(f"📌 {title}")
                    print(f"   Company: {company}")
                    print(f"   Location: {location}")
                    print(f"   Apply Link: {url}\n")
            
            if matches == 0:
                print("No direct Heidelberg/Mannheim/Remote matches in this batch. Printing top 3 general openings:")
                for job in jobs[:3]:
                    print(f"- {job['title']} at {job['company_name']} ({job['location']})")
                    
        else:
            print(f"⚠️ Failed to load page. Status Code: {response.status_code}")
            
    except Exception as e:
        print(f"❌ An error occurred: {e}")

if __name__ == "__main__":
    fetch_heidelberg_jobs()