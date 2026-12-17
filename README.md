# yt-dlp-ende

A [yt-dlp](https://github.com/yt-dlp/yt-dlp) plugin that solves YouTube’s JavaScript challenges with [Ende](https://ende.sh).

YouTube’s code runs with no permissions: Ende denies it files, network, environment variables, and subprocesses.

This is an independent plugin, not part of yt-dlp. Please report problems [here](https://github.com/theende/yt-dlp-ende/issues), not to yt-dlp.



## Requirements

- yt-dlp 2026.12.06 or later
- [Ende](https://ende.sh) 2026.10.14 or later, on your `PATH` (there are no builds for Intel Macs)
- [yt-dlp-ejs](https://github.com/yt-dlp/ejs) 0.9 or later, the solver scripts: yt-dlp’s own executables and `yt-dlp[default]` include it



## Install

If you installed yt-dlp with pip, install the plugin into the same environment:

```sh
pip install git+https://github.com/theende/yt-dlp-ende
```

Otherwise, put this repository in [one of yt-dlp’s plugin folders](https://github.com/yt-dlp/yt-dlp#installing-plugins). On macOS and Linux:

```sh
git clone https://github.com/theende/yt-dlp-ende ~/.config/yt-dlp/plugins/yt-dlp-ende
```

To check that it loaded, run yt-dlp with `--verbose` on a YouTube video and look for `ende` in this line:

```
[debug] [youtube] [jsc] JS Challenge Providers: ..., ende-0.1.0 (external)
```



## Use

There’s nothing to turn on. Once installed, the plugin is tried before yt-dlp’s built-in runtimes, which stay as fallbacks.

`--js-runtimes` and `--no-js-runtimes` only affect the built-in runtimes, so `--no-js-runtimes` leaves Ende as the only one.

| Option                                                  | What it does                                                                              |
| ------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `--extractor-args "youtubejsc-ende:path=/path/to/ende"` | Uses this Ende executable instead of the one on `PATH`.                                   |
| `--extractor-args "youtube-ejs:jitless=true"`           | yt-dlp’s own setting, which Ende follows too: runs V8 without its JIT. Slower, but safer. |



## Develop

With [uv](https://docs.astral.sh/uv/) and Ende installed:

```sh
uv run pytest                  # includes a test that downloads YouTube player files
uv run pytest -m "not network" # offline
uv run ruff check
uv run ruff format
```



## License

[MIT](./LICENSE)
