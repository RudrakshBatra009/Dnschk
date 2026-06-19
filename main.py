#!/usr/bin/env python3
"""
dnschk - check a domain against multiple DNS resolvers and see if they agree

I wrote this after spending way too long debugging a "DNS propagation" issue
that turned out to be one resolver caching a stale record. Wanted something
faster than running dig three times by hand.
"""

import argparse
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import dns.resolver
import dns.exception

DEFAULT_RESOLVERS = {
    "google": "8.8.8.8",
    "cloudflare": "1.1.1.1",
    "quad9": "9.9.9.9",
    "opendns": "208.67.222.222",
}

RECORD_TYPES = ["A", "AAAA", "CNAME", "MX", "TXT", "NS"]

# ANSI colors, nothing fancy. Turned off with --no-color or if not a tty.
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"


def colorize(text, color, enabled=True):
    if not enabled:
        return text
    return f"{color}{text}{RESET}"


def get_system_resolver():
    """Try to find the system's configured DNS server. Falls back to None
    if we can't figure it out (happens on some Windows setups, sandboxed
    environments, etc.) - in that case we just skip the 'local' resolver."""
    try:
        resolvers = dns.resolver.Resolver()
        if resolvers.nameservers:
            return resolvers.nameservers[0]
    except Exception:
        pass
    return None


def query_resolver(resolver_name, resolver_ip, domain, record_type, timeout):
    """Run a single query against a single resolver. Returns a dict with
    either 'records' or 'error' set, plus timing info."""
    result = {
        "resolver": resolver_name,
        "ip": resolver_ip,
        "record_type": record_type,
        "records": None,
        "error": None,
        "elapsed_ms": None,
    }

    r = dns.resolver.Resolver(configure=False)
    r.nameservers = [resolver_ip]
    r.timeout = timeout
    r.lifetime = timeout

    start = time.monotonic()
    try:
        answer = r.resolve(domain, record_type)
        elapsed = (time.monotonic() - start) * 1000

        records = []
        for rdata in answer:
            if record_type == "MX":
                records.append(f"{rdata.preference} {rdata.exchange}")
            else:
                records.append(str(rdata))
        records.sort()  # order shouldn't matter when comparing

        result["records"] = records
        result["elapsed_ms"] = elapsed

    except dns.resolver.NXDOMAIN:
        result["error"] = "NXDOMAIN"
        result["elapsed_ms"] = (time.monotonic() - start) * 1000
    except dns.resolver.NoAnswer:
        # this is normal, e.g. querying TXT on a domain that has none
        result["records"] = []
        result["elapsed_ms"] = (time.monotonic() - start) * 1000
    except dns.exception.Timeout:
        result["error"] = "timeout"
    except Exception as e:
        result["error"] = str(e)

    return result


def run_checks(domain, record_types, resolvers, timeout, max_workers=8):
    """Fire off all (resolver, record_type) combos in parallel and collect
    results. Returns list of result dicts."""
    jobs = []
    for record_type in record_types:
        for name, ip in resolvers.items():
            jobs.append((name, ip, record_type))

    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {
            pool.submit(query_resolver, name, ip, domain, rtype, timeout): (name, rtype)
            for name, ip, rtype in jobs
        }
        for future in as_completed(futures):
            results.append(future.result())

    return results


def group_by_record_type(results):
    grouped = {}
    for r in results:
        grouped.setdefault(r["record_type"], []).append(r)
    return grouped


def records_match(results_for_type):
    """Check if all resolvers that successfully answered agree on the
    record set. Resolvers that errored are ignored for this comparison -
    we flag errors separately."""
    successful = [r for r in results_for_type if r["error"] is None]
    if len(successful) < 2:
        return True  # not enough data to disagree

    first = successful[0]["records"]
    return all(r["records"] == first for r in successful[1:])


