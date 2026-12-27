if __name__ == '__main__':
    from multiprocessing import freeze_support
    freeze_support()
    import ctypes
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    from zerotouch.integrated_ui import run
    raise SystemExit(run())

