# Download_Folder_Organizer

Cross-platform Python script to declutter a Downloads folder by sorting files into category subdirectories (`Images`, `Videos`, `Files`, `Archives`, `Audio`, `Software`, `PDF`, `Miscellaneous`).

## Features

- Works on macOS, Linux, and Windows (`pathlib.Path`, defaults to `~/Downloads`).
- Case-insensitive extension matching; unknown or extensionless files go to `Miscellaneous`.
- Skips hidden files and in-progress browser downloads (`.crdownload`, `.part`, `.tmp`, `.download`).
- Deduplicates identical files and auto-renames name collisions (`file (1).ext`).
- Supports one-shot (`--once`), dry-run (`--dry-run`), and continuous `watchdog` mode.

## Setup

```shell
pip install -r requirements.txt
```

> Note: `--once` mode uses only the Python standard library and works without `watchdog`.

## Usage

```shell
# Organize ~/Downloads once (preview first with --dry-run)
python download_folder_organize.py --once --dry-run
python download_folder_organize.py --once

# Watch a custom folder continuously
python download_folder_organize.py --path /path/to/Downloads
```
