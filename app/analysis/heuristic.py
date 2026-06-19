"""Heuristic bias analyzer — no model downloads required."""
from __future__ import annotations

import re
from collections import Counter
from typing import Optional

from app.analysis.base import BaseAnalyzer
from app.analysis.schemas import AnalysisResult
from app.models import Article, Source

# ---------------------------------------------------------------------------
# Lexicons (20-50 terms each)
# ---------------------------------------------------------------------------

LEFT_TERMS = [
    "democrat", "democrats", "biden", "harris", "pelosi", "schumer", "obama",
    "liberal", "liberals", "progressives", "aoc", "bernie sanders",
    "equity", "equality", "social justice", "progressive", "diversity",
    "inclusion", "climate change", "systemic racism", "workers rights",
    "universal healthcare", "gun control", "income inequality", "affordable housing",
    "welfare", "redistribution", "minimum wage", "unionize", "labor rights",
    "green new deal", "carbon tax", "defund", "marginalized", "oppression",
    "reparations", "reproductive rights", "abortion rights", "lgbtq",
    "transgender rights", "refugee", "immigration reform", "living wage",
    "public option", "student debt", "medicare for all", "voting rights",
    "police reform", "racial equity", "environmental justice", "wealth gap",
    "corporate greed", "billionaire", "tax the rich",
]

RIGHT_TERMS = [
    "republican", "republicans", "gop", "trump", "maga", "mcconnell",
    "conservative", "conservatives", "desantis", "house gop", "senate gop",
    "free market", "deregulation", "individual liberty", "second amendment",
    "border security", "illegal immigration", "law and order", "fiscal responsibility",
    "tax cuts", "small government", "national sovereignty", "traditional values",
    "religious freedom", "pro-life", "school choice", "energy independence",
    "drill", "patriot", "america first", "strong military", "merit",
    "meritocracy", "free speech", "cancel culture", "big government",
    "private sector", "parental rights", "voter id", "election integrity",
    "socialism", "censorship", "constitutional", "secure border", "sanctuary city",
    "critical race theory", "woke", "deep state", "family values",
    "faith", "entrepreneur", "job creators", "regulations", "mandate",
    "lockdown tyranny", "personal responsibility",
]

# ---------------------------------------------------------------------------
# Topic detection for perspective generation
# ---------------------------------------------------------------------------

TOPIC_KEYWORDS = {
    "politics": ["election", "president", "senate", "congress", "vote", "democrat", "republican",
                 "white house", "parliament", "legislation", "bill", "policy", "government"],
    "economy": ["gdp", "inflation", "unemployment", "jobs", "market", "bank", "trade", "deficit",
                "stock", "economy", "recession", "budget", "spending", "interest rate"],
    "health": ["covid", "vaccine", "hospital", "healthcare", "pandemic", "drug", "disease",
               "mental health", "opioid", "medicaid", "medicare", "insurance", "surgeon"],
    "tech": ["ai", "artificial intelligence", "data", "privacy", "tech", "silicon valley",
             "surveillance", "algorithm", "social media", "platform", "regulation", "startup"],
    "world": ["war", "nato", "united nations", "ukraine", "russia", "china", "israel", "ceasefire",
              "sanctions", "diplomacy", "foreign", "military", "troops"],
}

# ---------------------------------------------------------------------------
# Perspective templates keyed by topic
# ---------------------------------------------------------------------------

