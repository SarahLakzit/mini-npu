# Computer Setup Record

**Inspection date:** 2026-11-30  
**Scope:** Read-only inspection and Step 1 documentation. No software was installed.

## What we checked

| Item | What we found | Simple meaning |
|---|---|---|
| Operating system | macOS 26.5.2, build 25F84 | The Mac operating system version. |
| Processor architecture | `arm64` | The Mac uses 64-bit ARM instructions (the processor's command language). |
| Total RAM | 8 GiB = 8,589,934,592 bytes | RAM (random-access memory) is short-term working space for running programs. |
| Current memory snapshot | macOS reported 52% system-wide memory free | This changes constantly; it is a snapshot, not a permanent amount of free RAM. |
| Main data storage | About 10 GiB free out of 228 GiB; 95% capacity in use | Free storage is space left on the internal drive. This is currently low. |
| Python | Installed: `/usr/local/bin/python3` is Python 3.12.6; Apple system Python 3.9.6 is also present | Python is a programming language useful for the future trusted answer key. |
| Python in our command session | Python 3.12.16 supplied by Kimi | This is separate from your own `/usr/local/bin/python3` installation. |
| Git | Installed: Git 2.50.1 (Apple Git-155) | Git records project changes and checkpoints. Apple Command Line Tools are configured. |
| VS Code | Not found by our checks | The `code` command was not on `PATH`, the app was not in standard Applications folders, and the app index returned no match. This does not rule out an unusual custom location. |

## What this means for Mini-NPU

- The computer is suitable for Step 1's text, configuration, and arithmetic work.
- We should remain lightweight: **no model weights, heavy chip tools, or cloud resources were downloaded or installed**.
- Before later physical-layout work, we should revisit the low free storage and request permission before installing anything.
- VS Code is optional for Step 1. Installing it requires your explicit permission.

## Reproducing the inspection

These commands only read information:

```bash
sw_vers
uname -m
sysctl -n hw.memsize
df -h /System/Volumes/Data
memory_pressure
/usr/local/bin/python3 --version
/usr/bin/git --version
command -v code
```

`PATH` is the list of folders the terminal searches when you type a command. A missing `code` command can mean VS Code is absent or only that its terminal command was not configured, so we also checked app locations and the app index.
