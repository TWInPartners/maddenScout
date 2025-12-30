import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import random
import json


# --- 1. DATABASE MANAGER ---
class DraftClassDB:
    def __init__(self, db_name="madden_draft_v7.db"):
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        # We replaced specific skill columns with 'skills_json' to hold dynamic data
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS rookies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                draft_year INTEGER,
                name TEXT,
                position TEXT,
                school TEXT,
                class_year TEXT, 
                age INTEGER,
                projected_round TEXT,
                draft_grade_tag TEXT,
                dev_trait TEXT,
                ovr_rating INTEGER,

                -- Base Physicals (Universal)
                speed INTEGER,
                acceleration INTEGER,
                agility INTEGER,
                strength INTEGER,
                awareness INTEGER,
                stamina INTEGER,
                injury INTEGER,

                -- Dynamic Skills (Stored as JSON Text)
                skills_json TEXT 
            )
        """)
        self.conn.commit()

    def save_player(self, data):
        # Convert the dictionary of skills into a JSON string for storage
        skills_str = json.dumps(data['skills'])

        self.cursor.execute("""
            INSERT INTO rookies (draft_year, name, position, school, class_year, age, 
                               projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                               speed, acceleration, strength, awareness, skills_json)
            VALUES (:draft_year, :name, :pos, :school, :class, :age, 
                    :proj_round, :tag, :dev_trait, :ovr, 
                    :speed, :accel, :str, :awr, :skills_json)
        """, {**data, 'skills_json': skills_str})
        self.conn.commit()

    def get_class(self, year):
        self.cursor.execute("SELECT * FROM rookies WHERE draft_year = ? ORDER BY ovr_rating DESC", (year,))
        return self.cursor.fetchall()

    def delete_player(self, player_id):
        self.cursor.execute("DELETE FROM rookies WHERE id = ?", (player_id,))
        self.conn.commit()


# --- 2. LOGIC ENGINE ---
class RookieEngine:
    def __init__(self):
        # EXPANDED CONFIG: Different positions now have different stat requirements
        self.pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action', 'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move'],
            'HB': ['Carrying', 'Break Tackle', 'Trucking', 'Elusiveness', 'BC Vision', 'Catching', 'Kick Return', 'Change of Direction', 'Juke Move', 'Spin Move', 'Break Tackle', 'Carrying', 'Catching', 'Catch in Traffic', 'Jumping', 'Stiff Arm', 'Trucking', 'Short Route', 'Med Route', 'Deep Route', 'Ball Carrier Vision', 'Pass Block', 'Release'],
            'WR': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Short Route', 'Med Route', 'Deep Route', 'Kick Return', 'Carrying', 'Release', 'Change of Direction', 'Juke Move', 'Spin Move', 'Break Tackle', 'Jumping', 'BC Vision'],
            'TE': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Short Route', 'Med Route', 'Deep Route', 'Release', 'BC Vision', 'Lead Block', 'Break Tackle', 'Trucking', 'Break Tackle', 'Stiff Arm', 'Impact Blocking', 'Change of Direction'],
            'OL': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Thoughness'],
            'G': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Thoughness'],
            'C': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Thoughness'],
            'DT': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec'],
            'REDG': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec'],
            'LEDG': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec'],
            'WILL': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MIKE': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec', 'Change of Direction', 'Hit Power', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'SAM': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'CB': ['Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Change of Direction', 'Play Rec', 'Spec Catch', 'Catch in Traffic', 'Carrying', 'Jumping', 'Hit Power', 'Tackle', 'Pursuit'],
            'S': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding', 'Hit Power', 'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Catch in Traffic', 'Spec Catch', 'Press', 'Pursuit'],
            'K/P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Power']
        }

    def calculate_age(self, class_input):
        clean = class_input.upper().replace("(", "").replace(")", "").replace("-", "")
        base = 21
        if "FR" in clean:
            base = 18
        elif "SO" in clean:
            base = 19
        elif "JR" in clean:
            base = 20
        elif "SR" in clean:
            base = 21
        elif "GRAD" in clean:
            base = 22
        return base + 1 if "RS" in clean else base

    def get_round_modifier(self, round_str):
        mapping = {"1st Round": 0.95, "2nd Round": 0.90, "3rd Round": 0.85,
                   "4th Round": 0.80, "5th Round": 0.75, "6th Round": 0.70,
                   "7th Round": 0.65, "UDFA": 0.55}
        return mapping.get(round_str, 0.70)

    def determine_draft_outcome(self, proj_round):
        roll = random.random()
        if "1st" in proj_round or "2nd" in proj_round:
            if roll < 0.15:
                return "BUST", 0.85
            elif roll < 0.90:
                return "Standard", 1.0
            else:
                return "GENERATIONAL", 1.08
        elif "UDFA" in proj_round or "7th" in proj_round:
            if roll < 0.70:
                return "Standard", 1.0
            elif roll < 0.95:
                return "SLEEPER", 1.25
            else:
                return "GEM", 1.40
        else:
            if roll < 0.10:
                return "BUST", 0.80
            elif roll < 0.80:
                return "Standard", 1.0
            else:
                return "SLEEPER", 1.15

    def generate_dev_trait(self, outcome):
        if outcome == "GENERATIONAL": return "X-Factor"
        if outcome == "GEM": return "Superstar"
        if outcome == "SLEEPER": return random.choice(["Star", "Star", "Superstar"])
        if outcome == "BUST": return "Normal"
        return random.choices(['Normal', 'Star', 'Superstar'], weights=[70, 25, 5])[0]

    def convert_stats(self, raw):
        round_decay = self.get_round_modifier(raw['proj_round'])
        tag, luck_mod = self.determine_draft_outcome(raw['proj_round'])
        total_mod = round_decay * luck_mod

        # Physicals (Stickier)
        phys_mod = max(total_mod, 0.90) if tag == "BUST" else max(total_mod, round_decay)

        madden = {
            'draft_year': raw['draft_year'],
            'name': raw['name'],
            'pos': raw['pos'],
            'school': raw['school'],
            'class': raw['class'],
            'age': self.calculate_age(raw['class']),
            'projected_round': raw['proj_round'],
            'draft_grade_tag': tag,
            'dev_trait': self.generate_dev_trait(tag),
            'speed': min(int(int(raw['speed']) * phys_mod * 0.99), 99),
            'accel': min(int(int(raw['accel']) * phys_mod * 0.99), 99),
            'str': min(int(int(raw['str']) * phys_mod), 99),
            'awr': min(int(max(int(raw['awr']) * total_mod * 0.65, 50)), 99)
        }

        # Process Dynamic Skills
        # We loop through the input dictionary for keys starting with "skill_"
        converted_skills = {}
        skill_sum = 0
        skill_count = 0

        for k, v in raw['skills'].items():
            # Apply decay logic to skills
            val = int(int(v) * total_mod * 0.90)
            val = min(val, 99)
            converted_skills[k] = val
            skill_sum += val
            skill_count += 1

        madden['skills'] = converted_skills

        # OVR Calc: Average of (Speed + Awr + Avg(Skills))
        avg_skill = skill_sum / skill_count if skill_count > 0 else 70
        madden['ovr'] = int((madden['speed'] + madden['awr'] + avg_skill) / 3)

        return madden


# --- 3. UI ---
class MaddenScoutApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Madden 26 Scout - Dynamic Edition")
        self.geometry("800x750")
        self.configure(bg="#1e1e1e")
        self.db = DraftClassDB()
        self.engine = RookieEngine()

        self.draft_year_var = tk.StringVar(value="2026")
        self.pos_var = tk.StringVar(value="QB")

        # Temp storage for wizard flow
        self.current_scout_name = ""
        self.current_scout_school = ""

        self.container = tk.Frame(self, bg="#1e1e1e")
        self.container.pack(fill="both", expand=True, padx=20, pady=20)
        self.show_setup_screen()

    def clear_container(self):
        for w in self.container.winfo_children(): w.destroy()

    def show_setup_screen(self):
        self.clear_container()
        tk.Label(self.container, text="Madden 26 Scout", font=("Impact", 20), bg="#1e1e1e", fg="white").pack(pady=10)

        # Setup Inputs
        f = tk.Frame(self.container, bg="#1e1e1e");
        f.pack()
        tk.Label(f, text="Draft Year:", bg="#1e1e1e", fg="#ccc").grid(row=0, column=0)
        tk.Entry(f, textvariable=self.draft_year_var, width=8).grid(row=0, column=1, padx=5)

        # Main Form
        grp = tk.LabelFrame(self.container, text=" Prospect Bio ", bg="#1e1e1e", fg="#4cd137",
                            font=("Arial", 10, "bold"))
        grp.pack(fill="x", pady=10, padx=20)

        g = tk.Frame(grp, bg="#1e1e1e");
        g.pack(pady=10)

        tk.Label(g, text="Name:", bg="#1e1e1e", fg="white").grid(row=0, column=0, sticky="e")
        self.name_entry = tk.Entry(g, width=20);
        self.name_entry.grid(row=0, column=1, padx=5)

        tk.Label(g, text="School:", bg="#1e1e1e", fg="white").grid(row=1, column=0, sticky="e")
        self.school_entry = tk.Entry(g, width=20);
        self.school_entry.grid(row=1, column=1, padx=5)

        tk.Label(g, text="Pos:", bg="#1e1e1e", fg="white").grid(row=0, column=2, sticky="e")
        tk.OptionMenu(g, self.pos_var, *self.engine.pos_config.keys()).grid(row=0, column=3, padx=5)

        tk.Label(g, text="Class:", bg="#1e1e1e", fg="white").grid(row=1, column=2, sticky="e")
        self.class_var = tk.StringVar(value="JR")
        tk.OptionMenu(g, self.class_var, "FR", "FR(RS)", "SO", "SO(RS)", "JR", "JR(RS)", "SR", "SR(RS)", "GRAD").grid(
            row=1, column=3, padx=5)

        tk.Label(g, text="Proj Round:", bg="#1e1e1e", fg="#f0ad4e").grid(row=2, column=0, sticky="e", pady=10)
        self.round_var = tk.StringVar(value="1st Round")
        rounds = ["1st Round", "2nd Round", "3rd Round", "4th Round", "5th Round", "6th Round", "7th Round", "UDFA"]
        tk.OptionMenu(g, self.round_var, *rounds).grid(row=2, column=1, sticky="w", padx=5)

        tk.Button(grp, text="Next: Stats ->", command=self.show_stats_screen, bg="#007acc", fg="white").pack(pady=10)
        tk.Button(self.container, text="View Roster", command=self.show_roster_screen, bg="#444", fg="white").pack(
            fill="x", padx=20)

    def show_stats_screen(self):
        player_name = self.name_entry.get()
        if not player_name:
            return messagebox.showerror("Error", "Please enter a player's name")

        # ---FIXED: Saving School along with Name ---
        self.current_scout_name = player_name
        self.current_scout_school =self.school_entry.get()

        pos = self.pos_var.get()
        # GET DYNAMIC SKILLS LIST
        needed_skills = self.engine.pos_config[pos]

        # CLEAR UI (This destroys name_entry and school_entry)
        self.clear_container()

        tk.Label(self.container, text=f"Scouting:{self.current_scout_name} ({pos})", font=("Arial", 14, "bold"), bg="#1e1e1e", fg="white").pack(pady=5)

        scroll_frame = tk.Frame(self.container, bg="#1e1e1e")
        scroll_frame.pack(fill="both", expand=True)

        # 1. Base Stats
        tk.Label(scroll_frame, text="-- Athletic Profile --", bg="#1e1e1e", fg="#ccc").pack(pady=5)
        base_frame = tk.Frame(scroll_frame, bg="#1e1e1e");
        base_frame.pack()
        self.base_entries = {}
        for i, s in enumerate(['Speed', 'Acceleration', 'Strength', 'Awareness']):
            tk.Label(base_frame, text=s, bg="#1e1e1e", fg="white").grid(row=i, column=0, sticky="e", padx=10)
            e = tk.Entry(base_frame, width=5);
            e.insert(0, "80");
            e.grid(row=i, column=1)
            self.base_entries[s] = e

        # 2. Dynamic Skills (Generated Loop)
        tk.Label(scroll_frame, text="-- Technical Skills --", bg="#1e1e1e", fg="#569cd6").pack(pady=10)
        skill_frame = tk.Frame(scroll_frame, bg="#1e1e1e");
        skill_frame.pack()

        self.skill_entries = {}
        for i, skill_name in enumerate(needed_skills):
            tk.Label(skill_frame, text=skill_name, bg="#1e1e1e", fg="#569cd6").grid(row=i, column=0, sticky="e",
                                                                                    padx=10, pady=2)
            e = tk.Entry(skill_frame, width=5);
            e.insert(0, "75");
            e.grid(row=i, column=1)
            self.skill_entries[skill_name] = e

        # Buttons
        b = tk.Frame(self.container, bg="#1e1e1e");
        b.pack(pady=10)
        tk.Button(b, text="Back", command=self.show_setup_screen).pack(side="left", padx=10)
        # We need to pass the captured name to the processor, but process_player reads entries.
        # Since we are essentially in a wizard flow, we can just store the name in 'self'
        self.current_scout_name = player_name
        tk.Button(b, text="Generate Prospect", command=self.process_player, bg="#28a745", fg="white").pack(side="left")

    def show_roster_screen(self):
        self.clear_container()
        year = self.draft_year_var.get()

        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Draft Board", font=("Arial", 16), bg="#1e1e1e", fg="white").pack(side="left", padx=10)
        tk.Button(h, text="Back", command=self.show_setup_screen).pack(side="right", padx=10)

        # Treeview (Summary)
        cols = ("Name", "Pos", "Round", "Tag", "OVR")
        tree = ttk.Treeview(self.container, columns=cols, show="headings", height=15)

        tree.column("Name", width=140);
        tree.heading("Name", text="Name")
        tree.column("Pos", width=50);
        tree.heading("Pos", text="Pos")
        tree.column("Round", width=80);
        tree.heading("Round", text="Proj Round")
        tree.column("Tag", width=80);
        tree.heading("Tag", text="Status")
        tree.column("OVR", width=50);
        tree.heading("OVR", text="OVR")
        tree.pack(fill="both", expand=True)

        # Insert Data (Handle JSON parsing for tooltip later)
        self.roster_data = {}  # map iid to full row data
        for r in self.db.get_class(year):
            # DB: id(0), year(1), name(2), pos(3), school(4), class(5), age(6), proj(7), tag(8), dev(9), ovr(10), spd(11)... skills(15)
            iid = tree.insert("", "end", values=(r[2], r[3], r[7], r[8], r[10]))
            self.roster_data[iid] = r

        # INSPECT FEATURE (Double Click)
        def on_double_click(event):
            item = tree.selection()[0]
            data = self.roster_data[item]

            # Parse Skills JSON
            skills = json.loads(data[15])  # Column 15 is skills_json

            # Format Popup
            info = f"NAME: {data[2]} ({data[3]})\n"
            info += f"School: {data[4]} | Age: {data[6]}\n"
            info += f"Dev Trait: {data[9]} | Status: {data[8]}\n"
            info += "-" * 30 + "\n"
            info += f"Speed: {data[11]}  Accel: {data[12]}  Str: {data[13]}  Awr: {data[14]}\n"
            info += "-" * 30 + "\nSKILLS:\n"
            for k, v in skills.items():
                info += f"{k}: {v}\n"

            messagebox.showinfo("Scouting Report", info)

        tree.bind("<Double-1>", on_double_click)
        tk.Label(self.container, text="(Double-click a player to see full ratings)", bg="#1e1e1e", fg="#888").pack(
            pady=5)

        def delete():
            if tree.selection():
                self.db.delete_player(self.roster_data[tree.selection()[0]][0])
                tree.delete(tree.selection()[0])

        tk.Button(self.container, text="Delete", command=delete, bg="#d9534f", fg="white").pack(pady=10)

    def process_player(self):
        try:
            # 1. Gather Base
            raw = {
                'draft_year': self.draft_year_var.get(),
                'name': self.current_scout_name,  # <--- UPDATED: Use the saved name variable
                'pos': self.pos_var.get(),
                'school': self.current_scout_school, # NOTE: This might also need saving if it was destroyed!
                'class': self.class_var.get(),
                'proj_round': self.round_var.get(),
                'speed': self.base_entries['Speed'].get(),
                'accel': self.base_entries['Acceleration'].get(),
                'str': self.base_entries['Strength'].get(),
                'awr': self.base_entries['Awareness'].get(),
                'skills': {}
            }
            # 2. Gather Dynamic Skills
            for skill_name, entry_widget in self.skill_entries.items():
                raw['skills'][skill_name] = entry_widget.get()

            # 3. Convert & Save
            final = self.engine.convert_stats(raw)
            self.db.save_player(final)

            messagebox.showinfo("Success",
                                f"Drafted {final['name']}\nOVR: {final['ovr']}\nOutcome: {final['draft_grade_tag']}")
            self.show_setup_screen()
        except ValueError:
            messagebox.showerror("Error", "All stats must be numbers.")


if __name__ == "__main__":
    app = MaddenScoutApp()
    app.mainloop()