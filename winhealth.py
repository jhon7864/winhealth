"""WinHealth: a read-only Windows support snapshot using the standard library."""
import argparse
import ipaddress
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime


def powershell(script):
    """Run fixed PowerShell code without profiles and decode its JSON response."""
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    prefix = "$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; "
    result = subprocess.run(
        [str(exe), "-NoProfile", "-NonInteractive", "-Command", prefix + script],
        capture_output=True, timeout=15, check=True,
    )
    return json.loads(result.stdout.decode("utf-8-sig"))


def dns_servers():
    return powershell("""
    $ips = @([System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
        Where-Object { $_.OperationalStatus -eq 'Up' } |
        ForEach-Object { $_.GetIPProperties().DnsAddresses } |
        Where-Object { $_.AddressFamily -eq 'InterNetwork' } |
        ForEach-Object { $_.ToString() } | Sort-Object -Unique)
    ConvertTo-Json -InputObject $ips -Compress
    """)


def ping(address):
    ip = ipaddress.IPv4Address(address)
    # Only a validated dotted IPv4 literal enters the PowerShell command.
    result = powershell(
        "$p = New-Object System.Net.NetworkInformation.Ping; "
        f"$reply = $p.Send('{ip}', 1500); "
        "@{ok=($reply.Status -eq 'Success'); ms=$reply.RoundtripTime; "
        "status=$reply.Status.ToString()} | ConvertTo-Json -Compress"
    )
    if result["ok"]:
        return f"[OK] {ip} replied in {result['ms']} ms"
    return f"[CHECK] {ip} returned {result['status']}"


def disk_line(root, total, free):
    if total <= 0:
        return "[UNKNOWN] No disk capacity reported"
    pct = 100 * free / total
    flag = "LOW" if pct < 15 else "OK"
    return (f"[{flag}] {root}  {free / 2**30:.1f} GiB free of "
            f"{total / 2**30:.1f} GiB ({pct:.1f}% free)")


def snapshot():
    rows = powershell("""
    $rows = @(Get-Process | Where-Object {
        $_.Id -ne 0 -and $null -ne $_.CPU -and $_.Id -ne $PID
    } | Select-Object Id,ProcessName,CPU)
    ConvertTo-Json -InputObject $rows -Compress
    """)
    return {(row["Id"], row["ProcessName"]): float(row["CPU"]) for row in rows}


def rank(before, after, elapsed, cores):
    """Normalise cumulative CPU time to a percentage of the whole machine."""
    values = []
    for key in before.keys() & after.keys():
        delta = after[key] - before[key]
        if delta >= 0:
            values.append((min(100.0, 100 * delta / elapsed / cores), *key))
    return sorted(values, key=lambda row: (-row[0], row[1]))


def cpu_lines(seconds):
    start = time.monotonic()
    first = snapshot()
    middle = time.monotonic()
    time.sleep(seconds)
    second_start = time.monotonic()
    second = snapshot()
    elapsed = ((second_start - start) + (time.monotonic() - middle)) / 2
    rows = rank(first, second, elapsed, os.cpu_count() or 1)
    if not rows:
        return ["[UNKNOWN] No processes available in both samples"]
    out = [f"Top 5 visible processes over approximately {elapsed:.1f} seconds",
           "          CPU      PID   Process"]
    for pct, pid, name in rows[:5]:
        flag = "[HIGH]" if pct >= 20 else "      "
        out.append(f"{flag} {pct:6.1f}% {pid:8d}   {name}")
    return out


ERRORS = (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError)


def report(servers, seconds):
    lines = ["WINHEALTH | Windows diagnostic report",
             datetime.now().astimezone().isoformat(timespec="seconds"), "", "DNS SERVER PING"]
    try:
        targets = servers or dns_servers()
        if not targets:
            lines.append("[UNKNOWN] No IPv4 DNS servers found. Try --dns ADDRESS.")
        for address in dict.fromkeys(targets):
            try:
                lines.append(ping(address))
            except ERRORS as exc:
                lines.append(f"[UNKNOWN] {address} ping unavailable ({type(exc).__name__})")
    except ERRORS:
        lines.append("[UNKNOWN] DNS discovery failed. Try --dns ADDRESS.")
    lines += ["Ping measures reachability only. ICMP may be blocked.", "", "SYSTEM DRIVE"]
    try:
        root = os.environ.get("SystemDrive", "C:") + os.sep
        usage = shutil.disk_usage(root)
        lines.append(disk_line(root, usage.total, usage.free))
    except OSError:
        lines.append("[UNKNOWN] Unable to read drive capacity")
    lines += ["LOW indicates less than 15% free.", "", "CPU ACTIVITY"]
    try:
        lines.extend(cpu_lines(seconds))
    except ERRORS:
        lines.append("[UNKNOWN] Cannot sample processes. Check PowerShell access.")
    lines += ["HIGH indicates at least 20% of total CPU capacity during this sample.",
              "Repeat before investigating sustained load. Review private details before sharing."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dns", action="append", type=ipaddress.IPv4Address,
                        help="IPv4 DNS server to ping instead of auto-discovery. Repeat as needed.")
    parser.add_argument("--seconds", type=int, default=2, help="Pause between CPU samples (1-60)")
    parser.add_argument("-o", "--output", type=Path, help="New .txt file to create")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("WinHealth requires Windows.")
    if not 1 <= args.seconds <= 60:
        parser.error("--seconds must be between 1 and 60")
    path = args.output or Path(datetime.now().strftime("winhealth-%Y%m%d-%H%M%S.txt"))
    if path.suffix.lower() != ".txt":
        parser.error("Choose a .txt output path")
    text = report(args.dns, args.seconds)
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(text)
    except FileExistsError:
        parser.error("Report already exists. Choose a new filename.")
    except OSError as exc:
        parser.error(f"Unable to save report: {exc}")
    print(text)
    print(f"Saved to {path.resolve()}")


if __name__ == "__main__":
    main()
