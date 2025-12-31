import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
import random
import json
import csv
import os
import threading
import io
import re

# --- NEW IMPORTS FOR LOGOS ---
try:
    import requests
    from PIL import Image, ImageTk, ImageDraw

    HAS_IMG_LIBS = True
except ImportError:
    HAS_IMG_LIBS = False
    print("WARNING: 'requests' or 'pillow' library not found. Logos will be disabled.")
    print("Run: pip install requests pillow")


# --- 1. DATABASE MANAGER ---
class DraftClassDB:
    # Using v16 for Agility/Stamina support
    def __init__(self, db_name="madden_draft_v16.db"):
        self.db_name = db_name
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()

    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS rookies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                draft_year INTEGER,
                name TEXT,
                position TEXT,
                school TEXT,
                class_year TEXT, 
                age INTEGER,
                height TEXT,
                weight INTEGER,
                jersey_num INTEGER,
                race TEXT, 
                appearance_notes TEXT,
                equipment_notes TEXT,
                projected_round TEXT,
                draft_grade_tag TEXT,
                dev_trait TEXT,
                ovr_rating INTEGER,
                speed INTEGER,
                acceleration INTEGER,
                agility INTEGER,
                strength INTEGER,
                stamina INTEGER,
                awareness INTEGER,
                injury INTEGER,
                skills_json TEXT,
                is_created INTEGER DEFAULT 0,
                logo_path TEXT 
            )
        """)
        self.conn.commit()

    def save_player(self, data):
        skills_str = json.dumps(data['skills'])
        self.cursor.execute("""
            INSERT INTO rookies (draft_year, name, position, school, class_year, age, 
                               height, weight, jersey_num, race, appearance_notes, equipment_notes,
                               projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                               speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, logo_path)
            VALUES (:draft_year, :name, :pos, :school, :class, :age, 
                    :height, :weight, :jersey_num, :race, :app_notes, :equip_notes,
                    :projected_round, :draft_grade_tag, :dev_trait, :ovr, 
                    :speed, :accel, :agi, :str, :stam, :awr, :inj, :skills_json, 0, :logo)
        """, {**data, 'skills_json': skills_str})
        self.conn.commit()

    def update_player(self, player_id, data):
        skills_str = json.dumps(data['skills'])
        self.cursor.execute("""
            UPDATE rookies SET 
                name = :name, school = :school, height = :height, weight = :weight,
                jersey_num = :jersey_num, race = :race, appearance_notes = :app_notes, equipment_notes = :equip_notes,
                ovr_rating = :ovr, speed = :speed, acceleration = :accel, agility = :agi, 
                strength = :str, stamina = :stam, awareness = :awr, injury = :inj, 
                skills_json = :skills_json, logo_path = :logo
            WHERE id = :id
        """, {**data, 'skills_json': skills_str, 'id': player_id})
        self.conn.commit()

    def toggle_created_status(self, player_id, current_status):
        new_status = 0 if current_status == 1 else 1
        self.cursor.execute("UPDATE rookies SET is_created = ? WHERE id = ?", (new_status, player_id))
        self.conn.commit()
        return new_status

    def get_class(self, year):
        try:
            year_int = int(year)
        except:
            return []
        self.cursor.execute("SELECT * FROM rookies WHERE draft_year = ? ORDER BY ovr_rating DESC", (year_int,))
        return self.cursor.fetchall()

    def get_player_by_id(self, pid):
        self.cursor.execute("SELECT * FROM rookies WHERE id = ?", (pid,))
        return self.cursor.fetchone()

    def delete_player(self, player_id):
        self.cursor.execute("DELETE FROM rookies WHERE id = ?", (player_id,))
        self.conn.commit()

    def get_dashboard_stats(self, year):
        try:
            year_int = int(year)
        except:
            return {"total": 0, "avg_ovr": 0, "pos_counts": [], "race_counts": []}

        self.cursor.execute("SELECT COUNT(*), AVG(ovr_rating) FROM rookies WHERE draft_year = ?", (year_int,))
        row = self.cursor.fetchone()
        total = row[0] if row else 0
        avg_ovr = row[1] if row and row[1] else 0

        self.cursor.execute("SELECT position, COUNT(*) FROM rookies WHERE draft_year = ? GROUP BY position",
                            (year_int,))
        pos_counts = self.cursor.fetchall()

        self.cursor.execute("SELECT race, COUNT(*) FROM rookies WHERE draft_year = ? GROUP BY race", (year_int,))
        race_counts = self.cursor.fetchall()

        return {"total": total, "avg_ovr": round(avg_ovr, 1), "pos_counts": pos_counts, "race_counts": race_counts}

    def export_to_csv(self, year, filename):
        data = self.get_class(year)
        with open(filename, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(
                ["ID", "Year", "Name", "Pos", "School", "Class", "Age", "Ht", "Wt", "Jsy", "Race", "App", "Equip",
                 "Round", "Tag", "Dev", "OVR", "Spd", "Acc", "Agi", "Str", "Stam", "Awr", "Inj", "Skills", "Created",
                 "Logo"])
            writer.writerows(data)

    def import_from_csv(self, filename):
        with open(filename, 'r') as f:
            reader = csv.reader(f)
            next(reader)
            count = 0
            for row in reader:
                try:
                    if len(row) < 5: continue

                    # Check for existence using key fields
                    self.cursor.execute("SELECT id FROM rookies WHERE draft_year=? AND name=? AND position=?",
                                        (int(row[1]), row[2], row[3]))
                    if self.cursor.fetchone(): continue  # Skip duplicates

                    is_created = int(row[25]) if len(row) > 25 else 0
                    logo_path = row[26] if len(row) > 26 else ""

                    self.cursor.execute("""
                        INSERT INTO rookies (draft_year, name, position, school, class_year, age, 
                                           height, weight, jersey_num, race, appearance_notes, equipment_notes,
                                           projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                                           speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, logo_path)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        int(row[1]), row[2], row[3], row[4], row[5], int(row[6]),
                        row[7], int(row[8]), int(row[9]), row[10], row[11], row[12],
                        row[13], row[14], row[15], int(row[16]), int(row[17]),
                        int(row[18]), int(row[19]), int(row[20]), int(row[21]), int(row[22]), int(row[23]), row[24],
                        is_created, logo_path
                    ))
                    count += 1
                except Exception as e:
                    print(f"Skipping row: {e}")
            self.conn.commit()
            return count

    def close(self):
        self.conn.close()


