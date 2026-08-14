"""Weekly job entrypoint: extract → metrics → Google Sheet."""
from __future__ import annotations

import json
import sys

from sheets import write_pipeline_to_sheet


def main() -> None:
    print("Running weekly investor metrics pipeline...")
    result = write_pipeline_to_sheet()
    print(json.dumps(result, indent=2, default=str))
    if result.get("errors"):
        print("Extract had table failures.", file=sys.stderr)
        sys.exit(1)
    print("Pipeline complete.")


if __name__ == "__main__":
    main()
