"""Numeric settings from environment variables, safe against blank or mistyped values.

A hosting dashboard often saves a key with an empty value ("UPLOADS_PER_HOUR" = ""). int("") would crash the
app at start-up, so a blank or unreadable value falls back to the default and a warning is printed instead."""
import os
import sys


def _get(name, default, cast):
    raw = os.environ.get(name, "")
    if raw is None or not str(raw).strip():
        return default
    try:
        return cast(str(raw).strip())
    except ValueError:
        print(f"[proofgate] setting {name}={raw!r} is not a number; using the default {default}", file=sys.stderr)
        return default


def env_int(name, default):
    return _get(name, default, int)


def env_float(name, default):
    return _get(name, default, float)
