"""Publish a complete exam file only after conversion succeeds."""
from contextlib import contextmanager, ExitStack
from pathlib import Path
from tempfile import NamedTemporaryFile


@contextmanager
def output_file(path, *, overwrite):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as cleanup:
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            staged = Path(stream.name)
            cleanup.callback(staged.unlink, missing_ok=True)
            yield stream
        if not overwrite:
            # Reserve the name exclusively in case a file appeared during conversion.
            with path.open("xb"):
                cleanup.callback(path.unlink)
        staged.replace(path)
        cleanup.pop_all()
