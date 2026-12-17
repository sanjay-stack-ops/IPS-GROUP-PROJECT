
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess
import re
import sqlite3
import csv
from datetime import datetime
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

DB = "campus_wifi_history.db"

LOCATIONS = [
    "FET Block - Ground Floor",
    "FET Block - First Floor",
    "FET Block - Second Floor",
    "FET Block - Third Floor",
    "Computer Lab",
    "Library",
    "Cafeteria",
    "Auditorium",
    "Hostel",
    "Seminar Hall"
]


# ---------------- DATABASE ----------------

def initialize_database():
    with sqlite3.connect(DB) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                ssid TEXT,
                signal INTEGER NOT NULL,
                status TEXT NOT NULL,
                timestamp TEXT NOT NULL
            )
        """)

        for location in LOCATIONS:
            con.execute(
                "INSERT OR IGNORE INTO locations(name) VALUES (?)",
                (location,)
            )


def get_locations():
    with sqlite3.connect(DB) as con:
        return [
            row[0] for row in con.execute(
                "SELECT name FROM locations ORDER BY name"
            ).fetchall()
        ]


def save_measurement(location, ssid, signal, status):
    timestamp = datetime.now().astimezone().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    with sqlite3.connect(DB) as con:
        con.execute("""
            INSERT INTO measurements
            (location, ssid, signal, status, timestamp)
            VALUES (?, ?, ?, ?, ?)
        """, (location, ssid, signal, status, timestamp))

    return timestamp


def get_history(location=None):
    with sqlite3.connect(DB) as con:
        if location:
            rows = con.execute("""
                SELECT location, ssid, signal, status, timestamp
                FROM measurements
                WHERE location = ?
                ORDER BY id DESC
            """, (location,)).fetchall()
        else:
            rows = con.execute("""
                SELECT location, ssid, signal, status, timestamp
                FROM measurements
                ORDER BY id DESC
            """).fetchall()

    return rows


# ---------------- WIFI MEASUREMENT ----------------

def measure_wifi():
    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=10,
            encoding="utf-8",
            errors="replace"
        )

        if result.returncode != 0:
            return None, None, "Could not read Wi-Fi information."

        output = result.stdout

        state = re.search(
            r"^\s*State\s*:\s*(.+)$",
            output,
            re.MULTILINE | re.IGNORECASE
        )

        if not state or state.group(1).strip().lower() != "connected":
            return None, None, "Your laptop is not connected to Wi-Fi."

        signal = re.search(
            r"^\s*Signal\s*:\s*(\d+)\s*%",
            output,
            re.MULTILINE | re.IGNORECASE
        )

        ssid = re.search(
            r"^\s*SSID\s*:\s*(.+)$",
            output,
            re.MULTILINE | re.IGNORECASE
        )

        if not signal:
            return None, None, "Signal information is unavailable."

        percentage = int(signal.group(1))
        network = ssid.group(1).strip() if ssid else "Unknown"

        if percentage >= 70:
            status = "Strong"
        elif percentage >= 40:
            status = "Moderate"
        else:
            status = "Low"

        return percentage, network, status

    except FileNotFoundError:
        return None, None, "This program requires Windows netsh."

    except subprocess.TimeoutExpired:
        return None, None, "Wi-Fi measurement timed out."

    except Exception as error:
        return None, None, str(error)


# ---------------- APPLICATION ----------------

class CampusWiFiMonitor:

    def __init__(self, root):
        self.root = root
        self.root.title("Campus Wi-Fi Signal Monitor")
        self.root.geometry("1150x750")
        self.root.minsize(900, 650)
        self.root.configure(bg="#0b1120")

        self.setup_style()
        self.create_interface()
        self.refresh_history()

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "TCombobox",
            fieldbackground="#1e293b",
            background="#1e293b",
            foreground="white"
        )

        style.configure(
            "Treeview",
            background="#151f32",
            foreground="white",
            fieldbackground="#151f32",
            rowheight=30
        )

        style.configure(
            "Treeview.Heading",
            background="#26354d",
            foreground="white"
        )

    def create_interface(self):

        header = tk.Frame(self.root, bg="#0b1120")
        header.pack(fill="x", padx=25, pady=20)

        tk.Label(
            header,
            text="CAMPUS WI-FI SIGNAL MONITOR",
            font=("Arial", 23, "bold"),
            fg="#60a5fa",
            bg="#0b1120"
        ).pack(anchor="w")

        tk.Label(
            header,
            text="Real-time signal monitoring and campus coverage analysis",
            font=("Arial", 11),
            fg="#94a3b8",
            bg="#0b1120"
        ).pack(anchor="w", pady=5)

        # Statistics

        stats = tk.Frame(self.root, bg="#0b1120")
        stats.pack(fill="x", padx=20)

        self.signal_card = self.create_card(
            stats, "LATEST SIGNAL", "--%"
        )

        self.status_card = self.create_card(
            stats, "SIGNAL QUALITY", "--"
        )

        self.count_card = self.create_card(
            stats, "TOTAL TESTS", "0"
        )

        # Measurement panel

        panel = tk.Frame(
            self.root,
            bg="#151f32",
            padx=20,
            pady=18
        )
        panel.pack(fill="x", padx=25, pady=15)

        tk.Label(
            panel,
            text="Wi-Fi Measurement",
            font=("Arial", 15, "bold"),
            fg="white",
            bg="#151f32"
        ).pack(anchor="w")

        controls = tk.Frame(panel, bg="#151f32")
        controls.pack(fill="x", pady=12)

        self.location_var = tk.StringVar()

        self.location_box = ttk.Combobox(
            controls,
            textvariable=self.location_var,
            values=get_locations(),
            state="readonly",
            width=38
        )
        self.location_box.pack(side="left", padx=(0, 12))

        self.location_box.current(0)

        tk.Button(
            controls,
            text="MEASURE SIGNAL",
            command=self.take_measurement,
            bg="#2563eb",
            fg="white",
            font=("Arial", 10, "bold"),
            relief="flat",
            padx=18,
            pady=10
        ).pack(side="left", padx=5)

        tk.Button(
            controls,
            text="ADD LOCATION",
            command=self.add_location,
            bg="#334155",
            fg="white",
            font=("Arial", 10, "bold"),
            relief="flat",
            padx=18,
            pady=10
        ).pack(side="left", padx=5)

        self.result_label = tk.Label(
            panel,
            text="Select a campus location and measure Wi-Fi signal.",
            font=("Arial", 11),
            fg="#94a3b8",
            bg="#151f32"
        )
        self.result_label.pack(anchor="w", pady=8)

        # History and graph

        lower = tk.Frame(self.root, bg="#0b1120")
        lower.pack(fill="both", expand=True, padx=25, pady=5)

        left = tk.Frame(
            lower,
            bg="#151f32",
            padx=12,
            pady=12
        )
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        tk.Label(
            left,
            text="Measurement History",
            font=("Arial", 14, "bold"),
            fg="white",
            bg="#151f32"
        ).pack(anchor="w", pady=5)

        filter_frame = tk.Frame(left, bg="#151f32")
        filter_frame.pack(fill="x", pady=5)

        self.filter_var = tk.StringVar(value="All Locations")

        self.filter_box = ttk.Combobox(
            filter_frame,
            textvariable=self.filter_var,
            values=["All Locations"] + get_locations(),
            state="readonly",
            width=28
        )
        self.filter_box.pack(side="left")
        self.filter_box.bind(
            "<<ComboboxSelected>>",
            lambda event: self.refresh_history()
        )

        columns = (
            "location", "signal", "status", "timestamp"
        )

        self.tree = ttk.Treeview(
            left,
            columns=columns,
            show="headings",
            height=12
        )

        headings = {
            "location": "Location",
            "signal": "Signal",
            "status": "Status",
            "timestamp": "Time"
        }

        widths = {
            "location": 170,
            "signal": 65,
            "status": 85,
            "timestamp": 145
        }

        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(
                column,
                width=widths[column],
                anchor="center"
            )

        self.tree.pack(fill="both", expand=True, pady=8)

        tk.Button(
            left,
            text="EXPORT CSV",
            command=self.export_csv,
            bg="#2563eb",
            fg="white",
            relief="flat",
            padx=15,
            pady=8
        ).pack(anchor="e", pady=5)

        # Graph panel

        right = tk.Frame(
            lower,
            bg="#151f32",
            padx=12,
            pady=12
        )
        right.pack(side="right", fill="both", expand=True, padx=(8, 0))

        tk.Label(
            right,
            text="Signal History Graph",
            font=("Arial", 14, "bold"),
            fg="white",
            bg="#151f32"
        ).pack(anchor="w", pady=5)

        self.figure = Figure(figsize=(5, 4), dpi=90)
        self.figure.patch.set_facecolor("#151f32")

        self.axis = self.figure.add_subplot(111)
        self.axis.set_facecolor("#151f32")

        self.canvas = FigureCanvasTkAgg(
            self.figure,
            master=right
        )
        self.canvas.get_tk_widget().pack(
            fill="both",
            expand=True
        )

    def create_card(self, parent, title, value):
        card = tk.Frame(
            parent,
            bg="#151f32",
            padx=20,
            pady=15,
            highlightbackground="#26354d",
            highlightthickness=1
        )
        card.pack(side="left", fill="both", expand=True, padx=5)

        tk.Label(
            card,
            text=title,
            fg="#94a3b8",
            bg="#151f32",
            font=("Arial", 9, "bold")
        ).pack(anchor="w")

        label = tk.Label(
            card,
            text=value,
            fg="#60a5fa",
            bg="#151f32",
            font=("Arial", 23, "bold")
        )
        label.pack(anchor="w", pady=8)

        return label

    # ---------------- MEASUREMENT ----------------

    def take_measurement(self):

        location = self.location_var.get()

        if not location:
            messagebox.showwarning(
                "Location Required",
                "Please select a campus location."
            )
            return

        self.result_label.config(
            text="Measuring actual Wi-Fi signal...",
            fg="#60a5fa"
        )

        self.root.update_idletasks()

        signal, network, status = measure_wifi()

        if signal is None:
            self.result_label.config(
                text=status,
                fg="#fb7185"
            )
            messagebox.showerror("Measurement Failed", status)
            return

        timestamp = save_measurement(
            location,
            network,
            signal,
            status
        )

        self.signal_card.config(text=f"{signal}%")
        self.status_card.config(text=status)

        color = {
            "Strong": "#4ade80",
            "Moderate": "#facc15",
            "Low": "#fb7185"
        }[status]

        self.result_label.config(
            text=(
                f"Location: {location}    |    "
                f"Network: {network}    |    "
                f"Signal: {signal}%    |    "
                f"Status: {status}    |    "
                f"Time: {timestamp}"
            ),
            fg=color
        )

        self.refresh_history()

    # ---------------- ADD LOCATION ----------------

    def add_location(self):

        name = tk.simpledialog.askstring(
            "Add Campus Location",
            "Enter the new location name:"
        )

        if not name:
            return

        name = name.strip()

        if not name:
            return

        try:
            with sqlite3.connect(DB) as con:
                con.execute(
                    "INSERT INTO locations(name) VALUES (?)",
                    (name,)
                )

            self.location_box["values"] = get_locations()
            self.filter_box["values"] = [
                "All Locations"
            ] + get_locations()

            self.location_var.set(name)

            messagebox.showinfo(
                "Success",
                "Location added successfully."
            )

        except sqlite3.IntegrityError:
            messagebox.showwarning(
                "Already Exists",
                "This location already exists."
            )

    # ---------------- HISTORY ----------------

    def refresh_history(self):

        for item in self.tree.get_children():
            self.tree.delete(item)

        selected = self.filter_var.get()

        location = (
            None if selected == "All Locations"
            else selected
        )

        records = get_history(location)

        for record in records:
            self.tree.insert(
                "",
                "end",
                values=(
                    record[0],
                    f"{record[2]}%",
                    record[3],
                    record[4]
                )
            )

        self.count_card.config(text=str(len(get_history())))

        self.update_graph(records)

    # ---------------- GRAPH ----------------

    def update_graph(self, records):

        self.axis.clear()

        ordered = list(reversed(records))

        if ordered:
            labels = [
                record[4].split(" ")[1]
                for record in ordered
            ]

            values = [
                record[2] for record in ordered
            ]

            self.axis.plot(
                range(len(values)),
                values,
                marker="o",
                linewidth=2
            )

            self.axis.set_xticks(range(len(labels)))

            self.axis.set_xticklabels(
                labels,
                rotation=45,
                fontsize=7
            )

            self.axis.set_ylim(0, 100)
            self.axis.set_ylabel(
                "Signal Strength (%)",
                color="white"
            )
            self.axis.set_title(
                "Wi-Fi Signal Measurements",
                color="white"
            )
            self.axis.grid(True, alpha=0.2)

        else:
            self.axis.text(
                0.5,
                0.5,
                "No measurements yet",
                ha="center",
                va="center",
                color="white",
                transform=self.axis.transAxes
            )

        self.axis.tick_params(colors="white")
        self.figure.tight_layout()
        self.canvas.draw()

    # ---------------- EXPORT ----------------

    def export_csv(self):

        records = get_history()

        if not records:
            messagebox.showinfo(
                "No Data",
                "There are no measurements to export."
            )
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            initialfile="campus_wifi_history.csv"
        )

        if not path:
            return

        with open(
            path,
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.writer(file)

            writer.writerow([
                "Location",
                "Network",
                "Signal Percentage",
                "Status",
                "Timestamp"
            ])

            for record in records:
                writer.writerow(record)

        messagebox.showinfo(
            "Export Complete",
            "Measurement history exported successfully."
        )


# ---------------- RUN ----------------

if __name__ == "__main__":

    initialize_database()

    root = tk.Tk()

    import tkinter.simpledialog

    app = CampusWiFiMonitor(root)

    root.mainloop()
