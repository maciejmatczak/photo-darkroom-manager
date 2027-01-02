# Stack

What the window is built with, and why. A web page in a desktop window, over a
small local API.

| Part | Choice | Why |
| --- | --- | --- |
| Window | pywebview | A real window, using the browser engine already in Windows |
| API | FastAPI on uvicorn, on this computer only | Checked data types, which also give the TypeScript ones |
| News | Server-sent events | One way, from the server to the page, is all that progress and "this changed" need |
| Page language | TypeScript | Finds mistakes when the API and the page disagree |
| Page framework | Svelte 5, built with Vite | Close to plain HTML, small, and enough for this many screens |
| Building blocks | shadcn-svelte, on Bits UI | Its code is copied into the project, so the look is ours to change |
| Styling | Tailwind CSS | shadcn-svelte needs it; one styling system, not two |
| Icons | Lucide | One consistent set; shadcn-svelte uses it too |
| Python to TypeScript types | `json-schema-to-typescript` | The others refused the current TypeScript or brought packages with security warnings |

## Considered and not chosen

| Option | Why not |
| --- | --- |
| NiceGUI | The first window used it (tag `last-old-gui`); its own look is hard to replace |
| Qt (PySide6) | The look we want would be built from nothing |
| React, Preact | More concepts for the same screens |
| Vue 3 | A close second; Svelte is nearer to plain HTML |
| Lit | Made for components shared between sites, not for one app |
| htmx, Alpine | Too little for a live tree with filters and progress |
| pywebview's direct calls to Python | The page would work only inside that window |

## Styling in three levels

Each level uses only the one above it in this list.

1. **Design values** (`page/design/`): colours, text sizes, spacing, for light
   and dark. Each area has its colour here.
2. **Building blocks** (`page/blocks/`): only these have a look.
3. **Screens** (`page/screens/`): arrange blocks and define no colours.

## A big tree stays fast

With 600 batches fully open, over 2,000 rows, the tree draws in under half a
second. Three things keep it so:

- The buttons share one tooltip. A tooltip component on each took three times as
  long.
- Icons are drawn once and pointed at.
- Rows out of sight are not laid out. A virtual list is not needed.

## Installing without Node

Vite's output goes inside the Python package, so only working on the page and
building the package need Node. The source on GitHub does not hold it, so GitHub
[builds the package](../../releases.md) for each version tag.

The install command names a **source package**, because its file can keep one
name, so the same command also updates. A wheel's name holds the version. Having
`uv` search a list of wheels was rejected: it searches PyPI too, where anyone
could register the app's name with a higher version.
