from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import time
from urllib.parse import urlencode


def build_signature(scope: str, exp: int, secret: str) -> str:
    payload = f"scope={scope}&exp={exp}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def build_signed_url(base_url: str, scope: str, secret: str, ttl_seconds: int = 3600) -> str:
    exp = int(time.time()) + ttl_seconds
    sig = build_signature(scope, exp, secret)
    query = urlencode({"scope": scope, "exp": exp, "sig": sig})
    return f"{base_url}?{query}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--scope", required=True, choices=["admin", "jukysan", "anhsangaza"])
    parser.add_argument("--ttl-seconds", type=int, default=3600)
    parser.add_argument("--secret", default=os.getenv("EMBED_SIGNING_SECRET", ""))
    args = parser.parse_args()

    if not args.secret:
        raise SystemExit("Missing --secret or EMBED_SIGNING_SECRET")

    print(build_signed_url(args.base_url, args.scope, args.secret, args.ttl_seconds))


if __name__ == "__main__":
    main()