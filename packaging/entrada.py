"""Ponto de entrada do executável (PyInstaller)."""
import multiprocessing

from revela.__main__ import main

if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
