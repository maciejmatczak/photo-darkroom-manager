"""The graphical frontend: a desktop window around a page.

``window`` shows the page that ``server`` serves, and talks to it over
``bridge`` about what belongs to the window: the question on closing it
(``closing``) and the system's folder dialog (``folder_chooser``). ``page/`` is
the page's source and ``built/`` what Vite makes of it (``npm run build``; not in Git,
but in the wheel). The page draws and asks; it holds no darkroom rule.

May import: ``photo_darkroom_manager.server``,
``photo_darkroom_manager.core`` (the front door, nothing inside it) and
outside libraries; never ``cli``.
"""
