"""Keep local demos on loopback. Bind the container port only when explicitly requested."""
import argparse
import os

import uvicorn

from demo import app
from passport_reader.api import settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", action="store_true")
    args = parser.parse_args()
    if not settings.production:
        raise SystemExit("Set PASSPORT_ENV=production and inject PASSPORT_API_KEY.")
    host = "0.0.0.0" if args.container else "127.0.0.1"
    port = int(os.environ.get("PORT", "10000")) if args.container else 8000
    uvicorn.run(app, host=host, port=port, workers=1, access_log=False,
                proxy_headers=False, server_header=False, lifespan="on")


if __name__ == "__main__":
    main()
