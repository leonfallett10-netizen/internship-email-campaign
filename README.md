# Internship Email Campaign Generator & Tracker

A CLI tool to generate highly personalized internship outreach emails, manage follow-up sequences, and track your leads.

## Features

- Generate personalized cold outreach emails with multiple tone/length variants
- Support for 4 campaign types: recruiter, hiring manager, referral, post-application
- Automatic follow-up sequence generation (4 steps over 18 days)
- Lead tracking with SQLite database
- Style linter to validate email quality
- Export to TXT, JSON, and CSV formats

## Installation

```bash
# Clone or download the project
cd internship-email-campaign

# Create virtual environment (recommended)
python -m venv venv
venv\Scripts\activate  # Windows
# or: source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

### 1. Initialize Your Profile

Create a `profile.json` file with your information (see `examples/profile.json`):

```json
{
  "name": "Your Name",
  "school": "Your University",
  "major": "Computer Science",
  "grad_date": "May 2026",
  "location": "City, State",
  "email": "you@university.edu",
  "key_skills": ["Python", "JavaScript", "React"],
  "portfolio_links": {
    "linkedin": "https://linkedin.com/in/yourprofile",
    "github": "https://github.com/yourusername"
  },
  "top_projects": [
    {
      "name": "Project Name",
      "description": "built a web app that does X",
      "metric": "achieved Y result"
    }
  ],
  "short_value_prop": "I build user-focused applications that solve real problems."
}
```

Then initialize:

```bash
python -m src.cli init-profile --from-json profile.json
```

### 2. Add Leads

Add leads individually:

```bash
python -m src.cli add-lead \
  --company "Stripe" \
  --role "Software Engineering Intern" \
  --team "Payments" \
  --contact "Sarah Johnson" \
  --email "sarah@stripe.com" \
  --title "Technical Recruiter" \
  --industry "Fintech" \
  --hook "I've been using Stripe's API and love how developer-friendly it is."
```

Or import from JSON:

```bash
python -m src.cli import-leads --from-json examples/leads.json
```

### 3. Generate Emails

Generate all variants (9 combinations of tone/length):

```bash
python -m src.cli generate --lead-id 1 --campaign cold_recruiter
```

Generate a specific variant:

```bash
python -m src.cli generate \
  --lead-id 1 \
  --campaign cold_recruiter \
  --tone friendly \
  --length short \
  --out emails/
```

Generate a full follow-up sequence:

```bash
python -m src.cli generate-sequence \
  --lead-id 1 \
  --campaign cold_recruiter \
  --tone professional \
  --length medium
```

### 4. Track Progress

Log when you send an email:

```bash
python -m src.cli log-send --lead-id 1 --step 0 --date 2026-01-15
```

Log responses:

```bash
python -m src.cli log-reply --lead-id 1 --outcome replied --notes "Asked for resume"
```

Outcomes: `replied`, `booked`, `rejected`, `ghosted`

### 5. View and Plan

List all leads:

```bash
python -m src.cli list
python -m src.cli list --status sent
```

View lead details:

```bash
python -m src.cli show --lead-id 1
```

Generate a sending plan:

```bash
python -m src.cli plan --status new --output plan.csv
```

View statistics:

```bash
python -m src.cli stats
```

### 6. Export

Export all leads:

```bash
python -m src.cli export --format csv --out leads_export
python -m src.cli export --format json --out leads_export
```

## CLI Commands Reference

| Command | Description |
|---------|-------------|
| `init-profile` | Initialize your profile from JSON |
| `add-lead` | Add a new lead to track |
| `import-leads` | Import leads from JSON file |
| `generate` | Generate email variant(s) for a lead |
| `generate-sequence` | Generate full 4-step sequence |
| `plan` | Generate sending plan with dates |
| `log-send` | Log that an email was sent |
| `log-reply` | Log a response/outcome |
| `list` | List leads |
| `show` | Show detailed lead info |
| `export` | Export leads to CSV/JSON |
| `lint` | Lint an email for style issues |
| `stats` | Show campaign statistics |

## Campaign Types

1. **cold_recruiter** - Cold outreach to recruiters
2. **cold_hiring_manager** - Cold outreach to hiring managers
3. **referral_ask** - Asking employees/alumni for referrals
4. **post_application** - Following up after applying online

## Tone & Length Options

**Tones:**
- `professional` - Formal, business-appropriate
- `friendly` - Warm, conversational
- `bold` - Confident, direct

**Lengths:**
- `short` - Under 140 words
- `medium` - Under 220 words
- `detailed` - Under 350 words

## Follow-up Sequence

The tool generates a 4-step sequence:
- Step 0 (Day 0): Initial outreach
- Step 1 (Day 4): First follow-up
- Step 2 (Day 10): Second follow-up
- Step 3 (Day 18): Final nudge

## Email Style Rules

The linter checks for:
- No forbidden phrases ("guarantee", "perfect fit", "dream job")
- Bold tone avoids "I hope this finds you well"
- Word count within limits
- Clear call-to-action (CTA)
- Sign-off with full name
- Credibility anchors (projects, metrics)
- Max 2 portfolio links

## Output Files

Generated emails are saved in the output directory:
- `lead_X_step_Y_tone_length_subject.txt` - Subject line options
- `lead_X_step_Y_tone_length_body.txt` - Email body
- `lead_X_step_Y_tone_length_message.json` - Full metadata
- Combined CSV with all variants

## Example Workflow

```bash
# 1. Setup
python -m src.cli init-profile --from-json examples/profile.json
python -m src.cli import-leads --from-json examples/leads.json

# 2. Generate emails for first lead
python -m src.cli generate --lead-id 1 --campaign cold_recruiter --tone friendly --length short

# 3. Review generated email in emails/ folder, then send manually

# 4. Log the send
python -m src.cli log-send --lead-id 1 --step 0

# 5. Check what needs follow-up
python -m src.cli plan --status sent

# 6. Generate follow-up when ready
python -m src.cli generate --lead-id 1 --campaign cold_recruiter --tone friendly --length short --step 1

# 7. Log responses
python -m src.cli log-reply --lead-id 1 --outcome replied --notes "Scheduled call for Friday"

# 8. View stats
python -m src.cli stats
```

## Project Structure

```
internship-email-campaign/
├── src/
│   ├── __init__.py
│   ├── cli.py          # CLI commands
│   ├── models.py       # Data models & SQLite
│   ├── generator.py    # Email generation engine
│   └── linter.py       # Style linter
├── templates/          # Jinja2 email templates
├── examples/           # Sample data files
├── emails/             # Generated emails (created on use)
├── requirements.txt
├── pyproject.toml
└── README.md
```

## Tips for Best Results

1. **Customize your profile** - The more specific your projects and value prop, the better the emails.

2. **Add custom hooks** - Use `--hook` when adding leads to make emails more personal.

3. **Start with "friendly" tone** - It tends to get better response rates for cold outreach.

4. **Use "short" length first** - Busy recruiters prefer concise emails.

5. **Review and personalize** - Generated emails are a starting point. Add your own touches.

6. **Track everything** - Use log-send and log-reply to measure what works.

## License

MIT
