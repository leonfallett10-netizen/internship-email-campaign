"""Email generation engine using Jinja2 templates."""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import (
    Profile, Company, Contact, Role, Lead, EmailMessage,
    Tone, Length, CampaignType, Database
)


class EmailGenerator:
    """Generates personalized outreach emails from templates."""

    # Sequence timing (days from initial send)
    SEQUENCE_DAYS = {
        0: 0,   # Initial email
        1: 4,   # Follow-up 1
        2: 10,  # Follow-up 2
        3: 18,  # Final nudge
    }

    def __init__(self, templates_dir: str = None):
        if templates_dir is None:
            # Default to templates directory relative to this file
            templates_dir = Path(__file__).parent.parent / "templates"

        self.templates_dir = Path(templates_dir)
        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_dir)),
            autoescape=select_autoescape(['html', 'xml']),
            trim_blocks=True,
            lstrip_blocks=True
        )

    def _get_template_name(self, campaign_type: str, step: int) -> str:
        """Get the appropriate template file for campaign type and step."""
        if step == 0:
            return f"{campaign_type}_step0.j2"
        else:
            return f"{campaign_type}_followups.j2"

    def _prepare_context(
        self,
        profile: Profile,
        company: Company,
        contact: Optional[Contact],
        role: Optional[Role],
        lead: Lead,
        tone: str,
        length: str,
        campaign_type: str,
        step: int,
        new_update: str = ""
    ) -> dict:
        """Prepare template context from all data sources."""

        # Get portfolio links (cap to 2)
        links = profile.portfolio_links or {}
        linkedin_url = links.get("linkedin", "")
        github_url = links.get("github", "")
        website_url = links.get("website", "")

        # Get top projects (up to 2)
        projects = profile.top_projects or []
        top_project = projects[0] if len(projects) > 0 else None
        second_project = projects[1] if len(projects) > 1 else None

        # Skills summary (first 3-4 skills)
        skills = profile.key_skills or []
        if len(skills) > 4:
            skills_summary = ", ".join(skills[:3]) + f", and {skills[3]}"
        elif len(skills) > 1:
            skills_summary = ", ".join(skills[:-1]) + f" and {skills[-1]}"
        elif skills:
            skills_summary = skills[0]
        else:
            skills_summary = "software development"

        # Contact info
        contact_name = contact.name if contact else ""
        contact_title = contact.title if contact else ""
        contact_email = contact.email if contact else ""

        # Role info
        role_title = role.title if role else "internship"
        role_team = role.team if role else ""
        job_id = role.job_id if role else ""
        job_link = role.job_link if role else ""

        # Hook (from lead or generate neutral one)
        hook = lead.hook if lead.hook else ""

        return {
            # Profile
            "profile_name": profile.name,
            "profile_school": profile.school,
            "profile_major": profile.major,
            "profile_grad_date": profile.grad_date,
            "profile_location": profile.location,
            "profile_value_prop": profile.short_value_prop,
            "profile_email": profile.email,
            "profile_phone": profile.phone,

            # Skills & Projects
            "skills_summary": skills_summary,
            "key_skills": skills,
            "top_project": top_project,
            "second_project": second_project,

            # Links
            "linkedin_url": linkedin_url,
            "github_url": github_url,
            "website_url": website_url,

            # Company
            "company_name": company.name,
            "company_industry": company.industry,
            "careers_url": company.careers_url,

            # Contact
            "contact_name": contact_name,
            "contact_title": contact_title,
            "contact_email": contact_email,

            # Role
            "role_title": role_title,
            "role_team": role_team,
            "job_id": job_id,
            "job_link": job_link,

            # Campaign settings
            "tone": tone,
            "length": length,
            "campaign_type": campaign_type,
            "step": step,
            "hook": hook,

            # Follow-up specific
            "new_update": new_update,

            # Connection context (for referral asks)
            "connection_context": "",  # Can be set if there's a shared connection
        }

    def _generate_version_hash(self, subject: str, body: str) -> str:
        """Generate a hash for version tracking."""
        content = f"{subject}|{body}"
        return hashlib.md5(content.encode()).hexdigest()[:8]

    def generate_subjects(
        self,
        profile: Profile,
        company: Company,
        role: Optional[Role],
        campaign_type: str,
        step: int
    ) -> List[str]:
        """Generate subject line options for an email."""
        try:
            template = self.env.get_template("subject_lines.j2")
        except Exception:
            # Fallback subjects if template fails
            return self._fallback_subjects(company.name, role, step)

        context = {
            "profile_school": profile.school,
            "profile_major": profile.major,
            "profile_name": profile.name,
            "company_name": company.name,
            "role_title": role.title if role else "Internship",
            "job_id": role.job_id if role else "",
            "campaign_type": campaign_type,
            "step": step,
        }

        rendered = template.render(**context)

        # Parse the rendered subjects (each starts with "- ")
        subjects = []
        for line in rendered.strip().split("\n"):
            line = line.strip()
            if line.startswith("- "):
                subjects.append(line[2:].strip())

        return subjects if subjects else self._fallback_subjects(company.name, role, step)

    def _fallback_subjects(self, company_name: str, role: Optional[Role], step: int) -> List[str]:
        """Fallback subject lines if template fails."""
        role_title = role.title if role else "Internship"
        if step == 0:
            return [
                f"{role_title} Opportunity at {company_name}",
                f"Quick Question - {role_title}",
                f"Interest in {company_name}",
                f"{role_title}?",
                "Quick Question"
            ]
        else:
            return [
                f"Following Up - {role_title}",
                f"Re: {role_title} at {company_name}",
                "Checking In",
                "Quick Follow-up",
                f"{role_title}?"
            ]

    def generate_body(
        self,
        profile: Profile,
        company: Company,
        contact: Optional[Contact],
        role: Optional[Role],
        lead: Lead,
        tone: str,
        length: str,
        campaign_type: str,
        step: int,
        new_update: str = ""
    ) -> str:
        """Generate email body from template."""
        template_name = self._get_template_name(campaign_type, step)

        try:
            template = self.env.get_template(template_name)
        except Exception as e:
            raise ValueError(f"Template not found: {template_name}. Error: {e}")

        context = self._prepare_context(
            profile, company, contact, role, lead,
            tone, length, campaign_type, step, new_update
        )

        body = template.render(**context)

        # Clean up extra whitespace
        body = re.sub(r'\n{3,}', '\n\n', body)
        body = body.strip()

        return body

    def generate_email(
        self,
        profile: Profile,
        company: Company,
        contact: Optional[Contact],
        role: Optional[Role],
        lead: Lead,
        tone: str,
        length: str,
        campaign_type: str,
        step: int,
        new_update: str = ""
    ) -> Tuple[List[str], str, str]:
        """
        Generate a complete email (subjects and body).

        Returns:
            Tuple of (subject_options, body, version_hash)
        """
        subjects = self.generate_subjects(profile, company, role, campaign_type, step)
        body = self.generate_body(
            profile, company, contact, role, lead,
            tone, length, campaign_type, step, new_update
        )

        # Use first subject for hash
        version_hash = self._generate_version_hash(subjects[0], body)

        return subjects, body, version_hash

    def generate_all_variants(
        self,
        profile: Profile,
        company: Company,
        contact: Optional[Contact],
        role: Optional[Role],
        lead: Lead,
        campaign_type: str,
        step: int,
        tones: List[str] = None,
        lengths: List[str] = None,
        new_update: str = ""
    ) -> List[dict]:
        """
        Generate all tone/length variants for an email.

        Returns:
            List of dicts with tone, length, subjects, body, version_hash
        """
        if tones is None:
            tones = [t.value for t in Tone]
        if lengths is None:
            lengths = [l.value for l in Length]

        variants = []
        for tone in tones:
            for length in lengths:
                subjects, body, version_hash = self.generate_email(
                    profile, company, contact, role, lead,
                    tone, length, campaign_type, step, new_update
                )
                variants.append({
                    "tone": tone,
                    "length": length,
                    "subjects": subjects,
                    "body": body,
                    "version_hash": version_hash
                })

        return variants

    def generate_sequence(
        self,
        profile: Profile,
        company: Company,
        contact: Optional[Contact],
        role: Optional[Role],
        lead: Lead,
        campaign_type: str,
        tone: str,
        length: str,
        updates: dict = None  # {step: "update text"}
    ) -> List[dict]:
        """
        Generate a full email sequence (steps 0-3).

        Returns:
            List of dicts with step, day, subjects, body, version_hash
        """
        if updates is None:
            updates = {}

        sequence = []
        for step in range(4):
            new_update = updates.get(step, "")
            subjects, body, version_hash = self.generate_email(
                profile, company, contact, role, lead,
                tone, length, campaign_type, step, new_update
            )
            sequence.append({
                "step": step,
                "day": self.SEQUENCE_DAYS[step],
                "subjects": subjects,
                "body": body,
                "version_hash": version_hash,
                "tone": tone,
                "length": length
            })

        return sequence


