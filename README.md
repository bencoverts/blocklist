# Blocklist Kominfo

An automatically collected, uncensored Kominfo blocklist, used by
[CheckDomain](https://github.com/Skiddle-ID/checkdomain).

## Download the lists

For integrations, prefer the complete files from [Releases](https://github.com/bencoverts/blocklist/releases)
when available: `domains.txt` (domains), `ipaddress_isp.txt` (IP addresses), and
`situs_judi.txt` (gambling-site domains). If no release is available, use the
checked-in snapshot below. Check the release date or snapshot's **Last Updated**
time before relying on its freshness; an automated schedule does not guarantee
that an update succeeded.

### Use the checked-in snapshot

The large lists are split into numbered parts. Download **all parts** of the list
you need, or clone this repository:

- **Domains:** [part 001](domains_001.txt), [part 002](domains_002.txt),
  [part 003](domains_003.txt), [part 004](domains_004.txt).
- **IP addresses:** [ipaddress_isp.txt](ipaddress_isp.txt) (complete file).
- **Gambling-site domains:** [part 001](situs_judi_001.txt),
  [part 002](situs_judi_002.txt).

For individual files, use GitHub's **Download raw file** control rather than
copying the file preview, which may be truncated for these large lists.

From the directory containing the downloaded parts, reconstruct each domain list
in a POSIX shell (Linux, macOS, or Git Bash):

```sh
cat domains_[0-9][0-9][0-9].txt > domains.txt
cat situs_judi_[0-9][0-9][0-9].txt > situs_judi.txt
```

The parts are split by **byte size**, not by line: an entry can span two files.
Concatenate them in numeric order without adding separators or newlines. Do not
import individual parts as independent blocklists. `ipaddress_isp.txt` needs no
reassembly.

### Check an entry locally

After reconstruction, each file contains one entry per line. Match a full entry,
not a substring, to avoid matching unrelated domains:

```sh
grep -Fxi -- 'example.com' domains.txt
grep -Fx -- '192.0.2.1' ipaddress_isp.txt
```

Replace the examples with a bare domain (no `https://` or path) or an IP address.
`grep` prints a matching entry and exits with status `0`; no match produces no
output and status `1`. A lookup only checks this snapshot, not the live blocklist.

## Snapshot summary

<!-- SUMMARY:START -->
### 🧾 Blocklist Summary (Last Updated: 2025-08-11 22:26:44)

| List         | Entries |
|--------------|---------|
| Domains      | 7482387 |
| IP Address   | 95840 |
| Situs Judi   | 3088629 |

<!-- SUMMARY:END -->
---
<!-- License + Copyright -->
<p  align="center">
  <i>© <a href="https://skiddle.id">Skiddle ID</a> 2025</i><br>
  <i>Licensed under <a href="LICENSE">MIT</a></i>
</p>
