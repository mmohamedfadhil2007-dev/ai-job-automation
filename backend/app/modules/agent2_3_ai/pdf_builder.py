import re
import unicodedata
from pathlib import Path

from fpdf import FPDF

from app.core.config import settings
from app.core.models import UserProfile
from app.modules.agent2_3_ai.schemas_internal import ApplicationContentOutput


def safe_text(value: str | None) -> str:
    if not value:
        return ""

    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2022": "-",
        "\u00a0": " ",
        "\u2026": "...",
    }

    for old, new in replacements.items():
        value = value.replace(old, new)

    value = unicodedata.normalize("NFKD", value)
    return value.encode("ascii", errors="ignore").decode("ascii")


def safe_filename(job_id: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", job_id)[:60]


def build_resume_pdf(
    profile: UserProfile,
    content: ApplicationContentOutput,
    job_id: str,
) -> str:

    configured_dir = Path(settings.RESUMES_OUTPUT_DIR)

    if configured_dir.is_absolute():
        output_dir = configured_dir
    else:
        output_dir = Path(".") / configured_dir

    output_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{safe_filename(job_id)}.pdf"
    output_path = output_dir / filename

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    def heading(text):
        pdf.set_font("Helvetica", "B", 13)
        pdf.multi_cell(
            pdf.epw,
            8,
            safe_text(text),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    def paragraph(text, font_size=10):
        pdf.set_font("Helvetica", size=font_size)
        pdf.multi_cell(
            pdf.epw,
            6,
            safe_text(text),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.set_font("Helvetica", "B", 18)
    pdf.multi_cell(
        pdf.epw,
        10,
        safe_text(profile.full_name or "Candidate"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    contact = [
        profile.email,
        profile.phone,
        profile.location,
    ]

    contact_line = " | ".join(
        safe_text(item) for item in contact if item
    )

    if contact_line:
        paragraph(contact_line, 9)

    if profile.target_role:
        pdf.ln(3)
        paragraph(profile.target_role, 11)

    pdf.ln(3)
    heading("Professional Summary")
    paragraph(content.tailored_summary)

    if content.tailored_bullets:
        pdf.ln(3)
        heading("Relevant Experience")

        for bullet in content.tailored_bullets:
            paragraph("- " + bullet)

    if profile.skills:
        pdf.ln(3)
        heading("Technical Skills")
        paragraph(", ".join(profile.skills))

    if profile.resume_text:
        pdf.ln(3)
        heading("Additional Resume Information")
        paragraph(profile.resume_text[:2500], 9)

    pdf.output(str(output_path))

    try:
        return output_path.resolve().relative_to(
            Path.cwd().resolve()
        ).as_posix()
    except ValueError:
        return output_path.as_posix()
