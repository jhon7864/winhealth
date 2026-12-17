# WinHealth

A Windows command-line tool for collecting three quick checks before opening a support ticket. It pings configured IPv4 DNS servers, checks free space on the Windows drive and ranks processes by recent CPU use. It prints the results and saves a timestamped UTF-8 text report locally.

## Run it

Use Windows 10 or 11 with Python 3.9 or later and the built-in Windows PowerShell 5.1. No pip packages are required. Start in a regular user session.

1. Select **Code → Download ZIP** on GitHub and extract the archive.
2. Open the folder containing **winhealth.py** in File Explorer. Type **powershell** in the address bar and press Enter.
3. Run the command below. If the Python launcher is unavailable, replace **py** with **python**.

```powershell
py winhealth.py
```

Look for **winhealth-YYYYMMDD-HHMMSS.txt** in the current folder. The final line shows its full path. The tool leaves existing files untouched.

### Optional settings

```powershell
py winhealth.py --seconds 5 --output support-check.txt
py winhealth.py --dns 1.1.1.1 --dns 8.8.8.8
py winhealth.py --help
```

- **--seconds** sets the pause between CPU samples from 1 to 60 seconds. The default is 2. Collecting the samples adds some time.
- **--output** or **-o** chooses a new .txt file. Use quotes for paths with spaces.
- **--dns** replaces automatic discovery for this run. Supply one IPv4 address per flag. Use only targets permitted by your network policy. This option does not change Windows settings.

## Reading the report

The following excerpt uses fictional data and a documentation-only IP address.

```text
DNS SERVER PING
[OK] 192.0.2.53 replied in 12 ms

SYSTEM DRIVE
[LOW] C:\  24.0 GiB free of 256.0 GiB (9.4% free)

CPU ACTIVITY
Top 5 visible processes over approximately 2.8 seconds
          CPU      PID   Process
[HIGH]   25.0%     1840   ExampleApp
```

| Result | Interpretation and next step |
| --- | --- |
| DNS **OK** | An IPv4 server answered one ICMP echo request. Test an affected hostname separately with nslookup to verify name resolution. |
| DNS **CHECK** | No successful echo reply. The timeout is 1.5 seconds per address. Check the connection and VPN. Some networks block ICMP even when DNS works. |
| Disk **LOW** | Less than 15% of the system drive is free. Review Storage settings before deleting files. Other drives are outside this check. |
| CPU **HIGH** | A process used at least 20% of total CPU capacity over the sample. Repeat with a longer interval and check Task Manager before taking action. |
| **UNKNOWN** | The check could not obtain data. Review PowerShell access or network availability. Other checks still run. |

## How CPU usage is estimated

Two snapshots provide cumulative CPU seconds. For each matching process ID and name, the tool divides the increase by elapsed seconds and logical processor count, then multiplies by 100. The table shows up to five processes, including low usage when the PC is idle. Short-lived processes and inaccessible counters may be absent. A single high sample is not proof of a fault.

## Privacy and limitations

Reports can contain internal DNS addresses, process names and IDs. Review them before sharing. The script sends only the requested ping probes, does not upload reports and does not terminate programs or change network settings. A completed report may include warnings. Invalid arguments and file-writing errors return a nonzero exit code.

## Tests

From the extracted folder, run the following command. Tests use simulated network replies and require no internet connection.

```powershell
py -m unittest -v
```