LEFT_PERSPECTIVES = {
    "politics": (
        "Progressives may view this development as an opportunity to advance policies that "
        "address systemic inequalities and ensure equitable representation. "
        "Supporters on the left may argue that the article highlights the need for stronger "
        "protections for marginalized communities and greater democratic participation. "
        "Advocates may push for reforms that center the voices of working-class Americans "
        "and under-represented groups, seeing this as a pivotal moment for social progress."
    ),
    "economy": (
        "From a progressive economic perspective, the article's findings may reinforce concerns "
        "about corporate power and growing income inequality. "
        "Left-leaning economists may argue that the situation calls for stronger labor protections, "
        "a fairer tax structure on the wealthy, and expanded public investment in social safety nets. "
        "Workers' rights advocates may see this as further evidence of the need to close the wealth gap."
    ),
    "health": (
        "Public health advocates and progressives may view this as an argument for universal, "
        "government-funded healthcare access. "
        "The article states conditions that, from a left perspective, highlight failures of a "
        "market-driven health system. Supporters may argue that equity in healthcare outcomes "
        "requires federal intervention, expanded Medicaid, and robust mental health funding."
    ),
    "tech": (
        "Civil liberties advocates and progressives may raise concerns about privacy, algorithmic bias, "
        "and the concentration of power in large tech corporations. "
        "Supporters on the left may argue that the article demonstrates the need for rigorous "
        "federal regulation, data protection laws, and antitrust enforcement to protect ordinary citizens."
    ),
    "world": (
        "Progressives may see this as a call for multilateral diplomacy, de-escalation, and "
        "humanitarian aid. Critics of military intervention may argue the article shows the "
        "human cost of armed conflict and the importance of peace-building through international "
        "institutions. Advocates may push for diplomatic solutions over military posturing."
    ),
    "other": (
        "From a progressive standpoint, the article's subject may reflect broader structural "
        "inequities that require collective action and policy intervention. "
        "Supporters may argue that the article highlights the need for government accountability, "
        "community investment, and protections for vulnerable populations. "
        "Critics may worry that without active reform, existing disparities will deepen."
    ),
}

