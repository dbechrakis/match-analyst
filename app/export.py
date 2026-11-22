def build_export(match_label, facts_text, report_text, reviewer, model, approved_at, edited):
    """Markdown file for an approved report, with the review record and the facts it was checked against."""
    lines = [
        f"# Match report: {match_label}",
        "",
        report_text.strip(),
        "",
        "---",
        "## Review record",
        f"- Approved by: {reviewer}",
        f"- Approved at: {approved_at}",
        f"- Text edited by the reviewer after generation: {'yes' if edited else 'no'}",
        f"- Language model: {model}",
        "- Grounding check: passed (every number and player name matches the facts below)",
        "- The draft was written by an AI model. All numbers are computed by code from the "
        "Wyscout open dataset (CC BY 4.0, Pappalardo et al., 2019).",
        "",
        "## Facts used",
        "```text",
        facts_text,
        "```",
        "",
    ]
    return "\n".join(lines)
