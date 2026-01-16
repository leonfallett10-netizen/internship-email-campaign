"""Data models and SQLite database layer."""

import sqlite3
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from pathlib import Path
from typing import Optional, List
from enum import Enum


class LeadStatus(str, Enum):
    NEW = "new"
    SENT = "sent"
    REPLIED = "replied"
    GHOSTED = "ghosted"
    BOOKED = "booked"
    REJECTED = "rejected"


class RelationshipStrength(str, Enum):
    COLD = "cold"
    WARM = "warm"


class Tone(str, Enum):
    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    BOLD = "bold"


class Length(str, Enum):
    SHORT = "short"
    MEDIUM = "medium"
    DETAILED = "detailed"


class CampaignType(str, Enum):
    COLD_RECRUITER = "cold_recruiter"
    COLD_HIRING_MANAGER = "cold_hiring_manager"
    REFERRAL_ASK = "referral_ask"
    POST_APPLICATION = "post_application"


@dataclass
class Profile:
    name: str
    school: str
    major: str
    grad_date: str
    location: str
    key_skills: List[str]
    portfolio_links: dict  # {"linkedin": ..., "github": ..., "website": ...}
    top_projects: List[dict]  # [{"name": ..., "description": ..., "metric": ...}]
    short_value_prop: str
    email: str = ""
    phone: str = ""
    id: Optional[int] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        return cls(**data)

    @classmethod
    def from_json(cls, path: Path) -> "Profile":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)


@dataclass
class Company:
    name: str
    industry: str = ""
    careers_url: str = ""
    notes: str = ""
    id: Optional[int] = None


@dataclass
class Contact:
    name: str
    title: str = ""
    email: str = ""
    linkedin_url: str = ""
    relationship_strength: str = "cold"
    company_id: Optional[int] = None
    id: Optional[int] = None


@dataclass
class Role:
    title: str
    team: str = ""
    job_id: str = ""
    job_link: str = ""
    requirements: str = ""
    company_id: Optional[int] = None
    id: Optional[int] = None


@dataclass
class Lead:
    company_id: int
    status: str = "new"
    contact_id: Optional[int] = None
    role_id: Optional[int] = None
    last_sent_date: Optional[str] = None
    next_follow_up_date: Optional[str] = None
    notes: str = ""
    hook: str = ""  # Custom hook for this lead
    id: Optional[int] = None