RIGHT_PERSPECTIVES = {
    "politics": (
        "Conservatives may view this development through the lens of constitutional principles, "
        "individual liberty, and skepticism of government overreach. "
        "Critics on the right may argue that the article points to an erosion of traditional "
        "values and national sovereignty. Supporters may call for policies that strengthen "
        "local governance, protect free speech, and uphold law and order."
    ),
    "economy": (
        "Free-market advocates may argue that the article underscores the dangers of heavy "
        "regulation and government spending. "
        "Right-leaning economists may contend that lowering taxes, reducing regulatory burdens, "
        "and empowering job creators will produce better outcomes than top-down government programs. "
        "Supporters may see this as an argument for fiscal restraint and private-sector solutions."
    ),
    "health": (
        "Conservatives may argue the article demonstrates the inefficiencies of government-managed "
        "healthcare, advocating instead for market competition and individual choice. "
        "Supporters on the right may warn against mandates that limit personal freedom and push "
        "for solutions that preserve the doctor-patient relationship without government interference. "
        "Critics may worry that expanded public health programs raise the national debt."
    ),
    "tech": (
        "From a conservative standpoint, the article may raise concerns about free speech and "
        "the censorship of differing viewpoints on major tech platforms. "
        "Supporters may argue for less regulatory burden on innovators, warning that heavy-handed "
        "government intervention stifles entrepreneurship and American competitiveness. "
        "Critics may worry about big-government surveillance disguised as safety measures."
    ),
    "world": (
        "From a national sovereignty perspective, conservatives may argue the article shows "
        "the importance of maintaining a strong military and assertive foreign policy. "
        "Supporters may contend that American interests must be defended robustly, warning "
        "against concessions to adversaries. Critics may argue that the article demonstrates "
        "why strategic deterrence and allied burden-sharing are essential."
    ),
    "other": (
        "From a conservative perspective, the article may highlight the importance of personal "
        "responsibility, traditional institutions, and limited government. "
        "Supporters may argue that community-based solutions, private sector innovation, and "
        "individual choice outperform top-down mandates. Critics may worry that the subject "
        "reflects expanding government that crowds out civil society and economic freedom."
    ),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _tokenize(text: str) -> str:
    """Lower-case and normalise for term matching."""
    return text.lower()


def _count_terms(text: str, terms: list[str]) -> Counter:
    text_lower = _tokenize(text)
    counts: Counter = Counter()
    for term in terms:
        # word-boundary-aware match
        pattern = r"\b" + re.escape(term) + r"\b"
        hits = len(re.findall(pattern, text_lower))
        if hits:
            counts[term] = hits
    return counts


def _detect_topic(text: str) -> str:
    text_lower = text.lower()
    scores: dict[str, int] = {}
    for topic, keywords in TOPIC_KEYWORDS.items():
        scores[topic] = sum(1 for kw in keywords if kw in text_lower)
    best = max(scores, key=lambda t: scores[t])
    return best if scores[best] > 0 else "other"


def _outlet_bias_prior(source: Optional[Source]) -> float:
    """Estimate lean from outlet name/URLs when article text has weak signals."""
    if source is None:
        return 0.0
    hay = f"{source.name} {(source.homepage or '')} {(source.url or '')}".lower()
    # Ordered: more distinctive outlets first (substring match).
    rules: list[tuple[tuple[str, ...], float]] = [
        (("foxnews", "fox news", "moxie.fox"), 0.42),
        (("npr.org", "npr news", "feeds.npr"), -0.28),
        (("theguardian", "guardian.com"), -0.2),
        (("politico.com", "politico"), -0.1),
        (("techcrunch.com", "techcrunch"), -0.12),
        (("aljazeera", "al jazeera"), -0.08),
        (("thehill.com", "the hill"), 0.06),
        (("bbc.co.uk", "bbc.com", "bbc news"), -0.06),
        (("reuters.com", "reuters"), -0.03),
        (("apnews", "ap news", "associated press", "rsshub.app/apnews"), 0.0),
    ]
    for needles, score in rules:
        if any(n in hay for n in needles):
            return max(-1.0, min(1.0, score))
    return 0.0


def _extractive_summary(excerpt: str, max_words: int = 90) -> str:
    """Return up to the first 1-2 sentences trimmed to max_words."""
    if not excerpt:
        return ""
    # Split on sentence boundaries
    sentences = re.split(r"(?<=[.!?])\s+", excerpt.strip())
    words: list[str] = []
    for sent in sentences:
        sent_words = sent.split()
        if len(words) + len(sent_words) <= max_words:
            words.extend(sent_words)
        else:
            # Add partial sentence if we have room
            remaining = max_words - len(words)
            if remaining > 10:
                words.extend(sent_words[:remaining])
            break
    return " ".join(words).strip()


# ---------------------------------------------------------------------------
# Analyzer
# ---------------------------------------------------------------------------


class HeuristicAnalyzer(BaseAnalyzer):
    """Lexicon-based bias scorer with template perspective generation."""

    def analyze(self, article: Article, source: Optional[Source] = None) -> AnalysisResult:
        text = f"{article.title} {article.excerpt}"

        left_counts = _count_terms(text, LEFT_TERMS)
        right_counts = _count_terms(text, RIGHT_TERMS)

        left_total = sum(left_counts.values())
        right_total = sum(right_counts.values())
        total = left_total + right_total
        prior = _outlet_bias_prior(source)

        if total == 0:
            bias_score = max(-1.0, min(1.0, prior))
            if prior != 0.0:
                confidence = int(min(95, max(22, 28 + abs(prior) * 85)))
            else:
                confidence = 12
        else:
            lex_score = (right_total - left_total) / max(1, total)
            lex_score = max(-1.0, min(1.0, lex_score))
            # Blend in outlet prior when lexical signal is thin so feeds don't all read as "center".
            blend = max(0.0, 1.0 - min(1.0, total / 4.0))
            bias_score = max(-1.0, min(1.0, lex_score + prior * 0.35 * blend))
            # Confidence: base 40, +10 per matched term, capped at 95
            confidence = min(95, 40 + 10 * total)
            confidence = max(0, min(100, confidence))

        # Build explanation
        top_left = [t for t, _ in left_counts.most_common(3)]
        top_right = [t for t, _ in right_counts.most_common(3)]
        parts: list[str] = []
        if top_left:
            parts.append(f"Left signals: {', '.join(top_left)}")
        if top_right:
            parts.append(f"Right signals: {', '.join(top_right)}")
        if not parts:
            if source and prior != 0.0:
                parts.append(f"No partisan keywords in text; outlet prior applied ({source.name}).")
            else:
                parts.append("No strong partisan signals in text or known outlet lean.")
        elif prior != 0.0 and source:
            parts.append(f"Outlet context: {source.name}.")
        explanation = "; ".join(parts) + "."

        neutral_summary = _extractive_summary(article.excerpt)
        if not neutral_summary:
            neutral_summary = article.title

        topic = _detect_topic(text)
        left_perspective = LEFT_PERSPECTIVES.get(topic, LEFT_PERSPECTIVES["other"])
        right_perspective = RIGHT_PERSPECTIVES.get(topic, RIGHT_PERSPECTIVES["other"])

        return AnalysisResult(
            bias_score=bias_score,
            confidence=confidence,
            bias_explanation=explanation,
            neutral_summary=neutral_summary,
            left_perspective=left_perspective,
            right_perspective=right_perspective,
        )
