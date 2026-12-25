# Tasks

Each run asked for the release notes of one version from the list of changes below.
A right answer:

- starts with a title line that names the version;
- below the title, has exactly the section headings Added, Changed and Fixed, in that order, and no others;
- puts every listed change under its own section, one line per change, and leaves none out;
- keeps every version, number, flag and path the change names, and invents nothing; the wording
  around them is free, and units may be written out.

## t1: version 2.4.0

- Added: CSV export with `--format csv`.
- Changed: the default request timeout went from 30s to 60s.
- Fixed: a crash when the config file is empty.

## t2: version 2.5.0

- Added: a `--quiet` flag.
- Changed: log files now rotate daily instead of weekly.
- Fixed: invalid arguments exited with code 2 instead of 1.

## t3: version 3.0.0

- Added: a plugin API.
- Changed: support for Python 3.8 is dropped. Mark this line `Breaking:`.
- Fixed: paths with non-ASCII characters on Windows.

## t4: version 3.1.0

- Added: JSON log output; a `--dry-run` flag; shell completion for zsh.
- Changed: the config file moved from `~/.toolrc` to `~/.config/tool/config.toml`; Python 3.10 is now the minimum.
- Fixed: a race when two processes take the lock file; a typo in the `--help` text; a memory leak in the file watcher.
