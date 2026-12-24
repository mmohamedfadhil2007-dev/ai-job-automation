import html
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

app = FastAPI(title="Mock Job Portal", version="0.1.0")

MOCK_JOBS = [
    {
        "id": "mock_001",
        "source": "mock_portal",
        "title": "Python Backend Developer",
        "company": "Acme Labs",
        "location": "Remote",
        "work_mode": "remote",
        "apply_url": "http://localhost:3001/jobs/mock_001",
        "apply_type": "mock_form",
        "jd_text": (
            "We are hiring a Python Backend Developer (0-2 years) to build REST APIs "
            "using FastAPI and PostgreSQL. Must-have skills: Python, FastAPI, SQL, Redis. "
            "Nice to have: Docker, Git."
        ),
        "screening_questions": [
            "Why do you want to work here?",
            "What is your notice period?",
        ],
        "extra_form_questions": [
            {
                "question": "How many years of experience do you have with FastAPI?",
                "type": "text",
            }
        ],
    },
    {
        "id": "mock_002",
        "source": "mock_portal",
        "title": "Junior Data Analyst",
        "company": "InsightGrid",
        "location": "Chennai",
        "work_mode": "hybrid",
        "apply_url": "http://localhost:3001/jobs/mock_002",
        "apply_type": "mock_form",
        "jd_text": (
            "Looking for a Junior Data Analyst proficient in SQL, Python, Excel, "
            "and Power BI to build dashboards and clean datasets. 0-1 years experience."
        ),
        "screening_questions": [
            "Describe a SQL or Python project you completed.",
        ],
        "extra_form_questions": [],
    },
    {
        "id": "mock_003",
        "source": "mock_portal",
        "title": "Senior Java Architect",
        "company": "LegacyCorp",
        "location": "Mumbai",
        "work_mode": "onsite",
        "apply_url": "mailto:careers@legacycorp.example?subject=Java%20Architect",
        "apply_type": "email",
        "jd_text": (
            "Requires 10+ years of Java, Spring Boot, Kafka, Kubernetes, "
            "and enterprise microservices architecture."
        ),
        "screening_questions": [],
        "extra_form_questions": [],
    },
    {
        "id": "mock_004",
        "source": "mock_portal",
        "title": "FastAPI & SQL Intern",
        "company": "ByteForge",
        "location": "Bengaluru",
        "work_mode": "hybrid",
        "apply_url": "http://localhost:3001/jobs/mock_004",
        "apply_type": "mock_form",
        "jd_text": (
            "Join our backend team to build FastAPI endpoints, write PostgreSQL queries, "
            "and containerize services with Docker. Skills: Python, FastAPI, SQL, Docker, Git."
        ),
        "screening_questions": [
            "Share a backend project or API you have built.",
        ],
        "extra_form_questions": [
            {
                "question": "Are you available for an immediate start?",
                "type": "select",
                "options": ["Yes", "No", "Within 2 weeks"],
            }
        ],
    },
    {
        "id": "mock_005",
        "source": "mock_portal",
        "title": "Junior Backend Engineer (Python)",
        "company": "CloudNest",
        "location": "Remote",
        "work_mode": "remote",
        "apply_url": "http://localhost:3001/jobs/mock_005",
        "apply_type": "mock_form",
        "jd_text": (
            "Looking for a Junior Backend Engineer comfortable with Python, REST APIs, "
            "PostgreSQL, Docker, and automated testing with pytest. Remote friendly."
        ),
        "screening_questions": [
            "What is your expected CTC?",
        ],
        "extra_form_questions": [],
    },
]

SUBMISSIONS: list[dict] = []


def find_job(job_id: str) -> dict | None:
    for job in MOCK_JOBS:
        if job["id"] == job_id:
            return job
    return None


def public_job(job: dict) -> dict:
    return {k: v for k, v in job.items() if k != "extra_form_questions"}


@app.get("/api/jobs")
def list_mock_jobs():
    return [public_job(j) for j in MOCK_JOBS]


@app.get("/submissions")
def list_submissions():
    return SUBMISSIONS


@app.get("/", response_class=HTMLResponse)
def home():
    cards = []
    for job in MOCK_JOBS:
        badge = "Email Apply" if job["apply_type"] == "email" else "Mock Form"
        cards.append(
            f"""
            <div style="border:1px solid #d1d5db;border-radius:8px;padding:16px;margin-bottom:12px;">
              <div style="font-size:12px;color:#6b7280;">{html.escape(job["company"])} | {html.escape(job["location"])} | {badge}</div>
              <h2 style="margin:6px 0;"><a href="/jobs/{html.escape(job["id"])}">{html.escape(job["title"])}</a></h2>
              <p style="margin:6px 0;color:#374151;">{html.escape(job["jd_text"])}</p>
            </div>
            """
        )
    return f"""
    <!doctype html>
    <html>
    <head><meta charset="utf-8"><title>Mock Job Portal</title></head>
    <body style="font-family:sans-serif;max-width:760px;margin:32px auto;padding:0 16px;">
      <h1>Mock Job Portal</h1>
      <p style="color:#4b5563;">Local test board for Agent 1 & Agent 4.
        <a href="/api/jobs">JSON feed</a> | <a href="/submissions">Submissions ({len(SUBMISSIONS)})</a>
      </p>
      {''.join(cards)}
    </body>
    </html>
    """


