# The GUI's stack

What the GUI is built with, and why. The parts it serves are in
[structure.md](structure.md).

| Part | Choice | Why |
| --- | --- | --- |
| Window | pywebview | A real window, using the browser engine already in Windows |
| API | FastAPI, served by uvicorn on this computer only | Checked data types, which also give the TypeScript ones |
| Progress | Server-sent events | One way, from the server to the page, is all a run needs |
| Page language | TypeScript | Finds mistakes when the API and the page disagree |
| Page framework | Svelte 5, built with Vite | Close to plain HTML, small, and enough for this many screens |
| Building blocks | shadcn-svelte, on Bits UI | Its code is copied into the project, so the look is ours to change |
| Styling | Tailwind CSS | shadcn-svelte needs it; one styling system, not two |
| Icons | Lucide | One consistent set; shadcn-svelte uses it too |
| Python to TypeScript types | `json-schema-to-typescript` | See [Findings](#findings) |

## Styling in three levels

Each level uses only the one below it.

1. **Design values:** colours, text sizes, spacing, corners, in one CSS file,
   for light and dark. The darkroom, showroom and archive each have a colour
   here.
2. **Building blocks:** button, count, section, dialog, progress. Only these
   have a look. The ordinary ones come from shadcn-svelte; the tree row, the
   coloured sections and the file tiles are our own.
3. **Screens:** arrange building blocks and define no colours.

One page shows every building block, so that a difference is easy to see.

## Installing

Vite turns the page into plain HTML, CSS and JavaScript. These files go inside
the Python package, so installing a built package needs no Node. Only
developing the page, and building the package, does.

The source on GitHub does not hold the built files. So GitHub builds the
package when a version tag is pushed ([DEV.md](../../DEV.md#releases)), and the
app is installed from that, not from the source.

The install command names a file with a fixed name in the newest release, a
source package that holds the built page (built on the user's computer, without
Node). A wheel cannot have a fixed name, as its name holds the version. Two
other ways were tried against a server imitating GitHub's download addresses:

| Way | Result |
| --- | --- |
| The wheel's own address | Installs, but an update needs the new address |
| `--find-links` to a list of wheels | Updates, but PyPI is searched too |

With the second, anyone who registers the app's name on PyPI with a higher
version would have theirs installed.

## Considered and not chosen

| Option | Why not |
| --- | --- |
| NiceGUI | The old GUI used it; its own look is hard to replace |
| Qt (PySide6) | The agreed look would be rebuilt from nothing |
| React, Preact | More concepts for the same screens |
| Vue 3 | A close second, and known to the author; Svelte is nearer to the mockup |
| Solid 2 | Stable only since November 2026 |
| Lit | Made for components shared between sites, not for one app |
| htmx, Alpine | Too little for a live tree with filters and progress |
| pywebview's direct calls to Python | The page would work only inside that window |

## Findings

A throwaway app with the whole stack ran over the real core on generated
folders (December 2026). These worked in the desktop window: live progress,
picking a run up again after a reload, stopping, dialogs, dark mode, and
refusing requests without the key. A built package installed without Node.

- **Type generator.** `openapi-typescript` refuses TypeScript 6 and is in
  maintenance mode. `@hey-api/openapi-ts` and `orval` brought packages with
  security warnings. `json-schema-to-typescript` had none.
- **A big tree.** With 600 batches fully open (1,808 rows, 7,232 buttons):

  | Version | First draw |
  | --- | --- |
  | A tooltip component on every button | 1.8 s |
  | No tooltip component | 0.6 s |
  | Open down to the years only | under 0.01 s |

  So the tree starts folded, and its buttons share one tooltip.

  The tree as built (B1), on 600 batches fully open (2,222 rows): the first
  version took 0.9 s to draw, mostly for an icon component per button. Its
  icons are now drawn once and pointed at, and rows out of sight are not laid
  out: 0.3 to 0.4 s, without a virtual list.

Closing the window during a run was tried in the real window (B3), and in an
installed one (B7). The package that GitHub built for 0.2.0 was installed with
the README's command, over the old app, and used (January 2027).
