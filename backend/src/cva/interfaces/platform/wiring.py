"""Composition root: the only module that may import `cva.adapters` (D-21, PLT-004).

It will build the simulated or production adapters from configuration at startup
and pass them to the use cases (DP6). Empty until the first adapter exists.
"""
