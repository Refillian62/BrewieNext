"""Choose the HTTP server for the editor/runtime backend.

Flask's built-in server is meant for development only. Waitress is a
production-quality, pure-Python WSGI server (also packaged in Buildroot as
BR2_PACKAGE_PYTHON_WAITRESS). EDITOR_SERVER selects the server:

* ``auto`` (default): Waitress when installed, otherwise Flask with a warning,
  so an older appliance image without Waitress keeps working.
* ``waitress``: Waitress or stop with an error.
* ``flask``: always the Flask development server.
"""

import os
import sys


def _load_waitress():
    try:
        from waitress import serve
    except ImportError:
        return None
    return serve


def run_server(app, host, port, debug=False, choice=None, load_waitress=_load_waitress, log=None):
    """Run ``app`` and return the name of the server that was used."""
    log = log or (lambda message: print(message, file=sys.stderr, flush=True))
    choice = (choice or os.environ.get("EDITOR_SERVER", "auto")).strip().lower()
    if choice not in {"auto", "waitress", "flask"}:
        raise SystemExit("EDITOR_SERVER must be auto, waitress or flask, not %r" % choice)
    if debug or choice == "flask":
        app.run(host=host, port=port, debug=debug, threaded=True)
        return "flask"
    serve = load_waitress()
    if serve is None:
        if choice == "waitress":
            raise SystemExit("EDITOR_SERVER=waitress but the waitress package is not installed")
        log("WARNING: waitress is not installed; falling back to the Flask development server")
        app.run(host=host, port=port, debug=False, threaded=True)
        return "flask"
    log("Serving with Waitress on http://%s:%s" % (host, port))
    # Waitress never trusts proxy headers unless configured, so remote_addr
    # stays the real peer address that the loopback checks rely on.
    serve(app, host=host, port=port, threads=8, ident="BrewieNext")
    return "waitress"