# --- 2. LOGIC ENGINE ---
class RookieEngine:
    def __init__(self):
        self.pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action',
                   'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move'],
            'HB': ['Carrying', 'BC Vision', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Stiff Arm', 'Trucking', 'Catching', 'Kick Return', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Break Tackle', 'Carrying', 'Catching', 'Catch in Traffic', 'Jumping', 'Stiff Arm', 'Trucking',
                   'Short Route', 'Med Route', 'Deep Route', 'Ball Carrier Vision', 'Pass Block', 'Release'],
            'WR': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Short Route', 'Med Route', 'Deep Route',
                   'Kick Return', 'Carrying', 'Release', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Break Tackle', 'Jumping', 'BC Vision'],
            'TE': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Run Block', 'Run Block Power',
                   'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Short Route',
                   'Med Route', 'Deep Route', 'Release', 'BC Vision', 'Lead Block', 'Break Tackle', 'Trucking',
                   'Break Tackle', 'Stiff Arm', 'Impact Blocking', 'Change of Direction'],
            'OT': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                   'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'G': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'C': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'DT': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec'],
            'REDG': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                     'Play Rec'],
            'LEDG': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                     'Play Rec'],
            'WILL': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                     'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MIKE': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec',
                     'Change of Direction', 'Hit Power', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'SAM': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                    'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'CB': ['Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Change of Direction', 'Play Rec',
                   'Spec Catch', 'Catch in Traffic', 'Carrying', 'Jumping', 'Hit Power', 'Tackle', 'Pursuit'],
            'S': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                  'Hit Power', 'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Catch in Traffic',
                  'Spec Catch', 'Press', 'Pursuit'],
            'K/P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                    'Throw Power']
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

    def convert_physical(self, raw_val, outcome_tag):
        try:
            val = int(raw_val)
        except:
            val = 70

        nfl_val = val * 0.96
        if val > 95: nfl_val = val * 0.98
        variance = random.randint(-2, 2)
        nfl_val += variance

        if outcome_tag == "BUST":
            nfl_val -= 2
        elif outcome_tag in ["GEM", "GENERATIONAL"]:
            nfl_val += 1

        return min(int(nfl_val), 99)

    def convert_stats(self, raw):
        round_decay = self.get_round_modifier(raw['proj_round'])
        tag, luck_mod = self.determine_draft_outcome(raw['proj_round'])
        skill_mod = round_decay * luck_mod

        pos = raw['pos']
        try:
            p_weight = int(raw['weight'])
        except:
            p_weight = 220
        try:
            user_inj_input = int(raw.get('inj', 85))
        except:
            user_inj_input = 85
        try:
            p_str = int(raw['str'])
        except:
            p_str = 70

        bulk_positions = ['HB', 'C', 'G', 'OT', 'DT', 'REDG', 'LEDG', 'WILL', 'MIKE', 'SAM']
        if pos in bulk_positions:
            p_weight += random.randint(5, 15)
            p_str += random.randint(3, 8)
            p_str = min(p_str, 99)

        avg_weights = {
            'QB': 225, 'HB': 215, 'WR': 200, 'TE': 255, 'OT': 315, 'G': 315, 'C': 310,
            'DT': 310, 'REDG': 270, 'LEDG': 270, 'WILL': 235, 'MIKE': 245, 'SAM': 250,
            'CB': 195, 'S': 208, 'K/P': 205
        }
        is_high_speed = pos in ['HB', 'WR', 'TE', 'CB', 'S', 'WILL', 'MIKE', 'SAM']
        avg_w = avg_weights.get(pos, 230)
        weight_diff = p_weight - avg_w
        sturdiness_bonus = max(min(weight_diff * 0.5, 7), -7)

        if is_high_speed:
            exposure_penalty = -4;
            random_factor = random.randint(-12, 8)
        elif pos in ['OT', 'G', 'C', 'DT', 'REDG', 'LEDG']:
            exposure_penalty = -2;
            random_factor = random.randint(-5, 5)
        else:
            exposure_penalty = 4;
            random_factor = random.randint(-5, 8)

        final_inj = int(user_inj_input + sturdiness_bonus + exposure_penalty + random_factor)
        final_inj = max(min(final_inj, 99), 50)

        app_list = []
        if raw.get('is_long_hair'): app_list.append("Long Hair")
        if raw.get('is_locs'): app_list.append("Locs")
        if raw.get('is_beard'): app_list.append("Beard")

        madden = {
            'draft_year': raw['draft_year'],
            'name': raw['name'],
            'pos': raw['pos'],
            'school': raw['school'],
            'class': raw['class'],
            'age': self.calculate_age(raw['class']),
            'height': raw['height'],
            'weight': p_weight,
            'jersey_num': int(raw['jersey']),
            'race': raw['race'],
            'app_notes': ", ".join(app_list),
            'equip_notes': raw['equip'],
            'logo': raw.get('logo', ''),
            'projected_round': raw['proj_round'],
            'draft_grade_tag': tag,
            'dev_trait': self.generate_dev_trait(tag),
            'speed': self.convert_physical(raw['speed'], tag),
            'accel': self.convert_physical(raw['accel'], tag),
            'agi': self.convert_physical(raw.get('agi', 80), tag),
            'str': self.convert_physical(p_str, tag),
            'stam': self.convert_physical(raw.get('stam', 80), tag),
            'awr': min(int(max(int(raw['awr']) * skill_mod * 0.65, 50)), 99),
            'inj': final_inj
        }

        skill_dict = {}
        for k, v in raw['skills'].items():
            val = min(int(int(v) * skill_mod * 0.90), 99)
            skill_dict[k] = val
        madden['skills'] = skill_dict
        avg_skill = sum(skill_dict.values()) / len(skill_dict) if skill_dict else 70
        madden['ovr'] = int((madden['speed'] + madden['awr'] + avg_skill) / 3)
        return madden


