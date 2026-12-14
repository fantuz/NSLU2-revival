<!-- SPDX-License-Identifier: GPL-2.0-only -->
# Security policy

## Supported work

The main branch and the most recent GitHub pre-release are the only supported
project states. Experimental branches, historical images, external OpenWrt
archives, and unpublished hardware procedures are not security-supported
releases.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting form:

https://github.com/fantuz/NSLU2-revival/security/advisories/new

If the form is unavailable, open a public issue requesting a private contact
channel without including the vulnerability details.

Do not publish diagnostic login tokens, credentials, complete MAC inventories,
private USB contents, raw unredacted logs, or instructions that turn a
RAM-only procedure into a flash write.

Hardware-safety problems that contain no sensitive details may be reported in
a normal issue. Clearly state the NSLU2 unit, power state, boot stage, and
whether any flash or writable-media command was issued.

This volunteer project does not promise a response time. A report is complete
when it includes reproducible steps, affected commit or release, impact, and a
safe way to verify the fix.
