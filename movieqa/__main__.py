import argparse
import json

from .answers import ask
from .reviews import analyze_reviews, read_reviews


def main():
    parser = argparse.ArgumentParser(description="Search local movies or analyze saved CSV or HTML reviews.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("question", nargs="?")
    group.add_argument("--reviews", metavar="FILE")
    parser.add_argument("--gemini", action="store_true", help="Send a question and film context to Google")
    args = parser.parse_args()
    if args.reviews:
        if args.gemini:
            parser.error("Use --gemini with a question. File analysis stays local.")
        try:
            report = analyze_reviews(read_reviews(args.reviews))
        except (ValueError, OSError, RuntimeError) as error:
            parser.error(str(error))
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        result = ask(args.question, gemini=args.gemini)
        if result.get("notice"):
            print(result["notice"])
        print(result["answer"])
        for film in result["sources"]:
            print(f"{film['title']}: {film['url']}")


if __name__ == "__main__":
    main()
