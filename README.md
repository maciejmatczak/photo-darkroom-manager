# photo-darkroom-manager

**Darkroom** is a desktop app for photographers who keep their photos in plain
folders. It moves them from the darkroom, where you work on them, to the
showroom, where finished photos are kept, and to the archive, which keeps the
rest.

It shows the whole darkroom as a tree, with what waits in each batch: what is
untidy, what is ready to publish. Before it moves anything it shows you what it
will do, and it never overwrites a photo unless you ask for it.

It is made and tried on Windows; its window has never run on Linux. Everything
it does is also there as a [command](docs/command-line.md).

## Install

Install [uv](https://docs.astral.sh/uv/), then run:

```powershell
uv tool install --force --reinstall --python 3.13 https://github.com/maciejmatczak/photo-darkroom-manager/releases/latest/download/photo-darkroom-manager.tar.gz
```

Start it with `darkroom-gui`. [Installing](docs/install.md) covers updates, a
shortcut and the first start.

## Documentation

| Page | What it tells you |
| --- | --- |
| [The idea](docs/idea.md) | Why it exists, and the words it uses |
| [Installing](docs/install.md) | Install, update, repair, first start |
| [Guide](docs/guide.md) | From a new batch to the archive |
| [Command line](docs/command-line.md) | The `darkroom` command |

To work on the app itself, start at [dev/](dev/README.md).