def print_report(domain, grouped, use_color, verbose):
    any_mismatch = False
    any_errors = False

    print(f"\n{colorize('dnschk', BOLD, use_color)} - {domain}\n")

    for record_type, results in grouped.items():
        match = records_match(results)
        has_error = any(r["error"] for r in results)

        if not match:
            any_mismatch = True
        if has_error:
            any_errors = True

        status_color = GREEN
        status = "OK"
        if not match:
            status_color = RED
            status = "MISMATCH"
        elif has_error:
            status_color = YELLOW
            status = "PARTIAL"

        print(f"{colorize(record_type, BOLD, use_color):<8} "
              f"[{colorize(status, status_color, use_color)}]")

        for r in results:
            resolver_label = f"  {r['resolver']:<12} ({r['ip']})"

            if r["error"]:
                line = f"{resolver_label}  {colorize('ERROR: ' + r['error'], RED, use_color)}"
            elif not r["records"]:
                line = f"{resolver_label}  {colorize('no records', DIM, use_color)}"
            else:
                records_str = ", ".join(r["records"])
                line = f"{resolver_label}  {records_str}"

            if verbose and r["elapsed_ms"] is not None:
                timing = f"{r['elapsed_ms']:.0f}ms"
                line += f"  {colorize(timing, DIM, use_color)}"

            print(line)

        print()

    return any_mismatch, any_errors


def parse_custom_resolver(value):
    """Accepts either 'name=ip' or just 'ip' (in which case we use the ip
    as the name too). Used for --resolver args."""
    if "=" in value:
        name, ip = value.split("=", 1)
        return name.strip(), ip.strip()
    return value.strip(), value.strip()


def validate_ip(ip):
    try:
        socket.inet_aton(ip)
        return True
    except socket.error:
        try:
            socket.inet_pton(socket.AF_INET6, ip)
            return True
        except socket.error:
            return False


def build_resolver_list(args):
    resolvers = {}

    if not args.no_defaults:
        resolvers.update(DEFAULT_RESOLVERS)

    if not args.no_local:
        local_ip = get_system_resolver()
        if local_ip:
            resolvers["local"] = local_ip
        elif args.verbose:
            print("note: couldn't detect local resolver, skipping it", file=sys.stderr)

    for raw in args.resolver:
        name, ip = parse_custom_resolver(raw)
        if not validate_ip(ip):
            print(f"warning: '{ip}' doesn't look like a valid IP, skipping", file=sys.stderr)
            continue
        resolvers[name] = ip

    return resolvers


def main():
    parser = argparse.ArgumentParser(
        description="Query a domain across multiple DNS resolvers and diff the results."
    )
    parser.add_argument("domain", help="domain to check, e.g. example.com")
    parser.add_argument(
        "-t", "--type", dest="record_types", action="append",
        choices=RECORD_TYPES,
        help="record type to query (can be passed multiple times). default: A, AAAA, CNAME"
    )
    parser.add_argument(
        "-r", "--resolver", action="append", default=[],
        metavar="NAME=IP",
        help="add a custom resolver, e.g. --resolver work=10.0.0.1"
    )
    parser.add_argument(
        "--no-defaults", action="store_true",
        help="skip the built-in google/cloudflare/quad9/opendns resolvers"
    )
    parser.add_argument(
        "--no-local", action="store_true",
        help="skip trying to detect and include your system's configured resolver"
    )
    parser.add_argument(
        "--timeout", type=float, default=3.0,
        help="per-query timeout in seconds (default: 3.0)"
    )
    parser.add_argument(
        "--no-color", action="store_true",
        help="disable colored output"
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="show query timing and extra diagnostic info"
    )
    parser.add_argument(
        "--fail-on-mismatch", action="store_true",
        help="exit with non-zero status if any resolvers disagree (useful in CI/scripts)"
    )

    args = parser.parse_args()

    record_types = args.record_types or ["A", "AAAA", "CNAME"]
    use_color = not args.no_color and sys.stdout.isatty()

    resolvers = build_resolver_list(args)
    if not resolvers:
        print("no resolvers to query - check your --no-defaults/--no-local flags", file=sys.stderr)
        sys.exit(1)

    if args.verbose:
        print(f"querying {len(resolvers)} resolvers for {len(record_types)} record type(s)...",
              file=sys.stderr)

    results = run_checks(args.domain, record_types, resolvers, args.timeout)
    grouped = group_by_record_type(results)

    any_mismatch, any_errors = print_report(args.domain, grouped, use_color, args.verbose)

    if any_mismatch:
        print(colorize("⚠ resolvers disagree on at least one record type", YELLOW, use_color))
    if any_errors:
        print(colorize("⚠ at least one resolver returned an error", YELLOW, use_color))
    if not any_mismatch and not any_errors:
        print(colorize("✓ all resolvers agree", GREEN, use_color))

    if args.fail_on_mismatch and any_mismatch:
        sys.exit(2)


if __name__ == "__main__":
    main()