"""Bounded guest collector. The notebook displays this source for the administrator."""

import argparse
from datetime import datetime, timedelta, timezone
import ipaddress
import json
import os
import re
import subprocess
import time


def utc():
    return datetime.now(timezone.utc)


def emit(**values):
    print(json.dumps(values, sort_keys=True), flush=True)


def probe(args):
    if args.method == "icmp":
        argv = [
            "ping",
            "-6" if args.ip.version == 6 else "-4",
            "-n",
            "-c",
            "1",
            "-W",
            "1",
            "-I",
            args.interface,
            str(args.ip),
        ]
    else:
        address = "[{}]".format(args.ip) if args.ip.version == 6 else str(args.ip)
        argv = [
            "curl",
            "--disable",
            "--globoff",
            "--silent",
            "--show-error",
            "--head",
            "--max-time",
            "1",
            "--noproxy",
            "*",
            "--interface",
            args.interface,
            "--resolve",
            "{}:{}:{}".format(args.name, args.port, address),
            "--output",
            os.devnull,
            "--write-out",
            "%{http_code} %{time_total}",
            "https://{}:{}{}".format(args.name, args.port, args.path),
        ]
    try:
        result = subprocess.run(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=1.5,
            env=dict(os.environ, LC_ALL="C"),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "missing", None
    output = result.stdout.decode("ascii", "replace")
    if args.method == "icmp":
        match = re.search(r"\btime=([0-9]+(?:\.[0-9]+)?)\s*ms\b", output)
        if result.returncode == 1:
            return "failure", None
        if result.returncode == 0 and match:
            return "success", float(match.group(1))
    else:
        fields = output.split()
        if result.returncode == 0 and len(fields) == 2:
            if fields[0] != args.status:
                return "failure", None
            return "success", float(fields[1]) * 1000
        if result.returncode in (7, 28):
            return "failure", None
    return "missing", None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("icmp", "https"))
    parser.add_argument("interface")
    parser.add_argument("ip", type=ipaddress.ip_address)
    parser.add_argument("interval_ms", type=int)
    parser.add_argument("samples", type=int)
    parser.add_argument("cap_ms", type=int)
    parser.add_argument(
        "--allowed-ip", action="append", type=ipaddress.ip_address, required=True
    )
    parser.add_argument("--name")
    parser.add_argument("--port", type=int)
    parser.add_argument("--path")
    parser.add_argument("--status")
    a = parser.parse_args()
    if (
        a.ip not in a.allowed_ip
        or a.ip.is_loopback
        or a.ip.is_unspecified
        or a.ip.is_link_local
        or a.ip.is_multicast
    ):
        parser.error("Use a qualified off-guest address for the reviewed endpoint.")
    if not (
        2000 <= a.interval_ms <= 60000
        and 2 <= a.samples <= 600
        and (a.samples - 1) * a.interval_ms + 1600 <= a.cap_ms <= 600000
    ):
        parser.error(
            "Allow at least 2 s between slots and 1.6 s for the last probe inside the cap."
        )
    if a.method == "https" and not (
        a.name
        and re.fullmatch(r"[A-Za-z0-9.-]+", a.name)
        and a.port
        and 1 <= a.port <= 65535
        and a.path
        and a.path.startswith("/")
        and a.status
        and re.fullmatch(r"[1-5][0-9]{2}", a.status)
    ):
        parser.error(
            "HTTPS needs the reviewed DNS name, port, path and exact HTTP status."
        )
    zero = time.monotonic()
    start = utc()
    emit(started_at=start.isoformat(), pid=os.getpid())
    for slot in range(a.samples):
        offset = slot * a.interval_ms / 1000
        time.sleep(max(0, zero + offset - time.monotonic()))
        observed = utc()
        elapsed = time.monotonic() - zero
        result, latency = "missing", None
        if elapsed + 1.5 <= min(offset + a.interval_ms / 1000, a.cap_ms / 1000):
            result, latency = probe(a)
        emit(
            index=slot + 1,
            scheduled_at=(
                start + timedelta(milliseconds=slot * a.interval_ms)
            ).isoformat(),
            observed_at=None if result == "missing" else observed.isoformat(),
            result=result,
            latency_ms=latency,
        )
    emit(ended_at=utc().isoformat())


if __name__ == "__main__":
    main()
