#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
from urllib import request, error

DEFAULT_BASE = os.getenv("API_BASE", "http://127.0.0.1:5001")


def _get(url: str):
    req = request.Request(url, method="GET")
    with request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


def status(args):
    base = args.base
    try:
        data = _get(f"{base}/api/status")
        print(json.dumps(data, indent=2))
    except Exception as e:
        print(f"Failed to fetch status: {e}")
        sys.exit(1)


def services(args):
    base = args.base
    try:
        data = _get(f"{base}/api/services/status")
        print(json.dumps(data, indent=2))
    except Exception as e:
        print(f"Failed to fetch services: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Service manager CLI")
    parser.add_argument("command", choices=["status", "services"], help="Command to run")
    parser.add_argument("--base", default=DEFAULT_BASE, help="API base URL (default: %(default)s)")
    args = parser.parse_args()

    if args.command == "status":
        status(args)
    elif args.command == "services":
        services(args)
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