# --- 3. LOGO MANAGER ---
class LogoManager:
    def __init__(self):
        self.cache_dir = "logos"
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)

        self.school_domains = {
            "ohio state": "osu.edu", "alabama": "ua.edu", "lsu": "lsu.edu", "usc": "usc.edu",
            "ucla": "ucla.edu", "notre dame": "nd.edu", "penn state": "psu.edu", "texas a&m": "tamu.edu",
            "ole miss": "olemiss.edu", "oklahoma": "ou.edu", "florida state": "fsu.edu", "michigan state": "msu.edu",
            "georgia": "uga.edu", "virginia tech": "vt.edu", "georgia tech": "gatech.edu", "unc": "unc.edu",
            "smu": "smu.edu", "tcu": "tcu.edu", "byu": "byu.edu", "ucf": "ucf.edu", "michigan": "umich.edu",
            "texas": "utexas.edu", "florida": "ufl.edu", "miami": "miami.edu", "oregon": "uoregon.edu"
        }

    def get_local_path(self, school_name):
        safe_name = "".join(c for c in school_name if c.isalnum()).rstrip()
        return os.path.join(self.cache_dir, f"{safe_name}.png")

    def create_placeholder(self, school_name, path):
        if not HAS_IMG_LIBS: return
        try:
            img = Image.new('RGB', (100, 100), color=(50, 50, 50))
            d = ImageDraw.Draw(img)
            img.save(path)
        except Exception as e:
            print(f"Placeholder error: {e}")

    def fetch_logo(self, school_name, callback=None):
        if not HAS_IMG_LIBS: return

        def run():
            local_path = self.get_local_path(school_name)
            if os.path.exists(local_path):
                if callback: callback(local_path)
                return

            clean_name = school_name.lower().strip()
            domain = self.school_domains.get(clean_name, clean_name.replace(" ", "") + ".edu")
            url = f"https://www.google.com/s2/favicons?domain={domain}&sz=128"

            try:
                response = requests.get(url, timeout=3)
                if response.status_code == 200:
                    with open(local_path, 'wb') as f:
                        f.write(response.content)
                    if callback: callback(local_path)
                else:
                    self.create_placeholder(school_name, local_path)
                    if callback: callback(local_path)
            except:
                self.create_placeholder(school_name, local_path)
                if callback: callback(local_path)

        threading.Thread(target=run, daemon=True).start()


