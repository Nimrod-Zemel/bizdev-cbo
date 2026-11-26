"""Shared core for the bizdev-cbo skills.

This package is the single source of the code that every skill shares: exact
money arithmetic, the venture file, the interview engine and findings. It is
copied into each skill by tools/build.py so that every skill folder works on
its own. Edit it here, never in a skill's copy.

Standard library only. No network, no subprocess, no environment reads.
"""

CORE_VERSION = "0.1.0"
