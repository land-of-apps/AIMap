import os

# Record outgoing HTTP while AppMap is recording.
if os.environ.get("APPMAP") == "true":
    import appmap.http  # noqa: F401
