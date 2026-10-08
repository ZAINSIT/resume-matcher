"""Formats a MatchReport as readable text/markdown output."""
from .matcher import MatchReport


def format_report(report: MatchReport) -> str:
    lines = []
    lines.append("=" * 60)
    lines.append("RESUME <-> JOB DESCRIPTION MATCH REPORT")
    lines.append("=" * 60)
    lines.append(f"\nRequirement coverage: {report.coverage:.0%} "
                 f"({len(report.strong_matches)}/{len(report.matches)} requirements have a strong match)")
    lines.append(f"Average score ({report.scoring}): {report.overall_score:.0%}\n")

    lines.append("-" * 60)
    lines.append(f"GAPS (requirements with weak or no support, score < {report.gap_threshold:.0%})")
    lines.append("-" * 60)
    if report.gaps:
        for m in sorted(report.gaps, key=lambda m: m.score):
            lines.append(f"\n  JD requirement: \"{m.requirement}\"")
            if m.best_resume_line:
                lines.append(f"  Closest resume line (weak): \"{m.best_resume_line}\"")
            else:
                lines.append("  Closest resume line: none - no related terms found")
            lines.append(f"  Score: {m.score:.0%}")
    else:
        lines.append("\n  None - every requirement has at least a moderate match.")

    lines.append("\n" + "-" * 60)
    lines.append("STRONG MATCHES")
    lines.append("-" * 60)
    for m in sorted(report.strong_matches, key=lambda m: -m.score):
        lines.append(f"\n  JD requirement: \"{m.requirement}\"")
        lines.append(f"  Resume line: \"{m.best_resume_line}\"")
        lines.append(f"  Score: {m.score:.0%}")

    return "\n".join(lines)