@dataclass
class EmailMessage:
    lead_id: int
    step_number: int
    subject: str
    body: str
    tone: str
    length: str
    campaign_type: str
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    version_hash: str = ""
    id: Optional[int] = None


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: str = "campaign.db"):
        self.db_path = db_path
        self.conn = None
        self._connect()
        self._create_tables()

    def _connect(self):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row

    def _create_tables(self):
        cursor = self.conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                school TEXT,
                major TEXT,
                grad_date TEXT,
                location TEXT,
                key_skills TEXT,
                portfolio_links TEXT,
                top_projects TEXT,
                short_value_prop TEXT,
                email TEXT,
                phone TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                industry TEXT,
                careers_url TEXT,
                notes TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                title TEXT,
                email TEXT,
                linkedin_url TEXT,
                relationship_strength TEXT DEFAULT 'cold',
                company_id INTEGER,
                FOREIGN KEY (company_id) REFERENCES companies(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                team TEXT,
                job_id TEXT,
                job_link TEXT,
                requirements TEXT,
                company_id INTEGER,
                FOREIGN KEY (company_id) REFERENCES companies(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company_id INTEGER NOT NULL,
                contact_id INTEGER,
                role_id INTEGER,
                status TEXT DEFAULT 'new',
                last_sent_date TEXT,
                next_follow_up_date TEXT,
                notes TEXT,
                hook TEXT,
                FOREIGN KEY (company_id) REFERENCES companies(id),
                FOREIGN KEY (contact_id) REFERENCES contacts(id),
                FOREIGN KEY (role_id) REFERENCES roles(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS email_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id INTEGER NOT NULL,
                step_number INTEGER NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                tone TEXT,
                length TEXT,
                campaign_type TEXT,
                created_at TEXT,
                version_hash TEXT,
                FOREIGN KEY (lead_id) REFERENCES leads(id)
            )
        """)

        self.conn.commit()

    def close(self):
        if self.conn:
            self.conn.close()

    # Profile methods
    def save_profile(self, profile: Profile) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO profiles
            (id, name, school, major, grad_date, location, key_skills,
             portfolio_links, top_projects, short_value_prop, email, phone)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            profile.id,
            profile.name,
            profile.school,
            profile.major,
            profile.grad_date,
            profile.location,
            json.dumps(profile.key_skills),
            json.dumps(profile.portfolio_links),
            json.dumps(profile.top_projects),
            profile.short_value_prop,
            profile.email,
            profile.phone
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_profile(self) -> Optional[Profile]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM profiles ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
        if row:
            return Profile(
                id=row["id"],
                name=row["name"],
                school=row["school"],
                major=row["major"],
                grad_date=row["grad_date"],
                location=row["location"],
                key_skills=json.loads(row["key_skills"] or "[]"),
                portfolio_links=json.loads(row["portfolio_links"] or "{}"),
                top_projects=json.loads(row["top_projects"] or "[]"),
                short_value_prop=row["short_value_prop"],
                email=row["email"],
                phone=row["phone"]
            )
        return None

    # Company methods
    def add_company(self, company: Company) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR IGNORE INTO companies (name, industry, careers_url, notes)
            VALUES (?, ?, ?, ?)
        """, (company.name, company.industry, company.careers_url, company.notes))
        self.conn.commit()

        # Get the ID (either new or existing)
        cursor.execute("SELECT id FROM companies WHERE name = ?", (company.name,))
        return cursor.fetchone()["id"]

    def get_company(self, company_id: int) -> Optional[Company]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM companies WHERE id = ?", (company_id,))
        row = cursor.fetchone()
        if row:
            return Company(
                id=row["id"],
                name=row["name"],
                industry=row["industry"] or "",
                careers_url=row["careers_url"] or "",
                notes=row["notes"] or ""
            )
        return None

    def get_company_by_name(self, name: str) -> Optional[Company]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM companies WHERE name = ?", (name,))
        row = cursor.fetchone()
        if row:
            return Company(
                id=row["id"],
                name=row["name"],
                industry=row["industry"] or "",
                careers_url=row["careers_url"] or "",
                notes=row["notes"] or ""
            )
        return None

    # Contact methods
    def add_contact(self, contact: Contact) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO contacts (name, title, email, linkedin_url, relationship_strength, company_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            contact.name, contact.title, contact.email,
            contact.linkedin_url, contact.relationship_strength, contact.company_id
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_contact(self, contact_id: int) -> Optional[Contact]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,))
        row = cursor.fetchone()
        if row:
            return Contact(
                id=row["id"],
                name=row["name"],
                title=row["title"] or "",
                email=row["email"] or "",
                linkedin_url=row["linkedin_url"] or "",
                relationship_strength=row["relationship_strength"] or "cold",
                company_id=row["company_id"]
            )
        return None

    # Role methods
    def add_role(self, role: Role) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO roles (title, team, job_id, job_link, requirements, company_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            role.title, role.team, role.job_id,
            role.job_link, role.requirements, role.company_id
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_role(self, role_id: int) -> Optional[Role]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM roles WHERE id = ?", (role_id,))
        row = cursor.fetchone()
        if row:
            return Role(
                id=row["id"],
                title=row["title"],
                team=row["team"] or "",
                job_id=row["job_id"] or "",
                job_link=row["job_link"] or "",
                requirements=row["requirements"] or "",
                company_id=row["company_id"]
            )
        return None

    # Lead methods
    def add_lead(self, lead: Lead) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO leads (company_id, contact_id, role_id, status,
                              last_sent_date, next_follow_up_date, notes, hook)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            lead.company_id, lead.contact_id, lead.role_id, lead.status,
            lead.last_sent_date, lead.next_follow_up_date, lead.notes, lead.hook
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_lead(self, lead_id: int) -> Optional[Lead]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE id = ?", (lead_id,))
        row = cursor.fetchone()
        if row:
            return Lead(
                id=row["id"],
                company_id=row["company_id"],
                contact_id=row["contact_id"],
                role_id=row["role_id"],
                status=row["status"] or "new",
                last_sent_date=row["last_sent_date"],
                next_follow_up_date=row["next_follow_up_date"],
                notes=row["notes"] or "",
                hook=row["hook"] or ""
            )
        return None

    def update_lead(self, lead: Lead):
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE leads SET
                company_id = ?, contact_id = ?, role_id = ?, status = ?,
                last_sent_date = ?, next_follow_up_date = ?, notes = ?, hook = ?
            WHERE id = ?
        """, (
            lead.company_id, lead.contact_id, lead.role_id, lead.status,
            lead.last_sent_date, lead.next_follow_up_date, lead.notes, lead.hook,
            lead.id
        ))
        self.conn.commit()

    def get_leads_by_status(self, status: str) -> List[Lead]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads WHERE status = ?", (status,))
        leads = []
        for row in cursor.fetchall():
            leads.append(Lead(
                id=row["id"],
                company_id=row["company_id"],
                contact_id=row["contact_id"],
                role_id=row["role_id"],
                status=row["status"] or "new",
                last_sent_date=row["last_sent_date"],
                next_follow_up_date=row["next_follow_up_date"],
                notes=row["notes"] or "",
                hook=row["hook"] or ""
            ))
        return leads

    def get_all_leads(self) -> List[Lead]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM leads")
        leads = []
        for row in cursor.fetchall():
            leads.append(Lead(
                id=row["id"],
                company_id=row["company_id"],
                contact_id=row["contact_id"],
                role_id=row["role_id"],
                status=row["status"] or "new",
                last_sent_date=row["last_sent_date"],
                next_follow_up_date=row["next_follow_up_date"],
                notes=row["notes"] or "",
                hook=row["hook"] or ""
            ))
        return leads

    def get_leads_needing_followup(self, as_of_date: str = None) -> List[Lead]:
        if as_of_date is None:
            as_of_date = date.today().isoformat()
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM leads
            WHERE next_follow_up_date <= ? AND status IN ('sent', 'new')
        """, (as_of_date,))
        leads = []
        for row in cursor.fetchall():
            leads.append(Lead(
                id=row["id"],
                company_id=row["company_id"],
                contact_id=row["contact_id"],
                role_id=row["role_id"],
                status=row["status"] or "new",
                last_sent_date=row["last_sent_date"],
                next_follow_up_date=row["next_follow_up_date"],
                notes=row["notes"] or "",
                hook=row["hook"] or ""
            ))
        return leads

    # Email message methods
    def save_email(self, email: EmailMessage) -> int:
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO email_messages
            (lead_id, step_number, subject, body, tone, length, campaign_type, created_at, version_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            email.lead_id, email.step_number, email.subject, email.body,
            email.tone, email.length, email.campaign_type, email.created_at, email.version_hash
        ))
        self.conn.commit()
        return cursor.lastrowid

    def get_emails_for_lead(self, lead_id: int) -> List[EmailMessage]:
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT * FROM email_messages WHERE lead_id = ? ORDER BY step_number, created_at",
            (lead_id,)
        )
        emails = []
        for row in cursor.fetchall():
            emails.append(EmailMessage(
                id=row["id"],
                lead_id=row["lead_id"],
                step_number=row["step_number"],
                subject=row["subject"],
                body=row["body"],
                tone=row["tone"] or "",
                length=row["length"] or "",
                campaign_type=row["campaign_type"] or "",
                created_at=row["created_at"] or "",
                version_hash=row["version_hash"] or ""
            ))
        return emails

    def get_last_step_for_lead(self, lead_id: int) -> int:
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT MAX(step_number) as max_step FROM email_messages WHERE lead_id = ?",
            (lead_id,)
        )
        row = cursor.fetchone()
        if row and row["max_step"] is not None:
            return row["max_step"]
        return -1

    # Full lead info
    def get_lead_full_info(self, lead_id: int) -> dict:
        """Get lead with all related company, contact, role info."""
        lead = self.get_lead(lead_id)
        if not lead:
            return None

        company = self.get_company(lead.company_id) if lead.company_id else None
        contact = self.get_contact(lead.contact_id) if lead.contact_id else None
        role = self.get_role(lead.role_id) if lead.role_id else None

        return {
            "lead": lead,
            "company": company,
            "contact": contact,
            "role": role
        }
