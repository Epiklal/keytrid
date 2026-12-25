"""Start of keytrid-helper.exe, which runs a module of the app in its own process: keytrid-helper MODULE [ARGUMENTS]"""
import importlib
import sys

importlib.import_module(f"keytrid.{sys.argv[1]}").main()
