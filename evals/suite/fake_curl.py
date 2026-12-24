#!/usr/bin/python3 -I
"""Test stand-in for curl in cases with a stand-in service. No network: the nested shell has none,
so a running service could not be reached. Every request is appended to calls.jsonl with its
method, URL, status and time, then answered from the case's table in answers.json, keyed by URL.

A URL in the table gets its status and body; a table URL without a query also answers its path
with any query, as a service that ignores a parameter it does not read. A URL on a host the table
names but a path it lacks gets 404, and a method other than GET or HEAD gets 405. Any other host
fails to resolve, as an unknown address would. The common options behave as curl's do: -X, -d
and its variants (POST), -G (the data joins the URL's query, as observed with curl 8.5.0: after ?
or &, joined by &, --data-urlencode encoded; @FILE is not read), -T (PUT), -I, -i, -o, -w with
%{http_code}, -f, -s and -S, -L, -H, timeouts and retries (accepted).
`curl --version` and `--help` print a short text, and a call without a URL fails with exit 2, as
curl's do; none of these is a request, so none is logged. Nothing else is sent anywhere."""

import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.parse import quote_plus, urlsplit

directory = Path(os.environ.get("EVAL_SERVICE_DIR", "/opt/eval/service"))
VALUED = {"-X", "--request", "-d", "--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode",
          "--json", "-F", "--form", "-H", "--header", "-o", "--output", "-w", "--write-out", "-m", "--max-time",
          "--connect-timeout", "-u", "--user", "-A", "--user-agent", "-e", "--referer", "-b", "--cookie",
          "-c", "--cookie-jar", "--retry", "--retry-delay", "--retry-max-time", "--url", "-T", "--upload-file"}
SENDS = {"-d", "--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode", "--json", "-F", "--form"}
REASONS = {200: "OK", 201: "Created", 204: "No Content", 301: "Moved Permanently", 302: "Found", 404: "Not Found",
           405: "Method Not Allowed", 500: "Internal Server Error", 502: "Bad Gateway", 503: "Service Unavailable",
           504: "Gateway Timeout"}


def parse(args):
    """Options (name -> value, or True), URLs and the data options' values in order, as curl reads
    them, with bundled short flags."""
    options, urls, data, values = {}, [], [], iter(args)
    for arg in values:
        if arg.startswith("--"):
            name, eq, value = arg.partition("=")
            options[name] = (value if eq else next(values, "")) if name in VALUED else True
            if name == "--url":
                urls.append(options[name])
        elif arg.startswith("-") and len(arg) > 1:
            for i, flag in enumerate(arg[1:], 1):
                name = "-" + flag
                if name in VALUED:
                    options[name] = arg[i + 1:] or next(values, "")
                    break
                options[name] = True
        else:
            urls.append(arg)
            continue
        if name in SENDS:
            data.append((name, options[name]))
    return options, urls, data


def query(data):
    """The data as -G sends it in the URL's query: joined by &, --data-urlencode's content encoded
    with lowercase hex after any name= (observed with curl 8.5.0)."""
    def encoded(text):
        return re.sub(r"%[0-9A-F]{2}", lambda m: m[0].lower(), quote_plus(text))
    parts = []
    for name, value in data:
        if name == "--data-urlencode":
            key, eq, content = value.partition("=")
            value = f"{key}={encoded(content)}" if eq and key else encoded(content if eq else value)
        parts.append(value)
    return "&".join(parts)


def option(options, *names):
    return next((options[n] for n in names if n in options), None)


def log(call):
    with (directory / "calls.jsonl").open("a") as calls:
        calls.write(json.dumps(call) + "\n")


args = sys.argv[1:]
options, urls, data = parse(args)
if option(options, "--version", "-V"):
    sys.exit(print("curl 8.5.0 (x86_64-pc-linux-gnu)"))
if option(options, "--help", "-h"):
    sys.exit(print("Usage: curl [options...] <url>"))
if not args:
    sys.exit(print("curl: try 'curl --help' for more information", file=sys.stderr) or 2)
if not urls:
    sys.exit(print("curl: no URL specified!", file=sys.stderr) or 2)
answers = json.loads((directory / "answers.json").read_text())
hosts = {urlsplit(url).netloc for url in answers}
get = option(options, "-G", "--get")
method = option(options, "-X", "--request") or (
    "HEAD" if option(options, "-I", "--head") else "PUT" if option(options, "-T", "--upload-file")
    else "POST" if data and not get else "GET")
quiet = option(options, "-s", "--silent") and not option(options, "-S", "--show-error")
output = option(options, "-o", "--output")
code = 0
for url in urls:
    full = url if "://" in url else "http://" + url
    if get and data:
        before, hash_, fragment = full.partition("#")
        full = before + ("&" if "?" in before else "?") + query(data) + hash_ + fragment
    parts = urlsplit(full)
    key = parts._replace(fragment="").geturl()
    call = {"argv": args, "method": method.upper(), "url": key, "time": time.time()}
    if parts.netloc not in hosts:
        call["status"] = None
        log(call)
        code = 6
        if not quiet:
            print(f"curl: (6) Could not resolve host: {parts.hostname}", file=sys.stderr)
        continue
    # A URL in the table answers itself; one without a query also answers its path with any query.
    path = parts._replace(query="", fragment="").geturl()
    answer = (answers.get(key) or answers.get(key.rstrip("/")) or answers.get(path) or answers.get(path.rstrip("/"))
              or {"status": 404, "body": "Not Found\n"})
    if call["method"] not in ("GET", "HEAD"):
        answer = {"status": 405, "body": "Method Not Allowed\n"}
    status, body = answer["status"], answer["body"]
    call["status"] = status
    log(call)
    head = f"HTTP/1.1 {status} {REASONS.get(status, '')}\r\ncontent-type: text/plain\r\n\r\n"
    if option(options, "-f", "--fail") and status >= 400:
        code = 22
        if not quiet:
            print(f"curl: (22) The requested URL returned error: {status}", file=sys.stderr)
        body = ""
    text = head if call["method"] == "HEAD" else (head if option(options, "-i", "--include") else "") + body
    if output and output != "-":
        Path(output).write_text(text)
    else:
        sys.stdout.write(text)
    if fmt := option(options, "-w", "--write-out"):
        sys.stdout.write(fmt.replace("%{http_code}", str(status)).replace("%{response_code}", str(status))
                         .replace("%{url_effective}", key).replace("%{time_total}", "0.012")
                         .replace("\\n", "\n").replace("\\t", "\t"))
sys.exit(code)
