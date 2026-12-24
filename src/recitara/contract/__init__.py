"""The types that the background service and its clients speak, and nothing that takes long.

The window and the command line import this. It must stay light: no numpy, no parser, no web
framework. ``tests/unit/test_light_clients.py`` keeps watch.
"""