@app.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_detail(job_id: str):
    job = find_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    if job["apply_type"] == "email":
        action_html = (
            f'<p>This role accepts email applications only: '
            f'<a href="{html.escape(job["apply_url"])}">{html.escape(job["apply_url"])}</a></p>'
        )
    else:
        q_fields = []
        for idx, q_text in enumerate(job["screening_questions"]):
            esc = html.escape(q_text, quote=True)
            q_fields.append(
                f'<label style="display:block;margin-top:12px;font-weight:600;" for="q_{idx}">{html.escape(q_text)}</label>'
                f'<textarea id="q_{idx}" name="q_{idx}" data-question="{esc}" rows="2" '
                f'style="width:100%;padding:8px;box-sizing:border-box;"></textarea>'
            )
        for idx, extra in enumerate(job["extra_form_questions"]):
            q_text = extra["question"]
            esc = html.escape(q_text, quote=True)
            if extra.get("type") == "select":
                opts = ['<option value="">-- Select --</option>']
                for opt in extra.get("options", []):
                    opts.append(f'<option value="{html.escape(opt, quote=True)}">{html.escape(opt)}</option>')
                control = (
                    f'<select id="extra_{idx}" name="extra_{idx}" data-question="{esc}" '
                    f'style="width:100%;padding:8px;">{"".join(opts)}</select>'
                )
            else:
                control = (
                    f'<input id="extra_{idx}" name="extra_{idx}" data-question="{esc}" type="text" '
                    f'style="width:100%;padding:8px;box-sizing:border-box;" />'
                )
            q_fields.append(
                f'<label style="display:block;margin-top:12px;font-weight:600;" for="extra_{idx}">{html.escape(q_text)}</label>'
                f'{control}'
            )

        action_html = f"""
        <form id="apply-form" data-job-id="{html.escape(job["id"], quote=True)}"
              style="border:1px solid #d1d5db;border-radius:8px;padding:16px;margin-top:16px;">
          <h3 style="margin-top:0;">Apply Now</h3>
          <label style="display:block;margin-top:8px;font-weight:600;" for="full_name">Full Name</label>
          <input id="full_name" name="full_name" type="text" required style="width:100%;padding:8px;box-sizing:border-box;" />

          <label style="display:block;margin-top:12px;font-weight:600;" for="email">Email</label>
          <input id="email" name="email" type="email" required style="width:100%;padding:8px;box-sizing:border-box;" />

          <label style="display:block;margin-top:12px;font-weight:600;" for="phone">Phone</label>
          <input id="phone" name="phone" type="text" style="width:100%;padding:8px;box-sizing:border-box;" />

          <label style="display:block;margin-top:12px;font-weight:600;" for="resume">Resume PDF</label>
          <input id="resume" name="resume" type="file" accept=".pdf" style="width:100%;" />

          <label style="display:block;margin-top:12px;font-weight:600;" for="cover_note">Cover Note</label>
          <textarea id="cover_note" name="cover_note" rows="4" style="width:100%;padding:8px;box-sizing:border-box;"></textarea>

          {''.join(q_fields)}

          <button type="submit" style="margin-top:16px;padding:10px 20px;background:#2563eb;color:white;border:none;border-radius:6px;cursor:pointer;">
            Submit Application
          </button>
        </form>
        <div id="confirmation" style="display:none;margin-top:16px;padding:12px;border-radius:6px;background:#dcfce7;color:#166534;font-weight:600;"></div>
        <script>
        const form = document.getElementById("apply-form");
        if (form) {{
          form.addEventListener("submit", async (e) => {{
            e.preventDefault();
            const answers = {{}};
            form.querySelectorAll("[data-question]").forEach((el) => {{
              answers[el.dataset.question] = el.value;
            }});
            const resumeInput = form.querySelector("#resume");
            const payload = {{
              full_name: form.querySelector("#full_name").value,
              email: form.querySelector("#email").value,
              phone: form.querySelector("#phone").value,
              cover_note: form.querySelector("#cover_note").value,
              resume_filename: resumeInput && resumeInput.files.length > 0 ? resumeInput.files[0].name : "",
              answers: answers
            }};
            const res = await fetch("/jobs/" + form.dataset.jobId + "/apply", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify(payload)
            }});
            const data = await res.json();
            const box = document.getElementById("confirmation");
            if (res.ok && data.ok) {{
              box.style.display = "block";
              box.textContent = "Application submitted! Confirmation ID: " + data.confirmation_id;
              form.querySelector("button[type=submit]").disabled = true;
            }} else {{
              box.style.display = "block";
              box.style.background = "#fee2e2";
              box.style.color = "#991b1b";
              box.textContent = "Submission failed: " + (data.detail || res.statusText);
            }}
          }});
        }}
        </script>
        """

    return f"""
    <!doctype html>
    <html>
    <head><meta charset="utf-8"><title>{html.escape(job["title"])}</title></head>
    <body style="font-family:sans-serif;max-width:720px;margin:32px auto;padding:0 16px;">
      <p><a href="/">? Back to jobs</a></p>
      <h1>{html.escape(job["title"])}</h1>
      <p style="color:#4b5563;">{html.escape(job["company"])} | {html.escape(job["location"])} | {html.escape(job["work_mode"])}</p>
      <p>{html.escape(job["jd_text"])}</p>
      {action_html}
    </body>
    </html>
    """


@app.post("/jobs/{job_id}/apply")
async def submit_application(job_id: str, request: Request):
    job = find_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["apply_type"] == "email":
        raise HTTPException(status_code=400, detail="This job requires email application")

    payload = await request.json()
    confirmation_id = f"SUB-{job_id.upper()}-{uuid.uuid4().hex[:6].upper()}"
    record = {
        "confirmation_id": confirmation_id,
        "job_id": job_id,
        "company": job["company"],
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "data": payload,
    }
    SUBMISSIONS.append(record)
    return {
        "ok": True,
        "confirmation_id": confirmation_id,
        "job_id": job_id,
        "company": job["company"],
        "submitted_at": record["submitted_at"],
    }
