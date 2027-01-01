# Releases

## The package

`uv build` needs the built page and fails without it. It makes a wheel and a
source package; installing either needs no Node, as both hold the built page.
`uv sync` installs from the source and needs neither.

## Checking an installed package

On Windows, before a release that changed what is packaged or how the window
starts. Install into scratch folders, never over your own tools, and give every
run of the installed programs a home folder: without one they use your real
settings and logs. In PowerShell, with `C:\scratch` standing for any folder
made for this, and `VERSION` for the one just built:

```powershell
uv build --out-dir C:\scratch\dist
$env:UV_TOOL_DIR = "C:\scratch\tools"; $env:UV_TOOL_BIN_DIR = "C:\scratch\bin"
uv tool install --force --reinstall --python 3.13 C:\scratch\dist\photo_darkroom_manager-VERSION-py3-none-any.whl
$env:PHOTO_DARKROOM_MANAGER_HOME = "C:\scratch\home"
```

Then, from a folder outside the checkout, use `C:\scratch\bin\darkroom.exe`
as in [the command line](../docs/command-line.md): settings, new batch, tidy,
publish, archive. From the checkout, drive the installed window on the hidden
desktop:

```powershell
uv run python -m tests.end_to_end.hidden_window --home C:\scratch\home --shots C:\scratch\shots --program C:\scratch\bin\darkroom-gui.exe
```

Worth doing by hand with `hidden_window` too: a first start with no settings,
each action, closing during a run, and that no process is left. End with
`uv tool uninstall photo-darkroom-manager`, in the same shell.

An update or removal while the window or a command is running fails and leaves
the tool broken. Installing again is not always enough, as uv refuses an
environment whose Python is gone: run `uv tool uninstall` first, then install
with `--force`.

## Making a release

A release is made by GitHub when a version tag is pushed
(`.github/workflows/release.yml`). It refuses a tag that is not `v` and the
version in `pyproject.toml`, builds and proves the package as CI does
(`package.yml`), and attaches the wheel and the source package,
`photo-darkroom-manager.tar.gz`, to a new GitHub release. The install command
in [README.md](../README.md) takes that source package from the newest release,
so keep its name, and don't mark a release "latest" that should not be
installed.

1. On `dev`, set the version: `uv version 0.2.0` (it updates `uv.lock` too),
   and commit.
2. Merge `dev` into `main` with a pull request. Choose a merge commit, not a
   squash: after a squash Git no longer knows that `main` holds those commits,
   and the next release conflicts.
3. Tag the merge on `main` and push the tag:

   ```bash
   git fetch origin
   git tag v0.2.0 origin/main
   git push origin v0.2.0
   ```

4. When the run is green, run the install command of the README once, into
   scratch folders as above.
