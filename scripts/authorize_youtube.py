#!/usr/bin/env python3
"""Create a refreshable OAuth token for the YouTube upload workflow."""

import argparse
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client-secrets", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("token.json"))
    args = parser.parse_args()
    flow = InstalledAppFlow.from_client_secrets_file(str(args.client_secrets), SCOPES)
    credentials = flow.run_local_server(
        host="localhost", port=0, access_type="offline", prompt="consent"
    )
    args.output.write_text(credentials.to_json(), encoding="utf-8")
    args.output.chmod(0o600)
    print(f"OAuth token saved to {args.output}")
    print("Store the entire file contents as the YOUTUBE_OAUTH_TOKEN_JSON GitHub secret.")


if __name__ == "__main__":
    main()
