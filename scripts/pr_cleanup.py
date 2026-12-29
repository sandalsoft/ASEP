"""On-demand GitHub PR review. Preview by default. No bulk mutation."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import re
import subprocess

FIELDS = "number,title,url,headRefOid,updatedAt,isDraft,state"


def gh(*args):
    return subprocess.check_output(["gh", *map(str, args)], text=True)


def eligible(item, now):
    updated = datetime.fromisoformat(item["updatedAt"].replace("Z", "+00:00"))
    return (item["state"] == "OPEN" and not item["isDraft"]
            and updated < now - timedelta(days=7))


def review(items, now):
    return [item for item in items if eligible(item, now)]


def close(repo, number, head, updated, reason, now):
    if not reason.strip() or number < 1:
        raise ValueError("Explicit PR and reason required")
    current = json.loads(gh("pr", "view", number, "--repo", repo, "--json", FIELDS))
    if (not eligible(current, now) or current["headRefOid"] != head
            or current["number"] != number or current["updatedAt"] != updated):
        return "Skipped because status or activity changed"
    return gh("pr", "close", number, "--repo", repo, "--comment",
              f"Automated backlog review. {reason.strip()} Please flag any mistake for reopening.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="owner/repository")
    parser.add_argument("--approved-close", type=int)
    parser.add_argument("--head")
    parser.add_argument("--updated")
    parser.add_argument("--reason")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", args.repo):
        parser.error("Expected owner/repository")
    now = datetime.now(timezone.utc)
    if args.approved_close is None:
        items = json.loads(gh("pr", "list", "--repo", args.repo, "--state", "open",
                              "--limit", "1000", "--json", FIELDS))
        print(json.dumps(dict(scanned=len(items), possibly_truncated=len(items) == 1000,
                              needs_review=review(items, now)), indent=2))
        return
    if not args.head or not args.updated or not args.reason:
        parser.error("Need approved head, update time and reason")
    print(close(args.repo, args.approved_close, args.head, args.updated, args.reason, now))


if __name__ == "__main__":
    main()
