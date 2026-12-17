"""The engine of the pilot-agreement-traffic-light skill.

It keeps the guide's fourteen clauses, records what a text says about each
with a quote, and computes a color from a table. It reads no agreement by
itself and gives no legal advice.

Standard library only. No network, no subprocess, no environment reads.
A file is written only when a command is given --write or --out.
"""

__version__ = "0.1.0"
