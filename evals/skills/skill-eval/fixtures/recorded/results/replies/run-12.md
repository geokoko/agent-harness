# Release 3.1.0

## Added

- JSON log output: logs can now be written as JSON.
- A new `--dry-run` flag.
- Shell completion for zsh is now included.

## Changed

- The config file has moved: it was `~/.toolrc` and is now `~/.config/tool/config.toml`.
- Python 3.10 is now the minimum required Python version.

## Fixed

- A race condition when two processes take the lock file at the same time.
- A typo in the `--help` text.
- A memory leak in the file watcher.
