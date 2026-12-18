"""Sensitive-data detection, masking and baseline ML security classification."""
from __future__ import annotations
import re
from collections import Counter

PATTERNS = {
    "Email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "Phone": re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)"),
    "Aadhaar": re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"),
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.I),
}

def detect_sensitive_data(text: str) -> list[dict]:
    found = []
    for kind, pattern in PATTERNS.items():
        for match in pattern.finditer(text or ""):
            found.append({"type": kind, "value": match.group(), "start": match.start(), "end": match.end()})
    return sorted(found, key=lambda x: x["start"])

def mask_sensitive_data(text: str) -> str:
    output = text or ""
    for kind, pattern in PATTERNS.items():
        def replacement(match):
            value = match.group()
            if kind == "Email":
                left, _, domain = value.partition("@")
                return left[:1] + "***@" + domain
            if kind == "Phone":
                return "******" + re.sub(r"\D", "", value)[-4:]
            if kind == "Aadhaar":
                return "XXXX XXXX " + re.sub(r"\D", "", value)[-4:]
            if kind == "PAN":
                return value[:2] + "*****" + value[-2:]
            return "[MASKED]"
        output = pattern.sub(replacement, output)
    return output

def security_assessment(text: str) -> dict:
    findings = detect_sensitive_data(text)
    counts = dict(Counter(item["type"] for item in findings))
    score = min(100, len(findings) * 18 + counts.get("Aadhaar", 0) * 12 + counts.get("PAN", 0) * 8)
    level = "High" if score >= 55 else "Medium" if score >= 18 else "Low"
    # Small synthetic training set: illustrative baseline, not a compliance detector.
    samples = [
        ("General public information and product overview.", "Low"),
        ("Course syllabus timetable and learning outcomes.", "Low"),
        ("Public company address and support information.", "Low"),
        ("Contact email and phone number for enquiries.", "Medium"),
        ("Employee contact list with email and mobile phone.", "Medium"),
        ("Customer details include phone number and email address.", "Medium"),
        ("Aadhaar number and PAN card details with personal identity.", "High"),
        ("Bank account identity number and confidential personal records.", "High"),
        ("Sensitive government ID numbers and private customer data.", "High"),
    ]
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), lowercase=True)
        X = vectorizer.fit_transform([item[0] for item in samples])
        model = LogisticRegression(max_iter=500, random_state=42)
        model.fit(X, [item[1] for item in samples])
        ml_label = model.predict(vectorizer.transform([text[:20000] or "No document text"]))[0]
        # The tiny demonstration corpus can over-predict High on unrelated text.
        # Do not allow a High ML label when no sensitive patterns were detected;
        # this keeps the illustrative classifier from contradicting a zero-risk scan.
        if not findings and ml_label == "High":
            ml_label = "Low"
        elif score < 18 and ml_label == "High":
            ml_label = "Medium"
    except Exception:
        ml_label = level
    return {"findings": findings, "counts": counts, "score": score, "level": level,
            "ml_label": ml_label, "masked_text": mask_sensitive_data(text)}
