#!/usr/bin/env python3
"""
Probe TaoStats API rate limits using the repo's tools.

This script can run in two modes:
  1) local  - import tools and call them directly (default)
  2) http   - call the running backend at /api/orchestrator/agent/execute

Examples:
  # Local (no server required), 10 live calls at ~2 QPS
  python scripts/probe_api_limits.py --mode local --probe subnets_live --sample-n 10 --qps 2 --burst 5

  # Via backend API
  python scripts/probe_api_limits.py --mode http --server http://localhost:5001 --probe subnet_hist --sample-n 12

Outputs a concise summary: duration, total requests, retries, 429s, status breakdown.
"""

import argparse
import json
import sys
from typing import Any, Dict

DEFAULT_SERVER = "http://localhost:5001"


def _local_call_configure(qps: float, burst: int) -> Dict[str, Any]:
    from tools import tools_subnet as ts
    fn = getattr(ts, "configure_api_rate_limits", None)
    if hasattr(fn, "invoke"):
        return fn.invoke({"max_qps": qps, "burst": burst})
    return fn(max_qps=qps, burst=burst)  # type: ignore


def _local_call_probe(sample_n: int, probe: str) -> Dict[str, Any]:
    from tools import tools_subnet as ts
    fn = getattr(ts, "probe_api_limits", None)
    if hasattr(fn, "invoke"):
        return fn.invoke({"sample_n": sample_n, "probe": probe})
    return fn(sample_n=sample_n, probe=probe)  # type: ignore


def _local_call_metrics(reset: bool = False) -> Dict[str, Any]:
    from tools import tools_subnet as ts
    fn = getattr(ts, "get_api_rate_metrics", None)
    if hasattr(fn, "invoke"):
        return fn.invoke({"reset": reset})
    return fn(reset=reset)  # type: ignore


def _http_execute(server: str, agent_name: str, command: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
    import requests
    url = f"{server.rstrip('/')}/api/orchestrator/agent/execute"
    payload = {"agent_name": agent_name, "command": command, "parameters": parameters}
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    return r.json()


def run_local(args: argparse.Namespace) -> int:
    if args.qps and args.burst:
        conf = _local_call_configure(args.qps, args.burst)
        print("Configured local rate limits:", json.dumps(conf, indent=2))

    res = _local_call_probe(args.sample_n, args.probe)
    print("Probe result:", json.dumps(res, indent=2))

    met = _local_call_metrics(reset=False)
    metrics = met.get("metrics", met)
    print("\nSummary:")
    print(f"  Duration (s):       {res.get('duration_sec')}\n"
          f"  Total requests:     {metrics.get('total_requests')}\n"
          f"  Total retries:      {metrics.get('total_retries')}\n"
          f"  HTTP 429 count:     {metrics.get('total_429')}\n"
          f"  Status counts:      {metrics.get('status_counts')}")
    return 0


def run_http(args: argparse.Namespace) -> int:
    server = args.server or DEFAULT_SERVER
    if args.qps and args.burst:
        conf = _http_execute(server, "subnet_data_agent", "configure_api_rate_limits", {"max_qps": args.qps, "burst": args.burst})
        print("Configured backend rate limits:", json.dumps(conf, indent=2))

    res_env = _http_execute(server, "subnet_data_agent", "probe_api_limits", {"sample_n": args.sample_n, "probe": args.probe})
    print("Probe result:", json.dumps(res_env, indent=2))

    # Extract nested result if present
    res = res_env.get("result", res_env)

    met_env = _http_execute(server, "subnet_data_agent", "get_api_rate_metrics", {"reset": False})
    # Extract nested metrics if present
    met_inner = met_env.get("result", met_env)
    metrics = met_inner.get("metrics", met_inner)

    print("\nSummary:")
    print(f"  Duration (s):       {res.get('duration_sec')}\n"
          f"  Total requests:     {metrics.get('total_requests')}\n"
          f"  Total retries:      {metrics.get('total_retries')}\n"
          f"  HTTP 429 count:     {metrics.get('total_429')}\n"
          f"  Status counts:      {metrics.get('status_counts')}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Probe TaoStats API rate limits")
    p.add_argument("--mode", choices=["local", "http"], default="local", help="Run direct or via backend API")
    p.add_argument("--server", default=DEFAULT_SERVER, help="Backend server base URL when --mode http")
    p.add_argument("--probe", choices=["subnets_live", "subnet_hist"], default="subnets_live", help="Which endpoint to probe")
    p.add_argument("--sample-n", type=int, default=10, help="Number of calls to issue in probe")
    p.add_argument("--qps", type=float, default=None, help="Max QPS for client-side limiter (optional)")
    p.add_argument("--burst", type=int, default=None, help="Burst size for limiter (optional)")
    args = p.parse_args()

    try:
        if args.mode == "local":
            return run_local(args)
        return run_http(args)
    except Exception as e:
        print("ERROR:", e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
