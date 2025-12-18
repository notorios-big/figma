"""
Compliance MCP Server - Checks content for brand compliance and rewrites violations.
"""

import re
from pathlib import Path
from typing import Optional

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn


app = FastAPI(
    title="Compliance MCP Server",
    description="MCP server for content compliance checking",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load compliance rules
RULES_DIR = Path(__file__).parent / "rules"
_rules_cache: dict = {}


def load_rules(brand: str) -> dict:
    """Load compliance rules for a brand."""
    if brand in _rules_cache:
        return _rules_cache[brand]

    rules_file = RULES_DIR / f"{brand}.yaml"
    if not rules_file.exists():
        raise ValueError(f"Rules not found for brand: {brand}")

    with open(rules_file, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    _rules_cache[brand] = data
    return data


class CheckClaimsRequest(BaseModel):
    brand: str
    text: str


class CheckSpecRequest(BaseModel):
    brand: str
    spec: dict


class RewriteSafeRequest(BaseModel):
    brand: str
    text: str


class ComplianceReport(BaseModel):
    passed: bool
    issues: list[str]
    suggestions: list[str]


def check_text_compliance(brand: str, text: str) -> ComplianceReport:
    """Check text against brand compliance rules."""
    rules = load_rules(brand)
    issues = []
    suggestions = []

    text_lower = text.lower()

    # Check prohibited phrases
    prohibited = rules.get("prohibited_phrases", [])
    for phrase in prohibited:
        if phrase.lower() in text_lower:
            issues.append(f"Prohibited phrase found: '{phrase}'")
            # Find suggestion if available
            alternatives = rules.get("phrase_alternatives", {})
            if phrase.lower() in alternatives:
                suggestions.append(f"Replace '{phrase}' with '{alternatives[phrase.lower()]}'")

    # Check prohibited patterns (regex)
    patterns = rules.get("prohibited_patterns", [])
    for pattern_info in patterns:
        pattern = pattern_info.get("pattern", "")
        description = pattern_info.get("description", pattern)
        try:
            if re.search(pattern, text, re.IGNORECASE):
                issues.append(f"Prohibited pattern: {description}")
        except re.error:
            pass  # Invalid regex, skip

    # Check claim types
    claim_types = rules.get("prohibited_claim_types", [])
    for claim_type in claim_types:
        triggers = claim_type.get("triggers", [])
        for trigger in triggers:
            if trigger.lower() in text_lower:
                issues.append(f"Potential {claim_type.get('type', 'prohibited')} claim: contains '{trigger}'")
                if claim_type.get("suggestion"):
                    suggestions.append(claim_type["suggestion"])

    # Check tone violations
    tone_violations = rules.get("tone_violations", [])
    for violation in tone_violations:
        if violation.lower() in text_lower:
            issues.append(f"Tone violation: '{violation}'")

    passed = len(issues) == 0
    return ComplianceReport(passed=passed, issues=issues, suggestions=suggestions)


def rewrite_text_safe(brand: str, text: str) -> str:
    """Rewrite text to be compliant."""
    rules = load_rules(brand)
    result = text

    # Replace prohibited phrases with alternatives
    alternatives = rules.get("phrase_alternatives", {})
    for prohibited, replacement in alternatives.items():
        # Case-insensitive replacement
        pattern = re.compile(re.escape(prohibited), re.IGNORECASE)
        result = pattern.sub(replacement, result)

    # Apply pattern replacements
    pattern_replacements = rules.get("pattern_replacements", [])
    for pr in pattern_replacements:
        pattern = pr.get("pattern", "")
        replacement = pr.get("replacement", "")
        try:
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
        except re.error:
            pass

    return result


# MCP Tool endpoints
@app.post("/tools/check_claims")
async def check_claims(request: CheckClaimsRequest) -> dict:
    """
    MCP Tool: Check text for compliance issues.

    Returns a report with passed status, issues found, and suggestions.
    """
    try:
        report = check_text_compliance(request.brand, request.text)
        return report.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/tools/check_spec")
async def check_spec(request: CheckSpecRequest) -> dict:
    """
    MCP Tool: Check full carousel spec for compliance.

    Checks all slides, caption, and CTA for compliance issues.
    """
    try:
        all_issues = []
        all_suggestions = []

        spec = request.spec

        # Check each slide
        slides = spec.get("slides", [])
        for i, slide in enumerate(slides):
            headline = slide.get("headline", "")
            body = slide.get("body", "")
            slide_text = f"{headline} {body}"

            report = check_text_compliance(request.brand, slide_text)
            if not report.passed:
                all_issues.extend([f"Slide {i+1}: {issue}" for issue in report.issues])
                all_suggestions.extend(report.suggestions)

        # Check caption
        caption = spec.get("caption", "")
        if caption:
            report = check_text_compliance(request.brand, caption)
            if not report.passed:
                all_issues.extend([f"Caption: {issue}" for issue in report.issues])
                all_suggestions.extend(report.suggestions)

        # Check CTA
        cta = spec.get("cta", "")
        if cta:
            report = check_text_compliance(request.brand, cta)
            if not report.passed:
                all_issues.extend([f"CTA: {issue}" for issue in report.issues])
                all_suggestions.extend(report.suggestions)

        return {
            "passed": len(all_issues) == 0,
            "issues": all_issues,
            "suggestions": list(set(all_suggestions))  # Dedupe
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/tools/rewrite_safe")
async def rewrite_safe(request: RewriteSafeRequest) -> dict:
    """
    MCP Tool: Rewrite text to be compliant.

    Returns the rewritten text with prohibited content replaced.
    """
    try:
        result = rewrite_text_safe(request.brand, request.text)
        return {"text": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# Health check
@app.get("/health")
async def health():
    return {"status": "healthy", "server": "compliance_server"}


def main():
    """Run the server."""
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7332)
    parser.add_argument("--host", type=str, default="127.0.0.1")
    args = parser.parse_args()

    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
