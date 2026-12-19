"""Copy the bundled site model into a deployed DynamoDB table.

  python scripts/seed_table.py <TableName> --region ap-south-1

Uses your normal AWS credentials. Needs boto3. The API also works without this,
from its bundled copy.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table")
    parser.add_argument("--region", required=True)
    args = parser.parse_args()

    import boto3

    from planner.model import canonical_json
    from planner.store import load_bundled

    table = boto3.resource("dynamodb", region_name=args.region).Table(args.table)
    for site in load_bundled().values():
        table.put_item(Item={"pk": "SITE", "sk": site["id"], "body": canonical_json(site)})
        print(f"seeded {site['id']} (model {site['modelVersion']})")


if __name__ == "__main__":
    main()
