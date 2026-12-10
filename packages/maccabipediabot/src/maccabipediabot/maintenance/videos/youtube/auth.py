from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]
CONFIG_DIR = Path.home() / ".config/maccabipedia"
CLIENT_SECRET = CONFIG_DIR / "youtube_client_secret.json"
TOKEN_FILE = CONFIG_DIR / "youtube_token.json"


def run_auth_flow() -> None:
    """Run OAuth flow against MaccabiPedia's Google project and save the token.

    Prints the auth URL; approve in a browser on the same machine. The local callback
    listens on a free port the OS picks (a fixed port like 8080 is often taken). The OAuth
    app is published, so the saved refresh token does not expire after a week.

    Important: MaccabiPedia is a Google Brand Account. At the consent screen, sign in with
    the Gmail that manages the brand, then pick MaccabiPedia on the next screen. Any other
    account (a personal one, or a MaccabiPedia Gmail that is not the brand manager)
    authenticates fine but owns no channel, and the upload stops at the channel check.
    """
    if not CLIENT_SECRET.is_file():
        raise SystemExit(
            f"Client secret not found at {CLIENT_SECRET}. Download the OAuth 2.0 Desktop "
            f"client credentials from Google Cloud Console and save them there."
        )
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    creds = flow.run_local_server(
        port=0,
        open_browser=False,
        prompt="select_account consent",
    )
    _save_token(creds.to_json())
    print(f"Token saved to {TOKEN_FILE}")


def _save_token(token_json: str) -> None:
    """Write the OAuth token with owner-only permissions.

    The default umask leaves files world-readable; an OAuth token granting upload +
    playlist-management on our YouTube channel shouldn't be.
    """
    TOKEN_FILE.write_text(token_json)
    try:
        TOKEN_FILE.chmod(0o600)
    except OSError:
        pass  # chmod is best-effort on WSL/Windows; no loss of functionality.


if __name__ == "__main__":
    run_auth_flow()
