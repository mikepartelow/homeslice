"""Sign in to TIDAL in a browser and save the credentials for the jobs."""

import argparse
from pathlib import Path

from tidal_jobs import session


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="where to save the credentials")
    args = parser.parse_args()

    def job() -> None:
        tidal = session.new_session()
        tidal.login_oauth_simple()
        session.save_credentials(tidal, args.path)
        print(f"Saved credentials to {args.path}")

    session.run(job)


if __name__ == "__main__":
    main()
