"""Windows entry point for the standalone webcam keyboard."""
import sys
from concurrent.futures import ThreadPoolExecutor

from nzeus_mind.gaze import MODEL, create_face_landmarker, fetch_model, model_is_ready
from tools.gaze_test import main as open_keyboard


def prepare_model():
    """Keep first-run setup responsive while downloading directly from Google."""
    if model_is_ready():
        return True

    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    window.title("NZEUS Eye Keyboard")
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=22)
    panel.pack()
    message = tk.StringVar()
    ttk.Label(panel, textvariable=message, wraplength=390, justify="left").pack(anchor="w")
    bar = ttk.Progressbar(panel, mode="indeterminate", length=360)
    bar.pack(pady=14)
    retry = ttk.Button(panel, text="Retry")
    ready = False

    with ThreadPoolExecutor(max_workers=1) as worker:
        def start():
            retry.pack_forget()
            message.set("Downloading the face-tracking model from Google (4 MB). "
                        "After this first setup, you can use the keyboard offline.")
            bar.start()
            job = worker.submit(fetch_model)

            def check():
                nonlocal ready
                if not job.done():
                    window.after(100, check)
                    return
                bar.stop()
                try:
                    job.result()
                except OSError as error:
                    message.set(f"First-time setup could not finish. Check your internet connection and retry.\n\n{error}")
                    retry.pack(anchor="e")
                    return
                ready = True
                window.destroy()

            window.after(100, check)

        retry.config(command=start)
        start()
        window.mainloop()
    return ready


def check_runtime():
    """Exercise the shipped OpenCV and MediaPipe binaries without opening someone's camera."""
    import cv2
    import mediapipe as mp
    import numpy as np

    frame = cv2.cvtColor(np.zeros((128, 128, 3), dtype=np.uint8), cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)
    with create_face_landmarker(mp, MODEL) as tracker:
        tracker.detect_for_video(image, 0)
        tracker.detect_for_video(image, 33)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check-runtime"]:
        check_runtime()
    elif any(flag in sys.argv for flag in ("--get-model", "--fake", "--help", "-h")) or prepare_model():
        open_keyboard()