# --- 4. UI ---
class MaddenScoutApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Madden 26 Scout - Initializing...")
        self.geometry("1400x850")  # WIDER for split screen columns
        self.configure(bg="#1e1e1e")
        self.update()

        self.engine = RookieEngine()
        self.logo_mgr = LogoManager()

        self.current_screen_name = "setup"
        self.draft_year_var = tk.StringVar(value="2026")
        self.pos_var = tk.StringVar(value="QB")
        self.scout_data = {}
        self.target_db_path = "madden_draft_v16.db"

        # Startup Logic
        session_resumed = self.handle_startup()
        self.db = DraftClassDB(self.target_db_path)
        self.title(f"Madden 26 Scout - {os.path.basename(self.target_db_path)}")

        self.create_toolbar()
        self.container = tk.Frame(self, bg="#1e1e1e")
        self.container.pack(fill="both", expand=True, padx=20, pady=20)

        if session_resumed:
            self.route_to_screen()
        else:
            self.show_setup_screen()

        self.protocol("WM_DELETE_WINDOW", self.on_closing)

    def handle_startup(self):
        config_file = "scout_config.json"
        if not os.path.exists(config_file): return False
        try:
            with open(config_file, 'r') as f:
                data = json.load(f)
            last_db = data.get('last_db')
            auto_resume = data.get('auto_resume', False)

            if auto_resume and last_db and os.path.exists(last_db):
                self.target_db_path = last_db
                self.draft_year_var.set(data.get('last_year', '2026'))
                self.current_screen_name = data.get('last_screen', 'setup')
                return True

            if last_db and os.path.exists(last_db):
                msg = f"Found previously used database:\n{os.path.basename(last_db)}\n\nLoad this file?"
                if messagebox.askyesno("Load Database", msg, parent=self):
                    self.target_db_path = last_db
                    return False
        except:
            pass
        return False

    def save_config(self, auto_resume=False):
        data = {'last_db': self.target_db_path, 'last_year': self.draft_year_var.get(),
                'last_screen': self.current_screen_name, 'auto_resume': auto_resume}
        try:
            with open("scout_config.json", 'w') as f:
                json.dump(data, f)
        except:
            pass

    def on_closing(self):
        if messagebox.askyesno("Save Session",
                               "Save your current progress and position?\n(If No, app will ask to verify database next time)",
                               parent=self):
            self.save_config(auto_resume=True)
        else:
            self.save_config(auto_resume=False)
        self.destroy()

    def route_to_screen(self):
        if self.current_screen_name == "roster":
            self.show_roster_screen()
        elif self.current_screen_name == "dashboard":
            self.show_dashboard_screen()
        elif self.current_screen_name == "creation":
            self.show_creation_mode()
        else:
            self.show_setup_screen()

    def create_toolbar(self):
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Open Database...", command=self.open_database)
        file_menu.add_command(label="Export Class to CSV", command=self.export_csv)
        file_menu.add_command(label="Import Class from CSV", command=self.import_csv)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_closing)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Creation Mode (Checklist)", command=self.show_creation_mode)
        view_menu.add_command(label="Class Dashboard", command=self.show_dashboard_screen)
        view_menu.add_command(label="Roster List", command=self.show_roster_screen)
        view_menu.add_command(label="Add New Player", command=self.show_setup_screen)
        menubar.add_cascade(label="View", menu=view_menu)

        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="Edit Selected Player", command=self.edit_selected_player)
        edit_menu.add_command(label="Delete Selected Player", command=self.delete_selected_player)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        self.config(menu=menubar)

    def open_database(self):
        f = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db")])
        if f:
            self.db.close();
            self.db = DraftClassDB(f)
            self.target_db_path = f
            self.save_config(auto_resume=False)
            self.title(f"Madden 26 Scout - {os.path.basename(f)}")
            self.show_roster_screen()

    def export_csv(self):
        yr = self.draft_year_var.get()
        f = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"DraftClass_{yr}.csv",
                                         filetypes=[("CSV", "*.csv")])
        if f: self.db.export_to_csv(yr, f); messagebox.showinfo("Export", "Success!")

    def import_csv(self):
        f = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if f:
            if messagebox.askyesno("Import", "Add players from CSV?", parent=self):
                try:
                    c, skipped = self.db.import_from_csv(f)
                    messagebox.showinfo("Success", f"Imported {c} players.\nSkipped {skipped} duplicates.", parent=self)
                    self.show_roster_screen()
                except Exception as e:
                    messagebox.showerror("Error", str(e), parent=self)

    # --- SCREEN 1: BIO ---
    def show_setup_screen(self):
        self.current_screen_name = "setup"
        self.clear_container()

        self.current_logo_path = ""

        def update_logo_display(path):
            if HAS_IMG_LIBS and os.path.exists(path):
                try:
                    img = Image.open(path).resize((100, 100), Image.Resampling.LANCZOS)
                    photo = ImageTk.PhotoImage(img)
                    self.logo_label.config(image=photo);
                    self.logo_label.image = photo
                    self.current_logo_path = path
                except:
                    pass

        def on_school_focus_out(event):
            school = self.school_entry.get()
            if school: self.logo_mgr.fetch_logo(school, update_logo_display)

        def refresh_logo():
            school = self.school_entry.get()
            if school:
                path = self.logo_mgr.get_local_path(school)
                if os.path.exists(path): os.remove(path)
                self.logo_mgr.fetch_logo(school, update_logo_display)

        tk.Label(self.container, text="Madden 26 Scout", font=("Impact", 20), bg="#1e1e1e", fg="white").pack(pady=5)

        f = tk.Frame(self.container, bg="#1e1e1e");
        f.pack()
        tk.Label(f, text="Draft Year:", bg="#1e1e1e", fg="#ccc").grid(row=0, column=0)
        tk.Entry(f, textvariable=self.draft_year_var, width=8).grid(row=0, column=1, padx=5)

        grp = tk.LabelFrame(self.container, text=" Player Bio ", bg="#1e1e1e", fg="#4cd137", font=("Arial", 10, "bold"))
        grp.pack(fill="x", pady=10, padx=20)

        input_subframe = tk.Frame(grp, bg="#1e1e1e")
        input_subframe.pack(side="left", fill="both", expand=True)
        logo_subframe = tk.Frame(grp, bg="#1e1e1e")
        logo_subframe.pack(side="right", padx=20, pady=10)

        self.logo_label = tk.Label(logo_subframe, bg="#1e1e1e")
        self.logo_label.pack()

        g = tk.Frame(input_subframe, bg="#1e1e1e");
        g.pack(pady=5)
        tk.Label(g, text="Name:", bg="#1e1e1e", fg="white").grid(row=0, column=0, sticky="e")
        self.name_entry = tk.Entry(g, width=20);
        self.name_entry.grid(row=0, column=1, padx=5)
        tk.Label(g, text="School:", bg="#1e1e1e", fg="white").grid(row=0, column=2, sticky="e")
        self.school_entry = tk.Entry(g, width=20);
        self.school_entry.grid(row=0, column=3, padx=5)
        self.school_entry.bind("<FocusOut>", on_school_focus_out)
        tk.Button(g, text="⟳ Logo", command=refresh_logo, font=("Arial", 8), bg="#333", fg="white").grid(row=0,
                                                                                                         column=4,
                                                                                                         padx=2)

        tk.Label(g, text="Pos:", bg="#1e1e1e", fg="white").grid(row=1, column=0, sticky="e")
        tk.OptionMenu(g, self.pos_var, *self.engine.pos_config.keys()).grid(row=1, column=1, sticky="w", padx=5)
        tk.Label(g, text="Class:", bg="#1e1e1e", fg="white").grid(row=1, column=2, sticky="e")
        self.class_var = tk.StringVar(value="JR")
        tk.OptionMenu(g, self.class_var, "FR", "FR(RS)", "SO", "SO(RS)", "JR", "JR(RS)", "SR", "SR(RS)", "GRAD").grid(
            row=1, column=3, sticky="w", padx=5)

        tk.Label(g, text="Height:", bg="#1e1e1e", fg="#ccc").grid(row=2, column=0, sticky="e")
        self.height_entry = tk.Entry(g, width=8);
        self.height_entry.grid(row=2, column=1, sticky="w", padx=5)
        tk.Label(g, text="Weight:", bg="#1e1e1e", fg="#ccc").grid(row=2, column=2, sticky="e")
        self.weight_entry = tk.Entry(g, width=8);
        self.weight_entry.grid(row=2, column=3, sticky="w", padx=5)

        tk.Label(g, text="Jersey #:", bg="#1e1e1e", fg="#ccc").grid(row=3, column=0, sticky="e")
        self.jersey_entry = tk.Entry(g, width=5);
        self.jersey_entry.grid(row=3, column=1, sticky="w", padx=5)
        tk.Label(g, text="Race:", bg="#1e1e1e", fg="#ccc").grid(row=3, column=2, sticky="e")
        self.race_var = tk.StringVar(value="Dark African American")
        race_options = ["Dark African American", "Light African American", "Medium African American",
                        "White", "Pacific Asian Islander", "Asian", "Indian", "Spanish"]
        tk.OptionMenu(g, self.race_var, *race_options).grid(row=3, column=3, sticky="w", padx=5)

        tk.Label(g, text="Proj Round:", bg="#1e1e1e", fg="#f0ad4e").grid(row=4, column=0, sticky="e", pady=5)
        self.round_var = tk.StringVar(value="1st Round")
        rounds = ["1st Round", "2nd Round", "3rd Round", "4th Round", "5th Round", "6th Round", "7th Round", "UDFA"]
        tk.OptionMenu(g, self.round_var, *rounds).grid(row=4, column=1, sticky="w", padx=5)

        vis_grp = tk.LabelFrame(self.container, text=" Visual & Gear ", bg="#1e1e1e", fg="#00bfff",
                                font=("Arial", 10, "bold"))
        vis_grp.pack(fill="x", pady=5, padx=20)
        v = tk.Frame(vis_grp, bg="#1e1e1e");
        v.pack(pady=5)

        self.chk_hair = tk.IntVar();
        self.chk_locs = tk.IntVar();
        self.chk_beard = tk.IntVar()
        tk.Checkbutton(v, text="Long Hair", variable=self.chk_hair, bg="#1e1e1e", fg="white", selectcolor="#444").pack(
            side="left", padx=10)
        tk.Checkbutton(v, text="Locs", variable=self.chk_locs, bg="#1e1e1e", fg="white", selectcolor="#444").pack(
            side="left", padx=10)
        tk.Checkbutton(v, text="Beard", variable=self.chk_beard, bg="#1e1e1e", fg="white", selectcolor="#444").pack(
            side="left", padx=10)

        tk.Label(vis_grp, text="Equipment:", bg="#1e1e1e", fg="#888").pack(anchor="w", padx=10)
        self.equip_entry = tk.Entry(vis_grp, width=50);
        self.equip_entry.pack(padx=10, pady=5)

        tk.Button(self.container, text="Next: Stats ->", command=self.show_stats_screen, bg="#007acc", fg="white",
                  font=("Arial", 12)).pack(pady=15)

    # --- SCREEN 2: STATS ---
    def show_stats_screen(self):
        if not self.name_entry.get(): return messagebox.showerror("Error", "Name required")

        self.scout_data = {
            'draft_year': self.draft_year_var.get(),
            'name': self.name_entry.get(),
            'school': self.school_entry.get(),
            'pos': self.pos_var.get(),
            'class': self.class_var.get(),
            'height': self.height_entry.get() or "6'0",
            'weight': self.weight_entry.get() or "200",
            'jersey': self.jersey_entry.get() or "0",
            'race': self.race_var.get(),
            'proj_round': self.round_var.get(),
            'is_long_hair': self.chk_hair.get(),
            'is_locs': self.chk_locs.get(),
            'is_beard': self.chk_beard.get(),
            'equip': self.equip_entry.get(),
            'logo': self.current_logo_path
        }

        needed = self.engine.pos_config.get(self.scout_data['pos'], [])
        self.clear_container()

        tk.Label(self.container, text=f"Scouting: {self.scout_data['name']}", font=("Arial", 14, "bold"), bg="#1e1e1e",
                 fg="white").pack(pady=5)
        sf = tk.Frame(self.container, bg="#1e1e1e");
        sf.pack(fill="both", expand=True)
        tk.Label(sf, text="-- Athletic Profile --", bg="#1e1e1e", fg="#ccc").pack(pady=5)
        bf = tk.Frame(sf, bg="#1e1e1e");
        bf.pack()
        self.base_entries = {}
        for i, s in enumerate(['Speed', 'Acceleration', 'Agility', 'Strength', 'Stamina', 'Awareness', 'Injury']):
            tk.Label(bf, text=s, bg="#1e1e1e", fg="white").grid(row=i, column=0, sticky="e", padx=10)
            e = tk.Entry(bf, width=5);
            e.insert(0, "80");
            e.grid(row=i, column=1)
            self.base_entries[s] = e

        tk.Label(sf, text="-- CFB 25 Ratings --", bg="#1e1e1e", fg="#569cd6").pack(pady=10)
        skf = tk.Frame(sf, bg="#1e1e1e");
        skf.pack()
        self.skill_entries = {}
        row = 0;
        col = 0
        for sn in needed:
            tk.Label(skf, text=sn, bg="#1e1e1e", fg="#569cd6").grid(row=row, column=col, sticky="e", padx=5, pady=2)
            e = tk.Entry(skf, width=5);
            e.insert(0, "75");
            e.grid(row=row, column=col + 1, padx=5, pady=2)
            self.skill_entries[sn] = e
            col += 2
            if col > 2: col = 0; row += 1

        b = tk.Frame(self.container, bg="#1e1e1e");
        b.pack(pady=10)
        tk.Button(b, text="Back", command=self.show_setup_screen).pack(side="left", padx=10)
        tk.Button(b, text="Generate Prospect", command=self.process_player, bg="#28a745", fg="white").pack(side="left")

    def process_player(self):
        try:
            raw = self.scout_data.copy()
            raw['speed'] = self.base_entries['Speed'].get()
            raw['accel'] = self.base_entries['Acceleration'].get()
            raw['agi'] = self.base_entries['Agility'].get()
            raw['str'] = self.base_entries['Strength'].get()
            raw['stam'] = self.base_entries['Stamina'].get()
            raw['awr'] = self.base_entries['Awareness'].get()
            raw['inj'] = self.base_entries['Injury'].get()

            raw['skills'] = {}
            for k, v in self.skill_entries.items(): raw['skills'][k] = v.get()

            final = self.engine.convert_stats(raw)
            self.db.save_player(final)
            messagebox.showinfo("Success",
                                f"Drafted {final['name']}\nOVR: {final['ovr']}\nOutcome: {final['draft_grade_tag']}")
            self.show_setup_screen()
        except ValueError:
            messagebox.showerror("Error", "Check that numeric fields (Weight, Jersey, Stats) contain numbers.")

    # --- CREATION MODE (UPDATED FOR TOP 5) ---
    def show_creation_mode(self):
        self.current_screen_name = "creation"
        year = self.draft_year_var.get()

        win = tk.Toplevel(self)
        win.title(f"Madden Creation Station - Class {year}")
        win.geometry("1400x800")
        win.configure(bg="#1e1e1e")
        win.lift()
        win.focus_force()

        paned = tk.PanedWindow(win, orient=tk.HORIZONTAL, bg="#1e1e1e", sashwidth=4, sashrelief="ridge")
        paned.pack(fill="both", expand=True, padx=5, pady=5)

        # --- LEFT PANE ---
        left_frame = tk.Frame(paned, bg="#2d2d2d", width=450)
        paned.add(left_frame)

        lbl_header = tk.Label(left_frame, text=f"Draft Class {year}", font=("Arial", 14, "bold"), bg="#2d2d2d",
                              fg="#00bfff")
        lbl_header.pack(pady=5)

        tk.Label(left_frame, text="Top 5 Highlighted in Gold", bg="#2d2d2d", fg="#FFD700",
                 font=("Arial", 9, "bold")).pack(pady=2)

        # UPDATED COLUMNS: Added "Rank" and "Round"
        cols = ("Status", "Rank", "Name", "Pos", "Round", "OVR")
        tree = ttk.Treeview(left_frame, columns=cols, show="headings", selectmode="browse")

        tree.column("Status", width=30, anchor="center");
        tree.heading("Status", text="✔")
        tree.column("Rank", width=40, anchor="center");
        tree.heading("Rank", text="#")
        tree.column("Name", width=140, anchor="w");
        tree.heading("Name", text="Name")
        tree.column("Pos", width=50, anchor="center");
        tree.heading("Pos", text="Pos")
        tree.column("Round", width=80, anchor="center");
        tree.heading("Round", text="Proj Rd")
        tree.column("OVR", width=40, anchor="center");
        tree.heading("OVR", text="OVR")

        scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=tree.yview)
        tree.configure(yscroll=scrollbar.set)

        tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)

        # --- TAG STYLES ---
        # Top 5 = Gold Text
        tree.tag_configure("top5", foreground="#FFD700", font=("Arial", 10, "bold"))
        # Completed = Crossed Out
        tree.tag_configure("done", foreground="#666", font=("Arial", 10, "overstrike"))
        # Standard = White
        tree.tag_configure("todo", foreground="white")

        # --- RIGHT PANE ---
        right_frame = tk.Frame(paned, bg="#1e1e1e")
        paned.add(right_frame)

        header_frm = tk.Frame(right_frame, bg="#1e1e1e")
        header_frm.pack(fill="x", padx=20, pady=10)

        self.det_logo_lbl = tk.Label(header_frm, bg="#1e1e1e")
        self.det_logo_lbl.pack(side="right")

        self.det_name_lbl = tk.Label(header_frm, text="Select a Player", font=("Impact", 28), bg="#1e1e1e", fg="white")
        self.det_name_lbl.pack(side="left", fill="x")

        details_container = tk.Frame(right_frame, bg="#1e1e1e")
        details_container.pack(fill="both", expand=True, padx=20)

        def display_player_details(data):
            for widget in details_container.winfo_children(): widget.destroy()

            bio_frame = tk.LabelFrame(details_container, text=" Player Info ", bg="#1e1e1e", fg="#00bfff",
                                      font=("Arial", 12, "bold"))
            bio_frame.pack(fill="x", pady=5)

            def mk_field(p, lbl, val, r, c):
                tk.Label(p, text=lbl, font=("Arial", 10, "bold"), bg="#1e1e1e", fg="#ccc").grid(row=r, column=c,
                                                                                                sticky="e", padx=5,
                                                                                                pady=2)
                tk.Label(p, text=str(val), font=("Arial", 11), bg="#1e1e1e", fg="white").grid(row=r, column=c + 1,
                                                                                              sticky="w", padx=5,
                                                                                              pady=2)

            mk_field(bio_frame, "Position:", data[3], 0, 0)
            mk_field(bio_frame, "Jersey #:", data[9], 0, 2)
            mk_field(bio_frame, "Age:", data[6], 0, 4)

            mk_field(bio_frame, "Height:", data[7], 1, 0)
            mk_field(bio_frame, "Weight:", data[8], 1, 2)
            mk_field(bio_frame, "Dev Trait:", data[15], 1, 4)

            mk_field(bio_frame, "School:", data[4], 2, 0)
            mk_field(bio_frame, "Skin/Race:", data[10], 2, 2)
            mk_field(bio_frame, "College Yr:", data[5], 2, 4)

            app_frame = tk.LabelFrame(details_container, text=" Visuals ", bg="#1e1e1e", fg="#f0ad4e",
                                      font=("Arial", 12, "bold"))
            app_frame.pack(fill="x", pady=5)

            tk.Label(app_frame, text=f"Appearance Notes: {data[11]}", bg="#1e1e1e", fg="white", wraplength=600,
                     justify="left").pack(anchor="w", padx=10, pady=2)
            tk.Label(app_frame, text=f"Equipment Notes: {data[12]}", bg="#1e1e1e", fg="white", wraplength=600,
                     justify="left").pack(anchor="w", padx=10, pady=2)

            rat_frame = tk.LabelFrame(details_container, text=" Ratings ", bg="#1e1e1e", fg="#4cd137",
                                      font=("Arial", 12, "bold"))
            rat_frame.pack(fill="both", expand=True, pady=5)

            base_stats = {
                "Speed": data[17], "Acceleration": data[18], "Agility": data[19],
                "Strength": data[20], "Stamina": data[21], "Awareness": data[22],
                "Injury": data[23]
            }

            r_row, r_col = 0, 0
            for k, v in base_stats.items():
                f = tk.Frame(rat_frame, bg="#333", padx=5, pady=5, borderwidth=1, relief="solid")
                f.grid(row=r_row, column=r_col, padx=10, pady=10, sticky="ew")
                tk.Label(f, text=k.upper(), bg="#333", fg="#ccc", font=("Arial", 8)).pack()
                tk.Label(f, text=str(v), bg="#333", fg="#00ff00", font=("Arial", 16, "bold")).pack()
                r_col += 1
                if r_col > 6: r_col = 0; r_row += 1

            skills = json.loads(data[24])
            tk.Label(rat_frame, text="-- Position Skills --", bg="#1e1e1e", fg="#888").grid(row=r_row + 1, columnspan=8,
                                                                                            pady=10)

            s_row = r_row + 2
            s_col = 0
            for k, v in skills.items():
                txt = f"{k}: {v}"
                lbl = tk.Label(rat_frame, text=txt, bg="#1e1e1e", fg="white", font=("Arial", 11), borderwidth=1,
                               relief="flat", padx=5, pady=2)
                lbl.grid(row=s_row, column=s_col, sticky="w", padx=5, pady=2)
                s_col += 1
                if s_col > 3: s_col = 0; s_row += 1

            self.det_name_lbl.config(text=f"{data[2]} ({data[16]} OVR)")

            if data[26] and os.path.exists(data[26]):
                try:
                    img = Image.open(data[26]).resize((100, 100), Image.Resampling.LANCZOS)
                    ph = ImageTk.PhotoImage(img)
                    self.det_logo_lbl.config(image=ph);
                    self.det_logo_lbl.image = ph
                except:
                    self.det_logo_lbl.config(image='')
            else:
                self.det_logo_lbl.config(image='')

        self.checklist_data = {}

        def on_select(event):
            sel = tree.selection()
            if not sel: return
            item_id = sel[0]
            db_id = self.checklist_data[item_id]["id"]
            player_data = self.db.get_player_by_id(db_id)
            if player_data: display_player_details(player_data)

        def toggle_status(event):
            region = tree.identify("region", event.x, event.y)
            if region != "cell": return
            col = tree.identify_column(event.x)
            if col == "#1":
                item = tree.selection()[0]
                if not item: return
                data = self.checklist_data[item]
                new_status = self.db.toggle_created_status(data["id"], data["created"])
                self.checklist_data[item]["created"] = new_status

                # Logic for refreshing the icon and tag
                is_done = new_status == 1
                icon = "☑" if is_done else "☐"

                # Check rank for tag
                rank_val = tree.set(item, "Rank")
                try:
                    rank_int = int(rank_val)
                except:
                    rank_int = 999

                if is_done:
                    tag = "done"
                elif rank_int <= 5:
                    tag = "top5"  # Preserve Gold for Top 5
                else:
                    tag = "todo"

                tree.item(item, values=(icon, tree.set(item, "Rank"), tree.set(item, "Name"), tree.set(item, "Pos"),
                                        tree.set(item, "Round"), tree.set(item, "OVR")), tags=(tag,))
                on_select(None)

        def load_list():
            for i in tree.get_children(): tree.delete(i)
            players = self.db.get_class(year)
            if not players: return

            for i, r in enumerate(players):
                # r indexes: 0:id, 2:name, 3:pos, 13:proj_round, 16:ovr, 25:is_created
                is_done = r[25] == 1
                rank = i + 1
                icon = "☑" if is_done else "☐"

                if is_done:
                    tag = "done"
                elif rank <= 5:
                    tag = "top5"  # Top 5 Gold Tag
                else:
                    tag = "todo"

                # Added Rank (#) and Proj Round to values
                iid = tree.insert("", "end", values=(icon, rank, r[2], r[3], r[13], r[16]), tags=(tag,))
                self.checklist_data[iid] = {"id": r[0], "created": r[25]}

            if tree.get_children():
                tree.selection_set(tree.get_children()[0])
                on_select(None)

        tree.bind("<<TreeviewSelect>>", on_select)
        tree.bind("<ButtonRelease-1>", toggle_status)
        load_list()

    # --- DASHBOARD ---
    def show_dashboard_screen(self):
        self.current_screen_name = "dashboard"
        self.clear_container()
        year = self.draft_year_var.get()
        stats = self.db.get_dashboard_stats(year)

        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Class Dashboard", font=("Impact", 20), bg="#1e1e1e", fg="#ffcc00").pack(side="left",
                                                                                                          padx=10)
        tk.Button(h, text="Back", command=self.show_setup_screen).pack(side="right", padx=10)

        c = tk.Frame(self.container, bg="#1e1e1e");
        c.pack(fill="x", pady=20)

        def mk(p, t, v, cl):
            f = tk.Frame(p, bg=cl, padx=5, pady=5);
            f.pack(side="left", expand=True, fill="both", padx=10)
            tk.Label(f, text=t, bg=cl, fg="white").pack();
            tk.Label(f, text=str(v), bg=cl, fg="white", font=("Arial", 24, "bold")).pack()

        mk(c, "Total Prospects", stats['total'], "#007acc");
        mk(c, "Avg OVR", stats['avg_ovr'], "#28a745")

        table_frame = tk.Frame(self.container, bg="#1e1e1e")
        table_frame.pack(fill="both", expand=True, padx=10)

        left_frame = tk.Frame(table_frame, bg="#1e1e1e");
        left_frame.pack(side="left", fill="both", expand=True, padx=5)
        tk.Label(left_frame, text="Positional Breakdown", font=("Arial", 12, "bold"), bg="#1e1e1e", fg="white").pack(
            pady=5)
        tr = ttk.Treeview(left_frame, columns=("Pos", "Count"), show="headings", height=10)
        tr.heading("Pos", text="Position");
        tr.heading("Count", text="Count")
        tr.column("Pos", width=100, anchor="center");
        tr.column("Count", width=100, anchor="center")
        tr.pack(fill="both", expand=True)
        for p, count in stats['pos_counts']: tr.insert("", "end", values=(p, count))

        right_frame = tk.Frame(table_frame, bg="#1e1e1e");
        right_frame.pack(side="right", fill="both", expand=True, padx=5)
        tk.Label(right_frame, text="Demographics Breakdown", font=("Arial", 12, "bold"), bg="#1e1e1e", fg="white").pack(
            pady=5)
        dr = ttk.Treeview(right_frame, columns=("Race", "Count"), show="headings", height=10)
        dr.heading("Race", text="Race/Skin Tone");
        dr.heading("Count", text="Count")
        dr.column("Race", width=200, anchor="w");
        dr.column("Count", width=80, anchor="center")
        dr.pack(fill="both", expand=True)
        for race, count in stats['race_counts']: dr.insert("", "end", values=(race, count))

    # --- ROSTER ---
    def show_roster_screen(self):
        self.current_screen_name = "roster"
        self.clear_container()
        year = self.draft_year_var.get()
        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Draft Board", font=("Arial", 16), bg="#1e1e1e", fg="white").pack(side="left", padx=10)
        tk.Button(h, text="Back", command=self.show_setup_screen).pack(side="right", padx=10)

        cols = ("Name", "Pos", "Ht", "Wt", "Round", "Tag", "OVR")
        self.tree = ttk.Treeview(self.container, columns=cols, show="headings", height=15)
        for c in cols: self.tree.heading(c, text=c); self.tree.column(c, width=70)
        self.tree.column("Name", width=140);
        self.tree.pack(fill="both", expand=True)

        self.roster_data = {}
        for r in self.db.get_class(year):
            iid = self.tree.insert("", "end", values=(r[2], r[3], r[7], r[8], r[13], r[14], r[16]))
            self.roster_data[iid] = r

        self.tree.bind("<Double-1>", lambda e: self.edit_selected_player())
        self.context_menu = tk.Menu(self, tearoff=0)
        self.context_menu.add_command(label="Edit", command=self.edit_selected_player)
        self.context_menu.add_command(label="Delete", command=self.delete_selected_player)
        self.tree.bind("<Button-3>", lambda e: (self.tree.selection_set(self.tree.identify_row(e.y)),
                                                self.context_menu.tk_popup(e.x_root, e.y_root)))

    def delete_selected_player(self):
        if hasattr(self, 'tree') and self.tree.selection():
            item = self.tree.selection()[0];
            pid = self.roster_data[item][0]
            if messagebox.askyesno("Delete", "Delete player?", parent=self):
                self.db.delete_player(pid);
                self.tree.delete(item)

    def edit_selected_player(self):
        if hasattr(self, 'tree') and self.tree.selection():
            self.open_edit_window(self.roster_data[self.tree.selection()[0]][0])

    def open_edit_window(self, pid):
        data = self.db.get_player_by_id(pid)
        win = tk.Toplevel(self);
        win.title(f"Edit {data[2]}");
        win.geometry("600x800");
        win.configure(bg="#2d2d2d")
        win.lift();
        win.focus_force()

        if data[26]:
            if HAS_IMG_LIBS and os.path.exists(data[26]):
                try:
                    img = Image.open(data[26]).resize((80, 80), Image.Resampling.LANCZOS)
                    ph = ImageTk.PhotoImage(img)
                    lb = tk.Label(win, image=ph, bg="#2d2d2d");
                    lb.image = ph
                    lb.grid(row=0, column=3, rowspan=2)
                except:
                    pass

        inputs = {}

        def add(lbl, val, r, c=0):
            tk.Label(win, text=lbl, bg="#2d2d2d", fg="white").grid(row=r, column=c, sticky="e", padx=5)
            e = tk.Entry(win, width=12);
            e.insert(0, str(val));
            e.grid(row=r, column=c + 1, padx=5)
            inputs[lbl] = e

        tk.Label(win, text="-- Bio --", bg="#2d2d2d", fg="#00bfff").grid(row=0, columnspan=4)
        add("Name", data[2], 1, 0);
        add("School", data[4], 1, 2)
        add("Height", data[7], 2, 0);
        add("Weight", data[8], 2, 2)
        add("Jersey", data[9], 3, 0);

        tk.Label(win, text="Race:", bg="#2d2d2d", fg="white").grid(row=3, column=2, sticky="e", padx=5)
        race_cb = ttk.Combobox(win,
                               values=["Dark African American", "Light African American", "Medium African American",
                                       "White", "Pacific Asian Islander", "Asian", "Indian", "Spanish"], width=15)
        race_cb.set(data[10])
        race_cb.grid(row=3, column=3, padx=5)

        tk.Label(win, text="App:", bg="#2d2d2d", fg="#ccc").grid(row=4, column=0, sticky="e")
        app_e = tk.Entry(win, width=40);
        app_e.insert(0, data[11]);
        app_e.grid(row=4, column=1, columnspan=3)
        tk.Label(win, text="Equip:", bg="#2d2d2d", fg="#ccc").grid(row=5, column=0, sticky="e")
        eq_e = tk.Entry(win, width=40);
        eq_e.insert(0, data[12]);
        eq_e.grid(row=5, column=1, columnspan=3)

        tk.Label(win, text="-- Attributes --", bg="#2d2d2d", fg="#00bfff").grid(row=6, columnspan=4, pady=5)
        add("Speed", data[17], 7, 0);
        add("Accel", data[18], 7, 2)
        add("Agility", data[19], 8, 0);
        add("Strength", data[20], 8, 2)
        add("Stamina", data[21], 9, 0);
        add("Awareness", data[22], 9, 2)
        add("Injury", data[23], 10, 0)

        skills = json.loads(data[24])
        s_inputs = {}
        r = 11
        for k, v in skills.items():
            tk.Label(win, text=k, bg="#2d2d2d", fg="#888").grid(row=r, column=0, sticky="e")
            e = tk.Entry(win, width=5);
            e.insert(0, str(v));
            e.grid(row=r, column=1, sticky="w")
            s_inputs[k] = e;
            r += 1

        def save():
            try:
                upd_s = {k: int(v.get()) for k, v in s_inputs.items()}
                avg = sum(upd_s.values()) / len(upd_s)
                ovr = int((int(inputs['Speed'].get()) + int(inputs['Awareness'].get()) + avg) / 3)
                upd = {
                    'name': inputs['Name'].get(), 'school': inputs['School'].get(),
                    'height': inputs['Height'].get(), 'weight': int(inputs['Weight'].get()),
                    'jersey_num': int(inputs['Jersey'].get()), 'race': race_cb.get(),
                    'app_notes': app_e.get(), 'equip_notes': eq_e.get(),
                    'ovr': ovr,
                    'speed': int(inputs['Speed'].get()), 'accel': int(inputs['Accel'].get()),
                    'agi': int(inputs['Agility'].get()), 'str': int(inputs['Strength'].get()),
                    'stam': int(inputs['Stamina'].get()), 'awr': int(inputs['Awareness'].get()),
                    'inj': int(inputs['Injury'].get()), 'skills': upd_s,
                    'logo': data[26]
                }
                self.db.update_player(pid, upd)
                messagebox.showinfo("Success", "Updated!", parent=win);
                win.destroy();
                self.show_roster_screen()
            except:
                messagebox.showerror("Error", "Check stats", parent=win)

        tk.Button(win, text="Save Changes", command=save, bg="#28a745", fg="white").grid(row=r + 1, columnspan=4,
                                                                                         pady=15)

    def clear_container(self):
        for w in self.container.winfo_children(): w.destroy()


if __name__ == "__main__":
    app = MaddenScoutApp()
    app.mainloop()