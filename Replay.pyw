"""Double-click launcher for Python on Windows."""

import tkinter.messagebox as dialogs

try:
    from app.desktop.window import main

    main()
except Exception as error:
    dialogs.showerror("SAPI4 Replay", str(error))
