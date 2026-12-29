"""
Create .env from .env.example, with freshly generated secrets.

It never overwrites an existing .env: PostgreSQL remembers the first password it
was given, so replacing that password later would lock Django out.
"""
import secrets
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
EXAMPLE_FILE = PROJECT_DIR / ".env.example"
ENV_FILE = PROJECT_DIR / ".env"
GENERATED = ("SECRET_KEY", "POSTGRES_PASSWORD")


def main():
    if ENV_FILE.exists():
        print(".env already exists, so nothing was changed.")
        return

    lines = []
    for line in EXAMPLE_FILE.read_text(encoding="utf-8").splitlines():
        name = line.partition("=")[0]
        if name in GENERATED:
            line = f"{name}={secrets.token_urlsafe(48)}"
        lines.append(line)

    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Created .env with new random secrets. Never commit or share this file.")


if __name__ == "__main__":
    main()
