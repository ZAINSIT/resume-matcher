#!/usr/bin/env python3
"""
Resume <-> Job Description matcher - CLI entry point.

Usage:
    python cli.py --resume path/to/resume.txt --jd path/to/jd.txt
    python cli.py --resume path/to/resume.txt --jd path/to/jd.txt --threshold 0.2 --output report.md
"""
import argparse
from resume_matcher.parser import load_text
from resume_matcher.matcher import match_resume_to_jd
from resume_matcher.report import format_report


def main():
    parser = argparse.ArgumentParser(description="Compare a resume against a job description.")
    parser.add_argument("--resume", required=True, help="Path to resume text file")
    parser.add_argument("--jd", required=True, help="Path to job description text file")
    parser.add_argument("--scoring", choices=["cosine", "coverage"], default="cosine",
                         help="Scoring method (default: cosine). Try both and compare.")
    parser.add_argument("--threshold", type=float, default=None,
                         help="Score below which a requirement is a gap "
                              "(default: 0.10 for cosine, 0.30 for coverage)")
    parser.add_argument("--output", help="Optional path to save the report instead of just printing it")
    args = parser.parse_args()

    resume_text = load_text(args.resume)
    jd_text = load_text(args.jd)

    report = match_resume_to_jd(resume_text, jd_text, gap_threshold=args.threshold, scoring=args.scoring)
    output_text = format_report(report)

    print(output_text)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(output_text)
        print(f"\n[Saved report to {args.output}]")


if __name__ == "__main__":
    main()
