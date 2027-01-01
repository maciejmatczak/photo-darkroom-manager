# Installing

Install [uv](https://docs.astral.sh/uv/), then run:

```powershell
uv tool install --force --reinstall --python 3.13 https://github.com/maciejmatczak/photo-darkroom-manager/releases/latest/download/photo-darkroom-manager.tar.gz
```

The window uses the Microsoft Edge WebView2 Runtime, which Windows 11 and
current Windows 10 already have. Darkroom says so if it is missing.

## Start

The command is `darkroom-gui`. To start it without a terminal:

1. Open the folder `%USERPROFILE%\.local\bin` in File Explorer (paste it into
   the address bar; `uv tool dir --bin` prints the folder if it is elsewhere).
2. Right-click `darkroom-gui.exe` and choose **Pin to Start**, or **Create
   shortcut** and move the shortcut to your desktop.

The shortcut keeps working after an update. If the app cannot start, it says
why in a message.

## First start

The settings screen opens. Give it your three folders: the **darkroom**, the
**showroom** and the **archive** ([what they are](idea.md#three-places)). They
must be separate, none inside another, and the darkroom must exist.

Name **your devices**, with commas between them and your main one first:
`Camera, Phone`. Any other folder in a batch is then a
[project folder](idea.md#a-batch). If you name none, every folder in a batch is
taken for a device's.

Optionally, say which programs **Cull with** and **Edit with** start. Write the
command with quotes around parts that hold spaces:

```text
"C:\Program Files\Viewer\viewer.exe" "{folder}"
```

`{folder}` stands for the folder you open, `{first_image_in_folder}` for the
first photo in it.

## Update

**Close Darkroom first**, then run the install command again. Your settings
stay.

## Repair or remove

An update while the app is open fails and leaves it broken. Close the window,
run this, and then the install command again; your settings stay:

```powershell
uv tool uninstall photo-darkroom-manager
```

The same command removes the app.
