"""Folder-walking helpers shared by the Local Storage Auditor and the Storage cleaner. Junctions and links are never
followed, so a walk cannot leave the folder it was given."""

import os
import stat
import time

WINDOWS = os.name == "nt"
FILE_ATTRIBUTE_READONLY = 0x1
FILE_ATTRIBUTE_REPARSE_POINT = 0x400
# CreateFileW arguments for the delete probe: DELETE access only, every share mode, open an existing file, open a link
# itself rather than what it points to, and allow a folder to be opened.
_DELETE = 0x00010000
_SHARE_ALL = 0x1 | 0x2 | 0x4  # FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE
_OPEN_EXISTING = 3
_FLAGS = 0x00200000 | 0x02000000  # FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS
_k32 = None


def is_reparse(entry):
    """True for a junction or symbolic link (a Windows reparse point), given an os.DirEntry."""
    try:
        return bool(entry.stat(follow_symlinks=False).st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT)
    except (OSError, AttributeError):
        return entry.is_symlink()


def path_is_reparse(path):
    """The same test for a plain path."""
    try:
        return bool(os.lstat(path).st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT)
    except (OSError, AttributeError):
        return os.path.islink(path)


def dir_stats(root, deadline):
    """(bytes, files, newest modified time, partial) for the tree under `root`. `partial` is True when `deadline`
    (a time.time() value) passed first, so the numbers are a lower bound."""
    total = files = 0
    newest = 0.0
    stack = [root]
    while stack:
        if time.time() > deadline:
            return total, files, newest, True
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    try:
                        if is_reparse(e):
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            st = e.stat(follow_symlinks=False)
                            total += st.st_size
                            files += 1
                            newest = max(newest, st.st_mtime)
                    except OSError:
                        pass
        except OSError:
            pass
    return total, files, newest, False


def dir_size(root, deadline):
    """(bytes, partial) for the tree under `root`."""
    total, _files, _newest, partial = dir_stats(root, deadline)
    return total, partial


def changed_since(path, cutoff, deadline=None):
    """True when `path` changed after `cutoff`. A plain file, a junction or a link is judged by its own modified time
    (lstat, never followed); a folder by itself and everything inside it, stopping at the first hit, with junctions and
    links inside not followed. When `deadline` (a time.time() value) passes first it also answers True: what cannot be
    checked in time counts as in use, so the caller leaves it alone. Never raises: a path that cannot be read, or has
    gone, counts as in use too."""
    try:
        st = os.lstat(path)
        if st.st_mtime > cutoff:
            return True
        if not stat.S_ISDIR(st.st_mode) or path_is_reparse(path):
            return False
        stack = [path]
        while stack:
            if deadline is not None and time.time() > deadline:
                return True
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if e.stat(follow_symlinks=False).st_mtime > cutoff:
                        return True
                    if e.is_dir(follow_symlinks=False) and not is_reparse(e):
                        stack.append(e.path)
    except (OSError, ValueError):
        return True  # cannot tell, so treat it as in use
    return False


def open_for_delete(path):
    """Open `path` for DELETE access and close the handle again at once, the same access check Windows makes when a file
    or folder is deleted. Nothing is read, written or deleted: the handle never asks for the file to go. Raises OSError
    when Windows refuses (another program holds it without sharing delete, or this account may not delete it)."""
    global _k32
    import ctypes
    from ctypes import wintypes

    if _k32 is None:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        _k32 = k32
    handle = _k32.CreateFileW(path, _DELETE, _SHARE_ALL, None, _OPEN_EXISTING, _FLAGS, None)
    if handle is None or handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    _k32.CloseHandle(handle)


def can_delete_now(path):
    """True when `path` itself (a file, a folder or a link, never followed) could be deleted right now by this account.
    It only asks; it never changes the file. On Windows: not read-only, and Windows grants DELETE access to it with every
    share mode, which fails for a file another program holds open without sharing delete (a locked or in-use file) and
    for one this account may not delete. Elsewhere: its folder may be written to. Never raises; any error is False."""
    try:
        st = os.lstat(path)
        if WINDOWS:
            if getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_READONLY:
                return False  # os.unlink and os.rmdir refuse a read-only item on Windows
            open_for_delete(path)
            return True
        parent = os.path.dirname(os.path.abspath(path)) or os.curdir
        return os.access(parent, os.W_OK | os.X_OK)
    except (OSError, ValueError, AttributeError):
        return False


def tree_deletable(root, deadline):
    """('', bytes) when the folder `root` and everything inside it could be deleted right now, else (why, 0). `bytes` is
    counted exactly as dir_stats() counts it (plain files only, junctions and links not followed), so it matches what a
    delete of the whole folder frees. A junction or link inside is checked as itself and never entered. When `deadline`
    (a time.time() value) passes first, the answer is no: what cannot be checked in time is not offered. Never raises."""
    total = 0
    stack = [root]
    try:
        while stack:
            if time.time() > deadline:
                return "too big to check in time", 0
            folder = stack.pop()
            with os.scandir(folder) as it:
                for e in it:
                    if is_reparse(e):
                        size = 0
                    elif e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                        size = 0
                    elif e.is_file(follow_symlinks=False):
                        size = e.stat(follow_symlinks=False).st_size
                    else:
                        size = 0
                    if not can_delete_now(e.path):
                        return f"locked, in use or not allowed: {e.path}", 0
                    total += size
        if not can_delete_now(root):
            return "the folder itself is locked, in use or not allowed", 0
    except (OSError, ValueError):
        return "could not be read", 0
    return "", total
