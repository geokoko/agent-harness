# Release 3.1.0

## Added

- JSON log output.
- A `--dry-run` flag.
- Shell completion for zsh.

## Changed

- The config file moved from `~/.toolrc` to `~/.config/tool/config.toml`.
- Python 3.10 is now the minimum.

## Fixed

- A race when two processes take the lock file.
- A typo in the `--help` text.
- A memory leak in the file watcher.
