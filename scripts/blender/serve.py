"""Serve a folder on 127.0.0.1 from inside Blender (background thread) so Studio can HttpService:GetAsync clip JSON.
    import serve; serve.start()   ...   serve.stop()      # folder defaults to paths.STUDIO_IMPORT (R6_STUDIO_IMPORT env var)"""
import functools, http.server, os, sys, threading

try:                    # toolkit/paths.py, when imported as a module (exec(open(...).read()) has no __file__: paths = None)
    _T = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if _T not in sys.path:
        sys.path.append(_T)
    import paths
except (NameError, ImportError):
    paths = None

_srv = None


def start(folder=None, port=8766):
    global _srv
    if folder is None:
        if paths is None:
            raise ValueError("serve.start(): pass the folder (toolkit/paths.py isn't importable here)")
        folder = paths.STUDIO_IMPORT
    stop()
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=folder)
    _srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), h)
    threading.Thread(target=_srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{port}/"


def stop():
    global _srv
    if _srv:
        _srv.shutdown(); _srv.server_close(); _srv = None
