"""
A stand-in "other app" for testing type-into-any-app: a text box that takes focus, and after
`seconds` saves whatever was typed into it to `out_file` (UTF-8), then closes.

    python tests/typing_target.py <out_file> <seconds>
"""
import sys
import tkinter as tk

out_file, seconds = sys.argv[1], float(sys.argv[2])
root = tk.Tk()
root.title("Typing target (test)")
root.geometry("600x300+80+80")
box = tk.Text(root, font=("Segoe UI", 20))
box.pack(fill="both", expand=True)


def grab_focus():
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()
    box.focus_set()
    root.after(300, lambda: root.attributes("-topmost", False))


def save_and_quit():
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(box.get("1.0", "end-1c"))
    root.destroy()


root.after(200, grab_focus)
root.after(int(seconds * 1000), save_and_quit)
root.mainloop()
