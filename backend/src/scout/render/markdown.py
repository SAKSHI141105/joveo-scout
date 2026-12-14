"""Render a MarketBrief as Markdown. Pure code, so the Markdown always matches the JSON."""

from __future__ import annotations

from scout.domain.brief import MarketBrief, RunNotes
from scout.render import format as fmt

DIMENSION_LABEL = {"demand": "Demand", "compensation": "Pay", "skills": "Skills"}
# Insights that sit under a dimension but read better with their own label.
INSIGHT_LABEL = {"seniority_mix": "Experience"}


def _postings(n: int) -> str:
    return "1 posting" if n == 1 else f"{fmt.count(n)} postings"


def _run_notes(notes: RunNotes) -> list[str]:
    lines = ["## Run notes", ""]
    if notes.questions_and_answers:
        lines.append("**Questions asked**")
        lines.append("")
        for qa in notes.questions_and_answers:
            lines.append(f"- {qa.question}: {qa.answer}")
        lines.append("")
    else:
        lines += ["The request was clear, so no questions were asked.", ""]
    lines += [
        "**Postings**",
        "",
        f"- Fetched: {fmt.count(notes.postings_fetched)}",
        f"- Unique after removing duplicates: {fmt.count(notes.postings_unique)}",
        f"- Analysed: {fmt.count(notes.postings_analysed)}",
        f"- Relevant to the role: {fmt.count(notes.postings_relevant)}",
        "",
    ]
    if notes.searches:
        lines += ["**Searches**", "", *[f"- {s}" for s in notes.searches], ""]
    if notes.broaden_attempts:
        lines += ["**Search widened**", "", *[f"- {b}" for b in notes.broaden_attempts], ""]
    if notes.assumptions:
        lines += ["**Assumptions**", "", *[f"- {a}" for a in notes.assumptions], ""]
    if notes.issues:
        lines += ["**Caveats**", "", *[f"- {i}" for i in notes.issues], ""]
    return lines


def _entry_line(mismatch: int, entry: int) -> str:
    if not entry:
        return "- **Entry-level ads:** none had a junior, graduate or trainee title or level."
    return (
        f"- **Entry-level ads asking for 2 or more years:** {fmt.count(mismatch)} "
        f"of {_postings(entry)} with an entry-level title or seniority."
    )


def _ad_checks(brief: MarketBrief) -> list[str]:
    """Counts from rules over the ad text. Each line names how many ads it rests on."""
    chart = brief.charts.seeker
    if chart is None:
        return []
    s = chart.stats
    n = s.n_postings
    lines = [
        "## Ad quality checks",
        "",
        "_Rule-based counts over the ad text Adzuna returns, which is a short extract, "
        "so these are a floor. Useful when writing the client's ad, and for job seekers._",
        "",
        f"- **Pay shown:** {fmt.percent(chart.pay_disclosed_share)} of {_postings(n)} state a "
        f"salary. {fmt.count(chart.n_pay_predicted)} more show only an estimate "
        "from the job board.",
        f"- **Experience stated:** {fmt.count(s.n_years_stated)} of {_postings(n)} name the years "
        "of experience they want.",
    ]
    for item in s.experience:
        lines.append(f"  - {item.name}: {_postings(item.count)}")
    lines += [
        f"- **Open to freshers:** {_postings(len(s.fresher_ids))} say so in the ad "
        f"({fmt.percent(s.fresher_share)}).",
        _entry_line(len(s.entry_mismatch_ids), len(s.entry_ids)),
        f"- **Older than 30 days:** {_postings(len(s.stale_ids))}, which may already be filled.",
    ]
    if s.red_flags:
        for item in s.red_flags:
            flag = item.name[0].lower() + item.name[1:]
            lines.append(f"- **Scam warning sign, {flag}:** {_postings(item.count)}")
    else:
        lines.append("- **Scam warning signs:** none found in the ad text.")
    return [*lines, ""]


def render_brief(brief: MarketBrief) -> str:
    recs = brief.recommendations
    outlook = brief.hiring_outlook
    source = "made-up demo postings" if brief.demo else "live job postings"
    lines = [
        f"# {brief.role} in {brief.location}",
        "",
        f"_Market brief from {source}, {brief.generated_at:%d %b %Y, %H:%M} UTC._",
        "",
    ]
    if brief.demo:
        lines += ["> **Demo data.** Made up by the app for practice, not real job market data.", ""]
    lines += [
        "## Summary",
        "",
        brief.summary,
        "",
        "## Insights",
        "",
    ]
    if brief.insights:
        for insight in brief.insights:
            label = INSIGHT_LABEL.get(insight.id) or DIMENSION_LABEL.get(
                insight.dimension, insight.dimension.title()
            )
            lines.append(
                f"- **{label}:** {insight.finding} "
                f"_{insight.confidence} confidence, {_postings(insight.postings_count)}._"
            )
    else:
        lines.append("No insights, because no relevant postings were found.")
    lines += ["", "## Recommendations", "", f"- **Job title:** {recs.job_title}"]
    if recs.salary_band:
        band = recs.salary_band
        lines.append(
            f"- **Salary band:** {fmt.money(band.low, band.currency)} to "
            f"{fmt.money(band.high, band.currency)} a year, the {band.basis}"
        )
    else:
        lines.append(f"- **Salary band:** not given. {recs.salary_band_note or ''}".rstrip())
    if recs.top_skills:
        lines.append(f"- **Lead the job description with:** {', '.join(recs.top_skills)}")
    lines += [
        "",
        "## Hiring outlook",
        "",
        f"**{outlook.label}** ({outlook.confidence} confidence). {outlook.reason}",
        "",
        "_Based on demand only: job ads show how many employers are hiring, not how many "
        "people are available._",
        "",
        *_ad_checks(brief),
        *_run_notes(brief.run_notes),
    ]
    return "\n".join(lines).rstrip() + "\n"


def render_stop(reason: str, notes: RunNotes) -> str:
    lines = ["# No brief this time", "", reason, "", *_run_notes(notes)]
    return "\n".join(lines).rstrip() + "\n"
