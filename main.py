import os
import time
import socket
import requests
import threading
from tkinter import *
from PIL import Image, ImageTk

UDP_IP = "192.168.99.65"
UDP_PORT = 9999
MIN_TIME_PER_LAP = (
    30  # Minimum time in seconds between lap detections for the same club
)
LAP_POST_URL = "http://gokartrace.be/laptracker/add_lap/"
API_TOKEN = "lafh7p3dslafj-9SUFJlks"
IS_READING = False

shields = {}


class Shield:
    def __init__(self, name, image_path, grid_location):
        self.name = name

        self.image = Image.open(image_path).resize((275, 275))
        if self.image.mode != "RGBA":
            self.image = self.image.convert("RGBA")
        r, g, b, a = self.image.split()
        a = a.point(lambda i: i * 0.25)
        self.image_translucent = ImageTk.PhotoImage(Image.merge("RGBA", (r, g, b, a)))
        self.image = ImageTk.PhotoImage(self.image)

        self.grid_location = grid_location


def load_images(frame):
    image_dir = "img/"
    image_files = os.listdir(image_dir)
    image_files.sort()

    for idx, image_file in enumerate(image_files):
        if not image_file.endswith((".png", ".jpg", ".jpeg")):
            continue
        name = os.path.splitext(image_file)[0]
        shield = Shield(name, image_dir + image_file, (idx // 5, idx % 5))
        shields[name] = shield

        label = Label(frame, image=shield.image_translucent)
        label.image = shield.image_translucent
        label.grid(row=idx // 5, column=idx % 5)


# Change the image to the full opacity version and then revert it after 5 seconds
def highlight_image(frame, name):
    shield = shields[name]

    label = Label(frame, image=shield.image)
    label.image = shield.image
    label.grid(row=shield.grid_location[0], column=shield.grid_location[1])
    label.after(5000, lambda: revert_highlight(label, shield))


def revert_highlight(label, shield):
    label.configure(image=shield.image_translucent)
    label.image = shield.image_translucent


def toggle_reading(btn, canvas, status_light):
    global IS_READING
    IS_READING = not IS_READING

    if IS_READING:
        btn.config(text="Stop Reading")
        canvas.itemconfig(status_light, fill="green")
    else:
        btn.config(text="Start Reading")
        canvas.itemconfig(status_light, fill="red")


def detect_laps(frame):
    club_rfid = {
        "000000000000000000000000": "Aesculapia",
        "000000000000000000000001": "Biomedica",
        "000000000000000000000002": "Campinaria",
        "000000000000000000000003": "Demetris",
        "000000000000000000000004": "DIEFKA",
        "000000000000000000000005": "Fabiant",
        "000000000000000000000006": "Hera",
        "000000000000000000000007": "Ingenium",
        "000000000000000000000008": "KDA",
        "000000000000000000000009": "Kinesia",
        "00000000000000000000000A": "UFKA",
        "00000000000000000000000B": "WINAK",
    }

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)  # UDP
        sock.bind((UDP_IP, UDP_PORT))

        print("Connected to UR4 Reader")
        history = {}

        while True:
            # Read data and extract EPC
            data, addr = sock.recvfrom(1024)
            epc = data[7:19].hex().upper()

            # Prevent multiple highlights for the same EPC within 20 seconds
            if (epc in history and time.time() - history[epc] < MIN_TIME_PER_LAP) or not IS_READING:
                continue

            # Update history with the current time for this EPC
            history[epc] = time.time()
            # Check if the EPC corresponds to a club and highlight the image
            if epc in club_rfid:
                club = club_rfid[epc]
                highlight_image(frame, club)

                # Send lap data to the server
                try:
                    response = requests.post(LAP_POST_URL, json={"club": club, "token": API_TOKEN})
                    if response.status_code != 200:
                        print(f"Failed to register lap for {club}: {response.text}")
                except Exception as e:
                    print(f"Failed to register lap for {club}: {e}")

    except Exception as e:
        print(f"Connection Error: {e}")


if __name__ == "__main__":
    # Create Tkinter window with title and maximize it
    root = Tk()
    root.title("Gokartrace Lap Tracker")
    try:
        # Works on Windows and macOS
        root.state("zoomed")
    except TclError:
        # Works on most Linux distributions
        root.attributes("-zoomed", True)
    root.lift()
    root.focus_force()

    # Configure the center frame
    root.grid_rowconfigure(0, weight=1)
    root.grid_columnconfigure(0, weight=1)
    center_frame = Frame(root)
    center_frame.grid(row=0, column=0)

    # Load all club shields
    load_images(center_frame)

    # Create a control bar
    control_frame = Frame(root)
    control_frame.grid(row=1, column=0, pady=20)

    # Create the status "LED"
    status_canvas = Canvas(control_frame, width=30, height=30, highlightthickness=0)
    status_canvas.pack(side=LEFT, padx=10)
    status_light = status_canvas.create_oval(5, 5, 25, 25, fill="red")

    # Create the Start/Stop Button
    toggle_btn = Button(
        control_frame,
        text="Start Reading",
        font=("Arial", 14),
        command=lambda: toggle_reading(toggle_btn, status_canvas, status_light),
    )
    toggle_btn.pack(side=LEFT)

    # Start RFID detection
    threading.Thread(
        target=detect_laps, args=(center_frame,), daemon=True
    ).start()

    root.mainloop()
