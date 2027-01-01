"""The app's window with its browser engine open to the tests.

A start script of the window tests, not part of the app: it runs MODULE, which
shows the window, with the engine's debugging connection on PORT.

WebView2 takes the port from an environment variable too, but not in a program
run as administrator, as every program on GitHub's Windows is. There it also
restarts itself without those rights, and the new process does not find a
window on the hidden desktop; so it is told not to.

    python -m tests.end_to_end.driven_app PORT MODULE [ARGUMENT ...]
"""

from __future__ import annotations

import runpy
import sys

import webview


def main() -> None:
    port, module, *arguments = sys.argv[1:]
    # pywebview writes this behind "--remote-debugging-port=" and has no setting
    # for other engine options.
    webview.settings["REMOTE_DEBUGGING_PORT"] = f"{port} --do-not-de-elevate"
    sys.argv = [module, *arguments]
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
