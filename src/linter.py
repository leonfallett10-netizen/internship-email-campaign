"""Email style linter to validate generated emails."""

import re
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class LintError:
    """Represents a linting error or warning."""
    severity: str  # "error" or "warning"
    code: str
    message: str
    line: Optional[int] = None


@dataclass
class LintResult:
    """Result of linting an email."""
    passed: bool
    errors: List[LintError]
    warnings: List[LintError]
    word_count: int
    has_cta: bool
    has_signoff: bool
    has_credibility: bool


class EmailLinter:
    """Validates email content against style rules."""

    # Forbidden phrases (unless user opts in)
    FORBIDDEN_PHRASES = [
        "guarantee",
        "perfect fit",
        "dream job",
        "i guarantee",
        "guaranteed",
        "100% certain",
        "absolutely perfect",
    ]

    # Phrases to avoid with "bold" tone
    AVOID_IN_BOLD = [
        "i hope this finds you well",
        "i hope this email finds you well",
        "i hope you are doing well",
        "i trust this email finds you",
        "i hope all is well",
    ]

    # Common CTAs to look for
    CTA_PATTERNS = [
        r"would you have \d+ minutes",
        r"would you be (open|available|willing)",
        r"could we (chat|talk|connect|meet)",
        r"can we (chat|talk|connect|meet)",
        r"let me know if",
        r"when (can|could) we",
        r"what does your (calendar|schedule) look like",
        r"do you have time",
        r"do you have a few minutes",
        r"available for a (call|chat|conversation|meeting)",
        r"let's (chat|talk|connect|find time)",
        r"who (should|could) i (reach out to|contact)",
        r"who's (the right|best) (person|contact)",
        r"point me (in the right direction|to someone)",
        r"\d+-minute (chat|call|conversation)",
        r"quick (call|chat|conversation)",
        r"when works for",
        r"when can we",
        r"if you have (a few|some) minutes",
        r"love to (chat|talk|connect|hear)",
        r"any chance you",
    ]

    # Credibility anchors to look for
    CREDIBILITY_PATTERNS = [
        r"(built|created|developed|designed|implemented|led|managed)",
        r"(resulting in|achieved|improved|increased|reduced|saved)",
        r"(project|experience|background|skills|worked on)",
        r"(student at|studying at|graduating)",
        r"(github|linkedin|portfolio)",
    ]

    # Sign-off patterns
    SIGNOFF_PATTERNS = [
        r"(best|thanks|thank you|regards|sincerely|cheers)",
        r"looking forward",
        r"all the best",
        r"with appreciation",
    ]

    # Word limits by length
    WORD_LIMITS = {
        "short": 140,
        "medium": 220,
        "detailed": 350,
    }

    def __init__(self, allow_forbidden: bool = False):
        """
        Initialize linter.

        Args:
            allow_forbidden: If True, skip forbidden phrase checks
        """
        self.allow_forbidden = allow_forbidden

    def count_words(self, text: str) -> int:
        """Count words in text."""
        # Remove URLs for counting
        text = re.sub(r'https?://\S+', '', text)
        words = text.split()
        return len(words)

    def check_forbidden_phrases(self, body: str) -> List[LintError]:
        """Check for forbidden phrases."""
        if self.allow_forbidden:
            return []

        errors = []
        body_lower = body.lower()

        for phrase in self.FORBIDDEN_PHRASES:
            if phrase in body_lower:
                errors.append(LintError(
                    severity="error",
                    code="E001",
                    message=f"Forbidden phrase detected: '{phrase}'"
                ))

        return errors

    def check_bold_tone(self, body: str, tone: str) -> List[LintError]:
        """Check for phrases to avoid with bold tone."""
        if tone != "bold":
            return []

        warnings = []
        body_lower = body.lower()

        for phrase in self.AVOID_IN_BOLD:
            if phrase in body_lower:
                warnings.append(LintError(
                    severity="warning",
                    code="W001",
                    message=f"Phrase '{phrase}' doesn't fit bold tone"
                ))

        return warnings

    def check_word_count(self, body: str, length: str) -> List[LintError]:
        """Check word count against length limits."""
        word_count = self.count_words(body)
        limit = self.WORD_LIMITS.get(length, 200)

        errors = []
        if word_count > limit:
            errors.append(LintError(
                severity="warning",
                code="W002",
                message=f"Word count ({word_count}) exceeds {length} limit ({limit})"
            ))

        return errors

    def check_cta(self, body: str) -> tuple:
        """Check for presence of a call-to-action."""
        body_lower = body.lower()

        for pattern in self.CTA_PATTERNS:
            if re.search(pattern, body_lower):
                return True, []

        return False, [LintError(
            severity="error",
            code="E002",
            message="No clear call-to-action (CTA) found"
        )]

    def check_signoff(self, body: str, profile_name: str) -> tuple:
        """Check for proper sign-off with full name."""
        body_lower = body.lower()

        # Check for sign-off phrase
        has_signoff_phrase = False
        for pattern in self.SIGNOFF_PATTERNS:
            if re.search(pattern, body_lower):
                has_signoff_phrase = True
                break

        # Check for name
        has_name = profile_name.lower() in body_lower

        errors = []
        if not has_signoff_phrase:
            errors.append(LintError(
                severity="warning",
                code="W003",
                message="No sign-off phrase found"
            ))

        if not has_name:
            errors.append(LintError(
                severity="error",
                code="E003",
                message="Sign-off missing full name"
            ))

        return has_signoff_phrase and has_name, errors

    def check_credibility(self, body: str) -> tuple:
        """Check for credibility anchors (project, metric, experience)."""
        body_lower = body.lower()

        matches = 0
        for pattern in self.CREDIBILITY_PATTERNS:
            if re.search(pattern, body_lower):
                matches += 1

        # Need at least 2 credibility indicators
        if matches >= 2:
            return True, []

        return False, [LintError(
            severity="warning",
            code="W004",
            message="Consider adding more credibility anchors (projects, metrics, skills)"
        )]

    def check_links(self, body: str) -> List[LintError]:
        """Check link usage (max 2 portfolio links)."""
        # Count portfolio links (not company links)
        portfolio_patterns = [
            r'linkedin\.com',
            r'github\.com',
            r'gitlab\.com',
            r'portfolio',
            r'personal\s+website',
        ]

        link_count = 0
        for pattern in portfolio_patterns:
            if re.search(pattern, body.lower()):
                link_count += 1

        warnings = []
        if link_count > 2:
            warnings.append(LintError(
                severity="warning",
                code="W005",
                message=f"Too many portfolio links ({link_count}), recommend max 2"
            ))

        return warnings

    def check_robotic_phrases(self, body: str) -> List[LintError]:
        """Check for robotic or overly formal phrases."""
        robotic_phrases = [
            "pursuant to",
            "as per my previous",
            "kindly revert",
            "please be advised",
            "i am writing to",
            "this is to inform",
            "enclosed please find",
        ]

        warnings = []
        body_lower = body.lower()

        for phrase in robotic_phrases:
            if phrase in body_lower:
                warnings.append(LintError(
                    severity="warning",
                    code="W006",
                    message=f"Consider revising robotic phrase: '{phrase}'"
                ))

        return warnings

    def lint(
        self,
        body: str,
        tone: str,
        length: str,
        profile_name: str = ""
    ) -> LintResult:
        """
        Run all lint checks on an email body.

        Args:
            body: The email body text
            tone: The tone setting (professional/friendly/bold)
            length: The length setting (short/medium/detailed)
            profile_name: The sender's full name for sign-off check

        Returns:
            LintResult with all findings
        """
        errors = []
        warnings = []

        # Run all checks
        errors.extend(self.check_forbidden_phrases(body))
        warnings.extend(self.check_bold_tone(body, tone))
        warnings.extend(self.check_word_count(body, length))

        has_cta, cta_errors = self.check_cta(body)
        errors.extend(cta_errors)

        has_signoff = True
        if profile_name:
            has_signoff, signoff_errors = self.check_signoff(body, profile_name)
            for err in signoff_errors:
                if err.severity == "error":
                    errors.append(err)
                else:
                    warnings.append(err)

        has_credibility, cred_errors = self.check_credibility(body)
        warnings.extend(cred_errors)

        warnings.extend(self.check_links(body))
        warnings.extend(self.check_robotic_phrases(body))

        # Determine if passed
        passed = len(errors) == 0

        return LintResult(
            passed=passed,
            errors=errors,
            warnings=warnings,
            word_count=self.count_words(body),
            has_cta=has_cta,
            has_signoff=has_signoff,
            has_credibility=has_credibility
        )

    def format_result(self, result: LintResult) -> str:
        """Format lint result for display."""
        lines = []

        if result.passed:
            lines.append("✓ Lint passed")
        else:
            lines.append("✗ Lint failed")

        lines.append(f"  Word count: {result.word_count}")
        lines.append(f"  Has CTA: {'Yes' if result.has_cta else 'No'}")
        lines.append(f"  Has sign-off: {'Yes' if result.has_signoff else 'No'}")
        lines.append(f"  Has credibility anchors: {'Yes' if result.has_credibility else 'No'}")

        if result.errors:
            lines.append("\nErrors:")
            for err in result.errors:
                lines.append(f"  [{err.code}] {err.message}")

        if result.warnings:
            lines.append("\nWarnings:")
            for warn in result.warnings:
                lines.append(f"  [{warn.code}] {warn.message}")

        return "\n".join(lines)


def lint_email(
    body: str,
    tone: str = "professional",
    length: str = "medium",
    profile_name: str = "",
    allow_forbidden: bool = False
) -> LintResult:
    """
    Convenience function to lint an email.

    Args:
        body: The email body text
        tone: The tone setting
        length: The length setting
        profile_name: Sender's name for sign-off check
        allow_forbidden: Allow forbidden phrases

    Returns:
        LintResult
    """
    linter = EmailLinter(allow_forbidden=allow_forbidden)
    return linter.lint(body, tone, length, profile_name)
