import tkinter as tk

from hires_audio_checker.gui.app import HiResAudioCheckerApp


def main() -> None:
    root = tk.Tk()
    HiResAudioCheckerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