class EmailExporter:
    """Export generated emails to various formats."""

    def __init__(self, output_dir: str = "emails"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_single(
        self,
        lead_id: int,
        step: int,
        subjects: List[str],
        body: str,
        tone: str,
        length: str,
        version_hash: str,
        campaign_type: str = ""
    ) -> dict:
        """
        Export a single email to files.

        Returns:
            Dict with file paths
        """
        prefix = f"lead_{lead_id}_step_{step}_{tone}_{length}"

        # Subject file
        subject_file = self.output_dir / f"{prefix}_subject.txt"
        with open(subject_file, "w", encoding="utf-8") as f:
            f.write("\n".join(subjects))

        # Body file
        body_file = self.output_dir / f"{prefix}_body.txt"
        with open(body_file, "w", encoding="utf-8") as f:
            f.write(body)

        # JSON metadata
        json_file = self.output_dir / f"{prefix}_message.json"
        metadata = {
            "lead_id": lead_id,
            "step": step,
            "tone": tone,
            "length": length,
            "campaign_type": campaign_type,
            "subjects": subjects,
            "body": body,
            "version_hash": version_hash,
            "created_at": datetime.now().isoformat()
        }
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

        return {
            "subject_file": str(subject_file),
            "body_file": str(body_file),
            "json_file": str(json_file)
        }

    def export_variants(
        self,
        lead_id: int,
        step: int,
        variants: List[dict],
        campaign_type: str = ""
    ) -> List[dict]:
        """Export multiple variants for a lead/step."""
        exports = []
        for variant in variants:
            export = self.export_single(
                lead_id=lead_id,
                step=step,
                subjects=variant["subjects"],
                body=variant["body"],
                tone=variant["tone"],
                length=variant["length"],
                version_hash=variant["version_hash"],
                campaign_type=campaign_type
            )
            exports.append(export)
        return exports

    def export_to_csv(self, emails: List[dict], filename: str = "emails_export.csv"):
        """Export emails to a combined CSV file."""
        import csv

        csv_file = self.output_dir / filename
        fieldnames = [
            "lead_id", "step", "tone", "length", "campaign_type",
            "subject", "body", "version_hash", "created_at"
        ]

        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

            for email in emails:
                # Use first subject for CSV
                row = {
                    "lead_id": email.get("lead_id", ""),
                    "step": email.get("step", ""),
                    "tone": email.get("tone", ""),
                    "length": email.get("length", ""),
                    "campaign_type": email.get("campaign_type", ""),
                    "subject": email.get("subjects", [""])[0] if email.get("subjects") else "",
                    "body": email.get("body", ""),
                    "version_hash": email.get("version_hash", ""),
                    "created_at": email.get("created_at", datetime.now().isoformat())
                }
                writer.writerow(row)

        return str(csv_file)

    def export_sequence_to_json(self, lead_id: int, sequence: List[dict], filename: str = None):
        """Export a full sequence to JSON."""
        if filename is None:
            filename = f"lead_{lead_id}_sequence.json"

        json_file = self.output_dir / filename

        export_data = {
            "lead_id": lead_id,
            "created_at": datetime.now().isoformat(),
            "sequence": sequence
        }

        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2)

        return str(json_file)
