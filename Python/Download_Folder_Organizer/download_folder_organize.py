"""Organize a Downloads folder into category subdirectories by file extension."""

from __future__ import annotations

import argparse
import filecmp
import logging
import shutil
import time
from pathlib import Path

logger = logging.getLogger(__name__)

FILE_TYPES: dict[str, set[str]] = {
    "Images": {"jpeg", "jpg", "tiff", "gif", "bmp", "png", "bpg", "svg", "heif", "heic", "webp", "psd"},
    "Videos": {"mkv", "avi", "flv", "wmv", "mov", "mp4", "webm", "vob", "mng", "qt", "mpg", "mpeg", "3gp"},
    "Files": {
        "oxps", "epub", "pages", "docx", "doc", "fdf", "ods", "odt", "pwi", "xsn",
        "xps", "dotx", "docm", "dox", "rvg", "rtf", "rtfd", "wpd", "xls", "xlsx",
        "ppt", "pptx", "csv", "txt", "md",
    },
    "Archives": {"zip", "a", "ar", "cpio", "iso", "tar", "gz", "rz", "7z", "dmg", "rar", "xar"},
    "Audio": {"aac", "aa", "dvf", "m4a", "m4b", "m4p", "mp3", "msv", "ogg", "oga", "raw", "vox", "wav", "wma", "flac"},
    "Software": {"exe", "msi", "pkg", "deb", "rpm", "appimage"},
    "PDF": {"pdf"},
    "Miscellaneous": set(),
}

IGNORED_EXTENSIONS: set[str] = {"crdownload", "part", "tmp", "download"}

EXTENSION_TO_CATEGORY: dict[str, str] = {
    ext: category
    for category, extensions in FILE_TYPES.items()
    for ext in extensions
}


def ensure_category_folders(download_dir: Path, dry_run: bool = False) -> None:
    """Create destination category folders if they do not exist."""
    for folder in FILE_TYPES:
        target = download_dir / folder
        if not target.exists():
            logger.info("Creating folder: %s", target)
            if not dry_run:
                target.mkdir(parents=True, exist_ok=True)


def get_category(file_path: Path) -> str:
    """Return the destination category name for a file based on its extension."""
    ext = file_path.suffix.lower().lstrip(".")
    if not ext:
        return "Miscellaneous"
    return EXTENSION_TO_CATEGORY.get(ext, "Miscellaneous")


def unique_destination(dst_path: Path) -> Path:
    """Return a non-colliding destination path by appending a counter suffix."""
    counter = 1
    while True:
        candidate = dst_path.with_name(f"{dst_path.stem} ({counter}){dst_path.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def should_skip(entry: Path) -> bool:
    """Return True for directories, hidden files, and in-progress downloads."""
    if not entry.is_file():
        return True
    if entry.name.startswith("."):
        return True
    ext = entry.suffix.lower().lstrip(".")
    return ext in IGNORED_EXTENSIONS


def move_file(src_path: Path, category_dir: Path, dry_run: bool = False) -> Path | None:
    """Move src_path into category_dir, deduplicating identical files and renaming collisions."""
    dst_path = category_dir / src_path.name

    if dst_path.exists() and dst_path.is_file():
        if filecmp.cmp(src_path, dst_path, shallow=False):
            logger.info("Duplicate file removed: %s (matches %s)", src_path.name, dst_path)
            if not dry_run:
                src_path.unlink()
            return None
        dst_path = unique_destination(dst_path)

    logger.info("Moving %s -> %s", src_path.name, dst_path)
    if not dry_run:
        shutil.move(str(src_path), str(dst_path))
    return dst_path


def organize_directory(download_dir: Path, dry_run: bool = False) -> int:
    """Organize all eligible top-level files in download_dir and return count processed."""
    if not download_dir.is_dir():
        raise FileNotFoundError(f"Download directory does not exist: {download_dir}")

    ensure_category_folders(download_dir, dry_run=dry_run)
    processed = 0

    for entry in sorted(download_dir.iterdir()):
        if should_skip(entry):
            continue
        category = get_category(entry)
        move_file(entry, download_dir / category, dry_run=dry_run)
        processed += 1

    return processed


def watch_directory(download_dir: Path, dry_run: bool = False) -> None:
    """Watch download_dir for new or renamed top-level files and organize them."""
    try:
        from watchdog.events import FileSystemEventHandler
        from watchdog.observers import Observer
    except ImportError as exc:
        raise RuntimeError(
            "watchdog is required for watch mode. Install it with: pip install -r requirements.txt"
        ) from exc

    class DownloadEventHandler(FileSystemEventHandler):
        def _handle(self, path_str: str) -> None:
            path = Path(path_str)
            if path.parent != download_dir or should_skip(path):
                return
            category = get_category(path)
            try:
                move_file(path, download_dir / category, dry_run=dry_run)
            except OSError as err:
                logger.warning("Failed to organize %s: %s", path.name, err)

        def on_created(self, event) -> None:
            if not event.is_directory:
                self._handle(event.src_path)

        def on_moved(self, event) -> None:
            if not event.is_directory:
                self._handle(event.dest_path)

    organize_directory(download_dir, dry_run=dry_run)
    observer = Observer()
    observer.schedule(DownloadEventHandler(), str(download_dir), recursive=False)
    observer.start()
    logger.info("Watching %s (Ctrl+C to stop)...", download_dir)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Organize a Downloads folder by file extension.")
    parser.add_argument(
        "--path",
        type=Path,
        default=Path.home() / "Downloads",
        help="Target directory to organize (default: ~/Downloads)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Organize existing files once and exit without watching.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Log planned actions without creating folders or moving files.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s: %(message)s",
    )
    target_dir = args.path.expanduser().resolve()

    if args.once:
        count = organize_directory(target_dir, dry_run=args.dry_run)
        logger.info("Processed %d file(s).", count)
        return 0

    watch_directory(target_dir, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
