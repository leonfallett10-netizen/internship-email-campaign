"""Command-line interface for the email campaign tool."""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

from .models import (
    Database, Profile, Company, Contact, Role, Lead, EmailMessage,
    CampaignType, Tone, Length
)
from .generator import EmailGenerator, EmailExporter
from .linter import EmailLinter, lint_email

app = typer.Typer(
    name="campaign",
    help="Email campaign generator and tracker for internship outreach",
    add_completion=False
)
console = Console()

# Default database path
DEFAULT_DB = "campaign.db"


def get_db(db_path: str = DEFAULT_DB) -> Database:
    """Get database instance."""
    return Database(db_path)


@app.command("init-profile")
def init_profile(
    from_json: Path = typer.Option(..., "--from-json", help="Path to profile JSON file"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Initialize your profile from a JSON file."""
    if not from_json.exists():
        console.print(f"[red]Error: File not found: {from_json}[/red]")
        raise typer.Exit(1)

    try:
        profile = Profile.from_json(from_json)
    except Exception as e:
        console.print(f"[red]Error parsing profile JSON: {e}[/red]")
        raise typer.Exit(1)

    db = get_db(db_path)
    profile_id = db.save_profile(profile)
    db.close()

    console.print(f"[green]Profile initialized successfully![/green]")
    console.print(f"  Name: {profile.name}")
    console.print(f"  School: {profile.school}")
    console.print(f"  Major: {profile.major}")
    console.print(f"  Graduating: {profile.grad_date}")
    console.print(f"  Skills: {', '.join(profile.key_skills[:5])}")


@app.command("add-lead")
def add_lead(
    company: str = typer.Option(..., "--company", help="Company name"),
    role: str = typer.Option(None, "--role", help="Role title"),
    team: str = typer.Option(None, "--team", help="Team name"),
    contact: str = typer.Option(None, "--contact", help="Contact name"),
    email: str = typer.Option(None, "--email", help="Contact email"),
    title: str = typer.Option(None, "--title", help="Contact title"),
    linkedin: str = typer.Option(None, "--linkedin", help="Contact LinkedIn URL"),
    job_id: str = typer.Option(None, "--job-id", help="Job ID"),
    job_link: str = typer.Option(None, "--job-link", help="Job posting URL"),
    industry: str = typer.Option(None, "--industry", help="Company industry"),
    hook: str = typer.Option(None, "--hook", help="Custom hook/reason for interest"),
    relationship: str = typer.Option("cold", "--relationship", help="Relationship strength (cold/warm)"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Add a new lead to track."""
    db = get_db(db_path)

    # Create or get company
    company_obj = Company(name=company, industry=industry or "")
    company_id = db.add_company(company_obj)

    # Create contact if provided
    contact_id = None
    if contact:
        contact_obj = Contact(
            name=contact,
            email=email or "",
            title=title or "",
            linkedin_url=linkedin or "",
            relationship_strength=relationship,
            company_id=company_id
        )
        contact_id = db.add_contact(contact_obj)

    # Create role if provided
    role_id = None
    if role:
        role_obj = Role(
            title=role,
            team=team or "",
            job_id=job_id or "",
            job_link=job_link or "",
            company_id=company_id
        )
        role_id = db.add_role(role_obj)

    # Create lead
    lead_obj = Lead(
        company_id=company_id,
        contact_id=contact_id,
        role_id=role_id,
        hook=hook or ""
    )
    lead_id = db.add_lead(lead_obj)
    db.close()

    console.print(f"[green]Lead added successfully![/green]")
    console.print(f"  Lead ID: {lead_id}")
    console.print(f"  Company: {company}")
    if role:
        console.print(f"  Role: {role}")
    if contact:
        console.print(f"  Contact: {contact}")


@app.command("generate")
def generate(
    lead_id: int = typer.Option(..., "--lead-id", help="Lead ID to generate email for"),
    campaign: str = typer.Option(..., "--campaign", help="Campaign type: cold_recruiter, cold_hiring_manager, referral_ask, post_application"),
    tone: str = typer.Option(None, "--tone", help="Tone: professional, friendly, bold (or 'all')"),
    length: str = typer.Option(None, "--length", help="Length: short, medium, detailed (or 'all')"),
    step: int = typer.Option(0, "--step", help="Sequence step (0=initial, 1-3=follow-ups)"),
    out: Path = typer.Option("emails", "--out", help="Output directory"),
    update: str = typer.Option(None, "--update", help="New update to include in follow-up"),
    no_lint: bool = typer.Option(False, "--no-lint", help="Skip linting"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Generate email(s) for a lead."""
    db = get_db(db_path)

    # Get profile
    profile = db.get_profile()
    if not profile:
        console.print("[red]Error: No profile found. Run init-profile first.[/red]")
        db.close()
        raise typer.Exit(1)

    # Get lead info
    lead_info = db.get_lead_full_info(lead_id)
    if not lead_info:
        console.print(f"[red]Error: Lead {lead_id} not found.[/red]")
        db.close()
        raise typer.Exit(1)

    lead = lead_info["lead"]
    company = lead_info["company"]
    contact = lead_info["contact"]
    role_obj = lead_info["role"]

    # Validate campaign type
    try:
        CampaignType(campaign)
    except ValueError:
        console.print(f"[red]Error: Invalid campaign type: {campaign}[/red]")
        console.print("Valid options: cold_recruiter, cold_hiring_manager, referral_ask, post_application")
        db.close()
        raise typer.Exit(1)

    # Determine tones and lengths
    if tone == "all" or tone is None:
        tones = [t.value for t in Tone]
    else:
        tones = [tone]

    if length == "all" or length is None:
        lengths = [l.value for l in Length]
    else:
        lengths = [length]

    # Generate emails
    generator = EmailGenerator()
    exporter = EmailExporter(str(out))
    linter = EmailLinter()

    variants = generator.generate_all_variants(
        profile=profile,
        company=company,
        contact=contact,
        role=role_obj,
        lead=lead,
        campaign_type=campaign,
        step=step,
        tones=tones,
        lengths=lengths,
        new_update=update or ""
    )

    console.print(f"\n[bold]Generated {len(variants)} email variant(s)[/bold]\n")

    all_emails = []
    for i, variant in enumerate(variants, 1):
        console.print(f"[cyan]Variant {i}: {variant['tone']} / {variant['length']}[/cyan]")

        # Lint check
        if not no_lint:
            result = linter.lint(
                variant["body"],
                variant["tone"],
                variant["length"],
                profile.name
            )
            if result.passed:
                console.print("  [green]Lint: Passed[/green]")
            else:
                console.print("  [yellow]Lint: Warnings/Errors[/yellow]")
                for err in result.errors:
                    console.print(f"    [red]{err.code}: {err.message}[/red]")
                for warn in result.warnings[:2]:
                    console.print(f"    [yellow]{warn.code}: {warn.message}[/yellow]")

        # Export
        export = exporter.export_single(
            lead_id=lead_id,
            step=step,
            subjects=variant["subjects"],
            body=variant["body"],
            tone=variant["tone"],
            length=variant["length"],
            version_hash=variant["version_hash"],
            campaign_type=campaign
        )

        console.print(f"  Subject options: {len(variant['subjects'])}")
        console.print(f"    Best: {variant['subjects'][0]}")
        console.print(f"    Short: {variant['subjects'][-1]}")
        console.print(f"  Files: {export['json_file']}")
        console.print()

        # Save to database
        email_msg = EmailMessage(
            lead_id=lead_id,
            step_number=step,
            subject=variant["subjects"][0],
            body=variant["body"],
            tone=variant["tone"],
            length=variant["length"],
            campaign_type=campaign,
            version_hash=variant["version_hash"]
        )
        db.save_email(email_msg)

        all_emails.append({
            "lead_id": lead_id,
            "step": step,
            **variant
        })

    # Export combined CSV
    csv_file = exporter.export_to_csv(all_emails, f"lead_{lead_id}_step_{step}_all.csv")
    console.print(f"[green]Combined CSV: {csv_file}[/green]")

    db.close()


@app.command("generate-sequence")
def generate_sequence(
    lead_id: int = typer.Option(..., "--lead-id", help="Lead ID"),
    campaign: str = typer.Option(..., "--campaign", help="Campaign type"),
    tone: str = typer.Option("professional", "--tone", help="Tone"),
    length: str = typer.Option("medium", "--length", help="Length"),
    out: Path = typer.Option("emails", "--out", help="Output directory"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Generate a full email sequence (steps 0-3) for a lead."""
    db = get_db(db_path)

    # Get profile and lead info
    profile = db.get_profile()
    if not profile:
        console.print("[red]Error: No profile found.[/red]")
        db.close()
        raise typer.Exit(1)

    lead_info = db.get_lead_full_info(lead_id)
    if not lead_info:
        console.print(f"[red]Error: Lead {lead_id} not found.[/red]")
        db.close()
        raise typer.Exit(1)

    generator = EmailGenerator()
    exporter = EmailExporter(str(out))

    sequence = generator.generate_sequence(
        profile=profile,
        company=lead_info["company"],
        contact=lead_info["contact"],
        role=lead_info["role"],
        lead=lead_info["lead"],
        campaign_type=campaign,
        tone=tone,
        length=length
    )

    console.print(f"\n[bold]Generated sequence with {len(sequence)} emails[/bold]\n")

    for item in sequence:
        console.print(f"[cyan]Step {item['step']} (Day {item['day']})[/cyan]")
        console.print(f"  Subject: {item['subjects'][0]}")
        console.print(f"  Words: {len(item['body'].split())}")
        console.print()

        # Save to database
        email_msg = EmailMessage(
            lead_id=lead_id,
            step_number=item["step"],
            subject=item["subjects"][0],
            body=item["body"],
            tone=tone,
            length=length,
            campaign_type=campaign,
            version_hash=item["version_hash"]
        )
        db.save_email(email_msg)

    # Export sequence
    json_file = exporter.export_sequence_to_json(lead_id, sequence)
    console.print(f"[green]Sequence exported: {json_file}[/green]")

    db.close()


@app.command("plan")
def plan(
    status: str = typer.Option("new", "--status", help="Filter by status"),
    output: Path = typer.Option("plan.csv", "--output", help="Output CSV file"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Generate a sending plan with follow-up dates."""
    db = get_db(db_path)

    if status == "all":
        leads = db.get_all_leads()
    else:
        leads = db.get_leads_by_status(status)

    if not leads:
        console.print(f"[yellow]No leads found with status: {status}[/yellow]")
        db.close()
        return

    # Build plan data
    plan_data = []
    today = datetime.now().date()

    for lead in leads:
        company = db.get_company(lead.company_id)
        contact = db.get_contact(lead.contact_id) if lead.contact_id else None
        role = db.get_role(lead.role_id) if lead.role_id else None
        last_step = db.get_last_step_for_lead(lead.id)

        # Calculate next action
        if lead.status == "new":
            next_action = "Send initial email"
            next_step = 0
            next_date = today
        elif lead.status == "sent":
            next_step = last_step + 1 if last_step >= 0 else 1
            if next_step > 3:
                next_action = "Sequence complete"
                next_date = None
            else:
                days_offset = EmailGenerator.SEQUENCE_DAYS.get(next_step, 4)
                if lead.last_sent_date:
                    last_sent = datetime.fromisoformat(lead.last_sent_date).date()
                    next_date = last_sent + timedelta(days=days_offset)
                else:
                    next_date = today + timedelta(days=days_offset)
                next_action = f"Send follow-up {next_step}"
        else:
            next_action = f"Status: {lead.status}"
            next_step = None
            next_date = None

        plan_data.append({
            "lead_id": lead.id,
            "company": company.name if company else "",
            "role": role.title if role else "",
            "contact": contact.name if contact else "",
            "status": lead.status,
            "last_step": last_step,
            "next_action": next_action,
            "next_date": str(next_date) if next_date else "",
            "notes": lead.notes
        })

    # Display table
    table = Table(title=f"Campaign Plan ({len(plan_data)} leads)")
    table.add_column("ID", style="cyan")
    table.add_column("Company")
    table.add_column("Role")
    table.add_column("Contact")
    table.add_column("Status")
    table.add_column("Next Action")
    table.add_column("Next Date")

    for item in plan_data:
        table.add_row(
            str(item["lead_id"]),
            item["company"],
            item["role"],
            item["contact"],
            item["status"],
            item["next_action"],
            item["next_date"]
        )

    console.print(table)

    # Export to CSV
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=plan_data[0].keys())
        writer.writeheader()
        writer.writerows(plan_data)

    console.print(f"\n[green]Plan exported to: {output}[/green]")
    db.close()


@app.command("log-send")
def log_send(
    lead_id: int = typer.Option(..., "--lead-id", help="Lead ID"),
    step: int = typer.Option(..., "--step", help="Step number sent"),
    date: str = typer.Option(None, "--date", help="Send date (YYYY-MM-DD)"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Log that an email was sent."""
    db = get_db(db_path)

    lead = db.get_lead(lead_id)
    if not lead:
        console.print(f"[red]Error: Lead {lead_id} not found.[/red]")
        db.close()
        raise typer.Exit(1)

    # Update lead
    send_date = date or datetime.now().date().isoformat()
    lead.status = "sent"
    lead.last_sent_date = send_date

    # Calculate next follow-up
    next_step = step + 1
    if next_step <= 3:
        days_offset = EmailGenerator.SEQUENCE_DAYS.get(next_step, 4)
        next_date = datetime.fromisoformat(send_date).date() + timedelta(days=days_offset)
        lead.next_follow_up_date = next_date.isoformat()
    else:
        lead.next_follow_up_date = None

    db.update_lead(lead)
    db.close()

    console.print(f"[green]Logged send for lead {lead_id}, step {step}[/green]")
    console.print(f"  Status: sent")
    console.print(f"  Date: {send_date}")
    if lead.next_follow_up_date:
        console.print(f"  Next follow-up: {lead.next_follow_up_date}")


@app.command("log-reply")
def log_reply(
    lead_id: int = typer.Option(..., "--lead-id", help="Lead ID"),
    outcome: str = typer.Option(..., "--outcome", help="Outcome: replied, booked, rejected, ghosted"),
    notes: str = typer.Option(None, "--notes", help="Additional notes"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Log a response/outcome for a lead."""
    db = get_db(db_path)

    lead = db.get_lead(lead_id)
    if not lead:
        console.print(f"[red]Error: Lead {lead_id} not found.[/red]")
        db.close()
        raise typer.Exit(1)

    valid_outcomes = ["replied", "booked", "rejected", "ghosted"]
    if outcome not in valid_outcomes:
        console.print(f"[red]Error: Invalid outcome. Use: {', '.join(valid_outcomes)}[/red]")
        db.close()
        raise typer.Exit(1)

    lead.status = outcome
    if notes:
        lead.notes = (lead.notes + "\n" + notes).strip() if lead.notes else notes

    # Clear follow-up if terminal status
    if outcome in ["booked", "rejected"]:
        lead.next_follow_up_date = None

    db.update_lead(lead)
    db.close()

    console.print(f"[green]Logged outcome for lead {lead_id}: {outcome}[/green]")
    if notes:
        console.print(f"  Notes: {notes}")


@app.command("list")
def list_leads(
    status: str = typer.Option(None, "--status", help="Filter by status"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """List leads."""
    db = get_db(db_path)

    if status:
        leads = db.get_leads_by_status(status)
    else:
        leads = db.get_all_leads()

    if not leads:
        console.print("[yellow]No leads found.[/yellow]")
        db.close()
        return

    table = Table(title=f"Leads ({len(leads)} total)")
    table.add_column("ID", style="cyan")
    table.add_column("Company")
    table.add_column("Role")
    table.add_column("Contact")
    table.add_column("Status")
    table.add_column("Last Sent")
    table.add_column("Next Follow-up")

    for lead in leads:
        company = db.get_company(lead.company_id)
        contact = db.get_contact(lead.contact_id) if lead.contact_id else None
        role = db.get_role(lead.role_id) if lead.role_id else None

        table.add_row(
            str(lead.id),
            company.name if company else "-",
            role.title if role else "-",
            contact.name if contact else "-",
            lead.status,
            lead.last_sent_date or "-",
            lead.next_follow_up_date or "-"
        )

    console.print(table)
    db.close()


@app.command("show")
def show_lead(
    lead_id: int = typer.Option(..., "--lead-id", help="Lead ID to show"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Show detailed information about a lead."""
    db = get_db(db_path)

    lead_info = db.get_lead_full_info(lead_id)
    if not lead_info:
        console.print(f"[red]Error: Lead {lead_id} not found.[/red]")
        db.close()
        raise typer.Exit(1)

    lead = lead_info["lead"]
    company = lead_info["company"]
    contact = lead_info["contact"]
    role = lead_info["role"]

    console.print(Panel(f"[bold]Lead #{lead_id}[/bold]"))

    console.print(f"\n[cyan]Company[/cyan]")
    console.print(f"  Name: {company.name}")
    if company.industry:
        console.print(f"  Industry: {company.industry}")
    if company.careers_url:
        console.print(f"  Careers URL: {company.careers_url}")

    if role:
        console.print(f"\n[cyan]Role[/cyan]")
        console.print(f"  Title: {role.title}")
        if role.team:
            console.print(f"  Team: {role.team}")
        if role.job_id:
            console.print(f"  Job ID: {role.job_id}")
        if role.job_link:
            console.print(f"  Link: {role.job_link}")

    if contact:
        console.print(f"\n[cyan]Contact[/cyan]")
        console.print(f"  Name: {contact.name}")
        if contact.title:
            console.print(f"  Title: {contact.title}")
        if contact.email:
            console.print(f"  Email: {contact.email}")
        if contact.linkedin_url:
            console.print(f"  LinkedIn: {contact.linkedin_url}")
        console.print(f"  Relationship: {contact.relationship_strength}")

    console.print(f"\n[cyan]Status[/cyan]")
    console.print(f"  Current: {lead.status}")
    if lead.last_sent_date:
        console.print(f"  Last sent: {lead.last_sent_date}")
    if lead.next_follow_up_date:
        console.print(f"  Next follow-up: {lead.next_follow_up_date}")
    if lead.hook:
        console.print(f"  Hook: {lead.hook}")
    if lead.notes:
        console.print(f"  Notes: {lead.notes}")

    # Show email history
    emails = db.get_emails_for_lead(lead_id)
    if emails:
        console.print(f"\n[cyan]Email History[/cyan]")
        for email in emails:
            console.print(f"  Step {email.step_number}: {email.tone}/{email.length} - {email.created_at[:10]}")

    db.close()


@app.command("export")
def export(
    format: str = typer.Option("csv", "--format", help="Export format: csv, json"),
    out: Path = typer.Option("leads_export", "--out", help="Output file (without extension)"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Export all leads to CSV or JSON."""
    db = get_db(db_path)
    leads = db.get_all_leads()

    if not leads:
        console.print("[yellow]No leads to export.[/yellow]")
        db.close()
        return

    export_data = []
    for lead in leads:
        company = db.get_company(lead.company_id)
        contact = db.get_contact(lead.contact_id) if lead.contact_id else None
        role = db.get_role(lead.role_id) if lead.role_id else None

        export_data.append({
            "lead_id": lead.id,
            "company_name": company.name if company else "",
            "company_industry": company.industry if company else "",
            "role_title": role.title if role else "",
            "role_team": role.team if role else "",
            "job_id": role.job_id if role else "",
            "job_link": role.job_link if role else "",
            "contact_name": contact.name if contact else "",
            "contact_title": contact.title if contact else "",
            "contact_email": contact.email if contact else "",
            "contact_linkedin": contact.linkedin_url if contact else "",
            "relationship": contact.relationship_strength if contact else "",
            "status": lead.status,
            "last_sent_date": lead.last_sent_date or "",
            "next_follow_up_date": lead.next_follow_up_date or "",
            "hook": lead.hook,
            "notes": lead.notes
        })

    if format == "csv":
        output_file = Path(str(out) + ".csv")
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=export_data[0].keys())
            writer.writeheader()
            writer.writerows(export_data)
    else:
        output_file = Path(str(out) + ".json")
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2)

    console.print(f"[green]Exported {len(export_data)} leads to: {output_file}[/green]")
    db.close()


@app.command("import-leads")
def import_leads(
    from_json: Path = typer.Option(..., "--from-json", help="Path to leads JSON file"),
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Import leads from a JSON file."""
    if not from_json.exists():
        console.print(f"[red]Error: File not found: {from_json}[/red]")
        raise typer.Exit(1)

    with open(from_json, "r", encoding="utf-8") as f:
        leads_data = json.load(f)

    if not isinstance(leads_data, list):
        leads_data = [leads_data]

    db = get_db(db_path)
    count = 0

    for item in leads_data:
        # Create company
        company = Company(
            name=item.get("company", "Unknown"),
            industry=item.get("industry", "")
        )
        company_id = db.add_company(company)

        # Create contact if provided
        contact_id = None
        if item.get("contact_name"):
            contact = Contact(
                name=item["contact_name"],
                email=item.get("contact_email", ""),
                title=item.get("contact_title", ""),
                linkedin_url=item.get("contact_linkedin", ""),
                relationship_strength=item.get("relationship", "cold"),
                company_id=company_id
            )
            contact_id = db.add_contact(contact)

        # Create role if provided
        role_id = None
        if item.get("role"):
            role = Role(
                title=item["role"],
                team=item.get("team", ""),
                job_id=item.get("job_id", ""),
                job_link=item.get("job_link", ""),
                company_id=company_id
            )
            role_id = db.add_role(role)

        # Create lead
        lead = Lead(
            company_id=company_id,
            contact_id=contact_id,
            role_id=role_id,
            hook=item.get("hook", "")
        )
        db.add_lead(lead)
        count += 1

    console.print(f"[green]Imported {count} leads successfully![/green]")
    db.close()


@app.command("lint")
def lint_cmd(
    file: Path = typer.Option(None, "--file", help="Path to email body file"),
    text: str = typer.Option(None, "--text", help="Email body text"),
    tone: str = typer.Option("professional", "--tone", help="Tone setting"),
    length: str = typer.Option("medium", "--length", help="Length setting"),
    name: str = typer.Option("", "--name", help="Sender name for sign-off check")
):
    """Lint an email for style issues."""
    if file:
        with open(file, "r", encoding="utf-8") as f:
            body = f.read()
    elif text:
        body = text
    else:
        console.print("[red]Error: Provide --file or --text[/red]")
        raise typer.Exit(1)

    result = lint_email(body, tone, length, name)
    linter = EmailLinter()

    console.print(linter.format_result(result))


@app.command("stats")
def stats(
    db_path: str = typer.Option(DEFAULT_DB, "--db", help="Database path")
):
    """Show campaign statistics."""
    db = get_db(db_path)
    leads = db.get_all_leads()

    if not leads:
        console.print("[yellow]No leads found.[/yellow]")
        db.close()
        return

    # Count by status
    status_counts = {}
    for lead in leads:
        status_counts[lead.status] = status_counts.get(lead.status, 0) + 1

    console.print(Panel("[bold]Campaign Statistics[/bold]"))
    console.print(f"\nTotal Leads: {len(leads)}")
    console.print("\nBy Status:")
    for status, count in sorted(status_counts.items()):
        pct = (count / len(leads)) * 100
        console.print(f"  {status}: {count} ({pct:.1f}%)")

    # Response rate
    responded = status_counts.get("replied", 0) + status_counts.get("booked", 0)
    sent = status_counts.get("sent", 0) + responded + status_counts.get("ghosted", 0) + status_counts.get("rejected", 0)
    if sent > 0:
        response_rate = (responded / sent) * 100
        console.print(f"\nResponse Rate: {response_rate:.1f}%")

    # Upcoming follow-ups
    upcoming = db.get_leads_needing_followup()
    if upcoming:
        console.print(f"\nLeads Needing Follow-up: {len(upcoming)}")

    db.close()


def main():
    """Main entry point."""
    app()


if __name__ == "__main__":
    main()
