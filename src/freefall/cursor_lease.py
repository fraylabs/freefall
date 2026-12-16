"""Process-lifetime exclusion for the shared Mac cursor."""

from contextlib import contextmanager
import os
from pathlib import Path


class CursorBusy(Exception):
    pass


@contextmanager
def cursor_lease(directory: Path):
    import fcntl

    lock_path = directory / "turnless-freefall-cursor.lock"
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise CursorBusy("Another Freefall run is using the Mac cursor.") from exc
        yield
    finally:
        # Keep the inode in place for other contenders. Closing releases the lease.
        os.close(fd)
