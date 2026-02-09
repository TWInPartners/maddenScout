import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog # Added simpledialog
import sqlite3
import random
import json
import csv
import os
import threading
import io
import re
import shutil
import uuid
import traceback

# --- NEW IMPORTS FOR LOGOS ---
try:
    import requests
    from PIL import Image, ImageTk, ImageDraw

    HAS_IMG_LIBS = True
except ImportError:
    HAS_IMG_LIBS = False
    print("WARNING: 'requests' or 'pillow' library not found. Logos/Images will be disabled.")
    print("Run: pip install requests pillow")

# --- 0. Global Data Mappings

# Maps CSV abbreviations to Internal Database/Engine Names
CSV_MAP = {
    # Physicals
    'spd': 'speed', 'acc': 'acceleration', 'agi': 'agility',
    'str': 'strength', 'stm': 'stamina', 'sta': 'stamina',
    'inj': 'injury', 'awr': 'awareness',

    # Passing
    'thp': 'Throw Power', 'sac': 'Short Acc', 'mac': 'Med Acc', 'dac': 'Deep Acc',
    'run': 'Throw on Run', 'pac': 'Play Action', 'tup': 'Throw Under Pressure', 'bsk': 'Break Sack',

    # Ball Carrier
    'car': 'Carrying', 'bcv': 'BC Vision', 'elu': 'Elusiveness',
    'btk': 'Break Tackle', 'trk': 'Trucking', 'sfa': 'Stiff Arm',
    'jkm': 'Juke Move', 'spm': 'Spin Move', 'ret': 'Kick Return',

    # Receiving
    'cth': 'Catching', 'cit': 'Catch in Traffic', 'spc': 'Spec Catch',
    'rls': 'Release', 'jmp': 'Jumping',
    'srr': 'Short Route', 'mrr': 'Med Route', 'drr': 'Deep Route', 'rte': 'Route Running',

    # Blocking
    'rbk': 'Run Block', 'rbp': 'Run Block Power', 'rbf': 'Run Block Finesse',
    'pbk': 'Pass Block', 'pbp': 'Pass Block Power', 'pbf': 'Pass Block Finesse',
    'ibl': 'Impact Block', 'lbk': 'Lead Block',

    # Defense
    'tak': 'Tackling', 'pow': 'Hit Power', 'pmv': 'Power Move', 'fmv': 'Finesse Move',
    'bsh': 'Block Shedding', 'pur': 'Pursuit', 'prc': 'Play Rec',
    'mcv': 'Man Coverage', 'zcv': 'Zone Coverage', 'prs': 'Press',
    'tgh': 'Toughness',

    # Kicking
    'kpw': 'Kick Power', 'kac': 'Kick Accuracy'
}

SCHOOL_MAP = {
    "osu": "Ohio State", "mich": "Michigan", "bama": "Alabama", "ala": "Alabama",
    "fsu": "Florida State", "usc": "USC", "lsu": "LSU", "unc": "North Carolina",
    "psu": "Penn State", "msu": "Michigan State", "okla": "Oklahoma", "ou": "Oklahoma",
    "tex": "Texas", "ut": "Texas", "a&m": "Texas A&M", "nd": "Notre Dame",
    "uga": "Georgia", "wash": "Washington", "ore": "Oregon", "mia": "Miami",
    "fl": "Florida", "fla": "Florida", "tenn": "Tennessee", "uk": "Kentucky",
    "aub": "Auburn", "clem": "Clemson", "vt": "Virginia Tech", "uva": "Virginia",
    "nc state": "North Carolina State", "az": "Arizona", "asu": "Arizona State",
    "miss st": "Mississippi State", "ole miss": "Ole Miss", "smu": "SMU", "tcu": "TCU"
}


def normalize_school(raw_name):
    if not raw_name: return "N/A"
    clean = raw_name.lower().strip().replace(".", "").replace("_", " ")
    return SCHOOL_MAP.get(clean, raw_name.title())


# --- 1. LOGIC ENGINE (Moved Up for Import Usage) ---
class RookieEngine:
    def __init__(self):
        self.pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action',
                   'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move'],
            'HB': ['Carrying', 'BC Vision', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Stiff Arm', 'Trucking', 'Catching', 'Kick Return', 'Catch in Traffic', 'Jumping',
                   'Short Route', 'Med Route', 'Deep Route', 'Pass Block', 'Release'],
            'WR': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Short Route', 'Med Route', 'Deep Route',
                   'Kick Return', 'Carrying', 'Release', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Break Tackle', 'Jumping', 'BC Vision'],
            'TE': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Run Block', 'Run Block Power',
                   'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Short Route',
                   'Med Route', 'Deep Route', 'Release', 'BC Vision', 'Lead Block', 'Break Tackle', 'Trucking',
                   'Stiff Arm', 'Impact Blocking', 'Change of Direction'],
            'OT': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                   'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'G': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'C': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'DT': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'DE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'LE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'RE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'OLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                    'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec',
                    'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'WILL': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                     'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MIKE': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec',
                     'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'SAM': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                    'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'CB': ['Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Change of Direction',
                   'Spec Catch', 'Catch in Traffic', 'Carrying', 'Jumping', 'Hit Power', 'Tackling', 'Pursuit'],
            'S': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                  'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'FS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                   'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'SS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                   'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'K': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                  'Throw Power'],
            'P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                  'Throw Power'],
            'K/P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                    'Throw Power']
        }

    def calculate_age(self, class_input):
        clean = class_input.upper().replace("(", "").replace(")", "").replace("-", "")
        base = 21
        if "FR" in clean:
            base = 19
        elif "SO" in clean:
            base = 20
        elif "JR" in clean:
            base = 21
        elif "SR" in clean:
            base = 22
        elif "GRAD" in clean:
            base = 23
        return base + 1 if "RS" in clean else base

    def determine_draft_outcome(self, proj_round):
        roll = random.random()
        if "1st" in proj_round or "2nd" in proj_round:
            if roll < 0.15:
                return "BUST", 0.70  # Busts get crushed (-30%)
            elif roll < 0.90:
                return "Standard", 0.90
            else:
                return "GENERATIONAL", 1.02  # Rare players keep their college stats
        elif "UDFA" in proj_round or "7th" in proj_round:
            if roll < 0.70:
                return "Standard", 0.80
            elif roll < 0.95:
                return "SLEEPER", 1.05
            else:
                return "GEM", 1.15
        else:
            if roll < 0.10:
                return "BUST", 0.65
            elif roll < 0.80:
                return "Standard", 0.85
            else:
                return "SLEEPER", 1.00

    def generate_dev_trait(self, outcome):
        if outcome == "GENERATIONAL": return "X-Factor"
        if outcome == "GEM": return "Superstar"
        if outcome == "SLEEPER": return random.choice(["Star", "Star", "Superstar"])
        if outcome == "BUST": return "Normal"
        return random.choices(['Normal', 'Star', 'Superstar'], weights=[70, 25, 5])[0]

    def convert_attribute(self, raw_val, outcome_tag, is_athletic=False, age=22, is_elite_college=False):
        """
        TUNED LOGIC:
        - Athletics: Base 0.93 multiplier. (99 -> 92). Even elites drop.
        - Skills: Base 0.78 multiplier. (99 -> 77). Huge drop for rookies.
        - Age: Adds +1.5% per year over 20.
        - Elite: Adds +3% (Athletic) or +5% (Skills).
        - Max Cap: Hard cap at 96 unless Generational.
        """
        try:
            val = int(raw_val)
        except:
            val = 70

        if is_athletic:
            penalty = 0.93
            if is_elite_college: penalty += 0.03
        else:
            penalty = 0.78
            if is_elite_college: penalty += 0.05
            # Age bonus for skills only (Athleticism doesn't get better with age for rookies)
            age_bonus = (age - 20) * 0.015
            penalty += age_bonus

        # Draft Story Multiplier
        if outcome_tag == "BUST":
            penalty -= 0.10
        elif outcome_tag == "GENERATIONAL":
            penalty += 0.08
        elif outcome_tag == "GEM":
            penalty += 0.05
        elif outcome_tag == "SLEEPER":
            penalty += 0.03

        nfl_val = val * penalty
        nfl_val += random.randint(-2, 2)  # Variance

        # HARD CAP: No rookie should be 99 unless Generational
        hard_cap = 97 if outcome_tag == "GENERATIONAL" else 95

        return max(50, min(int(nfl_val), hard_cap))

    def calculate_ovr_from_stats(self, speed, awr, skills, dev_trait):
        avg_skill = sum(skills.values()) / len(skills) if skills else 70

        # OVR Formula: Weighted
        base_calc = (speed * 0.25) + (awr * 0.30) + (avg_skill * 0.45)

        # Shift down
        adjusted_ovr = base_calc * 0.90

        # Dev Trait Caps
        limit = 74
        if "Star" in dev_trait: limit = 76
        if "Superstar" in dev_trait: limit = 78
        if "X-Factor" in dev_trait: limit = 80

        final_ovr = min(int(adjusted_ovr), limit)
        return max(50, final_ovr)

    def convert_stats(self, raw, existing_dev=None):
        tag, luck_mod = self.determine_draft_outcome(raw['proj_round'])

        # Elite Check: Avg Raw Stats > 97
        raw_skill_vals = [int(v) for v in raw['skills'].values()] if raw['skills'] else [70]
        is_elite = (sum(raw_skill_vals) / len(raw_skill_vals)) >= 96

        pos = raw['pos']
        try:
            p_weight = int(raw['weight'])
        except:
            p_weight = 220
        age = self.calculate_age(raw['class'])

        if pos in ['HB', 'C', 'G', 'OT', 'DT', 'REDG', 'LEDG', 'WILL', 'MIKE', 'SAM']:
            p_weight += random.randint(5, 15)

        if existing_dev:
            final_dev = existing_dev
        else:
            final_dev = self.generate_dev_trait(tag)

        # --- CONVERT STATS ---
        final_spd = self.convert_attribute(raw.get('speed', 70), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)
        final_acc = self.convert_attribute(raw.get('accel', 70), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)
        final_agi = self.convert_attribute(raw.get('agi', 70), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)
        final_str = self.convert_attribute(raw.get('str', 70), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)
        final_jmp = self.convert_attribute(raw.get('jmp', 70), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)
        final_stm = self.convert_attribute(raw.get('stam', 80), tag, is_athletic=True, age=age,
                                           is_elite_college=is_elite)

        # Awareness gets double penalty
        raw_awr = int(raw.get('awr', 60))
        final_awr = self.convert_attribute(raw_awr, tag, is_athletic=False, age=age, is_elite_college=is_elite)
        final_awr = int(final_awr * 0.90)

        final_inj = int(raw.get('inj', 85))

        skill_dict = {}
        for k, v in raw['skills'].items():
            new_val = self.convert_attribute(v, tag, is_athletic=False, age=age, is_elite_college=is_elite)
            skill_dict[k] = new_val

        final_ovr = self.calculate_ovr_from_stats(final_spd, final_awr, skill_dict, final_dev)

        madden = {
            'draft_year': raw['draft_year'],
            'name': raw['name'],
            'pos': raw['pos'],
            'school': raw['school'],
            'class': raw['class'],
            'age': age,
            'height': raw['height'],
            'weight': p_weight,
            'jersey_num': int(raw['jersey']),
            'race': raw['race'],
            'app_notes': raw.get('app_notes', ''),
            'equip_notes': raw['equip'],
            'logo': raw.get('logo', ''),
            'portrait': raw.get('portrait', ''),
            'projected_round': raw['proj_round'],
            'draft_grade_tag': tag,
            'dev_trait': final_dev,
            'speed': final_spd,
            'accel': final_acc,
            'agi': final_agi,
            'str': final_str,
            'stam': final_stm,
            'awr': final_awr,
            'inj': final_inj,
            'ovr': final_ovr,
            'skills': skill_dict,
            # IMPORTANT: Save the Raw Data for future audits!
            'raw_data': raw
        }
        return madden


# --- 2. DATABASE MANAGER ---
class DraftClassDB:
    def __init__(self, db_name="madden_draft_v17.db"):
        self.db_name = db_name
        self.conn = sqlite3.connect(db_name)
        self.cursor = self.conn.cursor()
        self.create_tables()
        self.check_schema_update()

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
                logo_path TEXT,
                portrait_path TEXT, 
                raw_inputs TEXT
            )
        """)
        self.conn.commit()

    def check_schema_update(self):
        try:
            self.cursor.execute("SELECT portrait_path FROM rookies LIMIT 1")
        except sqlite3.OperationalError:
            print("Upgrading Database Schema...")
            self.cursor.execute("ALTER TABLE rookies ADD COLUMN portrait_path TEXT DEFAULT ''")
            self.conn.commit()

    def save_player(self, data):
        skills_str = json.dumps(data['skills'])
        raw_str = json.dumps(data.get('raw_data', {}))
        p_path = data.get('portrait', '')

        self.cursor.execute("""
            INSERT INTO rookies (draft_year, name, position, school, class_year, age, 
                               height, weight, jersey_num, race, appearance_notes, equipment_notes,
                               projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                               speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, logo_path, portrait_path, raw_inputs)
            VALUES (:draft_year, :name, :pos, :school, :class, :age, 
                    :height, :weight, :jersey_num, :race, :app_notes, :equip_notes,
                    :projected_round, :draft_grade_tag, :dev_trait, :ovr, 
                    :speed, :accel, :agi, :str, :stam, :awr, :inj, :skills_json, 0, :logo, :portrait, :raw)
        """, {**data, 'skills_json': skills_str, 'raw': raw_str, 'portrait': p_path})
        self.conn.commit()

    def update_player(self, player_id, data):
        skills_str = json.dumps(data['skills'])
        raw_str = json.dumps(data.get('raw_data', {}))
        p_path = data.get('portrait', '')

        self.cursor.execute("""
            UPDATE rookies SET 
                name = :name, school = :school, height = :height, weight = :weight,
                jersey_num = :jersey_num, race = :race, appearance_notes = :app_notes, equipment_notes = :equip_notes,
                ovr_rating = :ovr, speed = :speed, acceleration = :accel, agility = :agi, 
                strength = :str, stamina = :stam, awareness = :awr, injury = :inj, 
                skills_json = :skills_json, logo_path = :logo, portrait_path = :portrait,
                dev_trait = :dev_trait
            WHERE id = :id
        """, {**data, 'skills_json': skills_str, 'raw': raw_str, 'portrait': p_path, 'id': player_id})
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
                 "Logo", "Portrait", "Raw"])
            writer.writerows(data)

    def import_from_csv(self, filename, forced_year):
        """Robust Importer: Uses User-Defined Year"""
        import traceback

        # --- 1. SETUP ENGINE ---
        try:
            engine = RookieEngine()
        except NameError:
            engine = None

        # --- DEFINITIONS FOR FILTERING ---
        pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action',
                   'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move'],
            'HB': ['Carrying', 'BC Vision', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Stiff Arm', 'Trucking', 'Catching', 'Kick Return', 'Catch in Traffic', 'Jumping',
                   'Short Route', 'Med Route', 'Deep Route', 'Pass Block', 'Release'],
            'WR': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Short Route', 'Med Route', 'Deep Route',
                   'Kick Return', 'Carrying', 'Release', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Break Tackle', 'Jumping', 'BC Vision'],
            'TE': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Run Block', 'Run Block Power',
                   'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Short Route',
                   'Med Route', 'Deep Route', 'Release', 'BC Vision', 'Lead Block', 'Break Tackle', 'Trucking',
                   'Stiff Arm', 'Impact Blocking', 'Change of Direction'],
            'OT': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                   'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'G': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'C': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power',
                  'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'DT': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'DE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'LE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'RE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness',
                   'Play Rec', 'Impact Block'],
            'OLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                    'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec',
                    'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'WILL': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                     'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MIKE': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec',
                     'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'SAM': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power',
                    'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'CB': ['Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Change of Direction',
                   'Spec Catch', 'Catch in Traffic', 'Carrying', 'Jumping', 'Hit Power', 'Tackling', 'Pursuit'],
            'S': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                  'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'FS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                   'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'SS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding',
                   'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'K': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                  'Throw Power'],
            'P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                  'Throw Power'],
            'K/P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run',
                    'Throw Power']
        }

        # 1. Read File
        rows = []
        encodings = ['utf-8-sig', 'utf-8', 'cp1252', 'latin1']
        for enc in encodings:
            try:
                with open(filename, 'r', encoding=enc) as f:
                    rows = list(csv.DictReader(f))
                break
            except UnicodeDecodeError:
                continue

        if not rows: return 0, 0, ["Error: Could not read file content."]

        # 2. Analyze Headers
        headers = list(rows[0].keys())
        header_map = {re.sub(r'[^a-zA-Z0-9]', '', h).lower(): h for h in headers}

        # 3. Check Keys
        name_keys = ['name', 'playername', 'fullname', 'first', 'firstname', 'fname', 'first name']
        pos_keys = ['pos', 'position', 'positionid', 'postion', 'archetype']

        has_name = any(re.sub(r'[^a-zA-Z0-9]', '', k).lower() in header_map for k in name_keys)
        has_pos = any(re.sub(r'[^a-zA-Z0-9]', '', k).lower() in header_map for k in pos_keys)

        if not has_name or not has_pos:
            return 0, 0, [f"Missing Columns. Found: {headers}"]

        # 4. Helpers
        def get_val(row_dict, candidates, default=""):
            for k in candidates:
                clean_k = re.sub(r'[^a-zA-Z0-9]', '', k).lower()
                if clean_k in header_map:
                    real_key = header_map[clean_k]
                    val = row_dict.get(real_key)
                    if val: return str(val).strip()
            return default

        def get_int(keys, d=0):
            try:
                v = get_val(row, keys)
                if not v: return d
                clean_v = re.sub(r"[^0-9.]", "", v)
                if not clean_v: return d
                return int(float(clean_v))
            except:
                return d

        self.cursor.execute("SELECT draft_year, name, position, school FROM rookies")
        existing = set()
        for r in self.cursor.fetchall():
            existing.add((int(r[0]), str(r[1]).lower(), str(r[2]).lower(), str(r[3]).lower()))

        new_data = []
        count = 0
        skipped = 0
        errors = []

        # Convert forced_year to int safely
        try:
            target_year_int = int(forced_year)
        except:
            target_year_int = 2026

        for i, row in enumerate(rows):
            try:
                # Name Logic
                p_name = get_val(row, ['name', 'playername', 'fullname'])
                if not p_name:
                    f = get_val(row, ['first', 'firstname', 'first name'])
                    l = get_val(row, ['last', 'lastname', 'last name'])
                    if f or l: p_name = f"{f} {l}".strip()

                # Skip Summary/Invalid Rows
                if "player count" in p_name.lower() or "total" in p_name.lower(): continue
                if len(p_name) < 2 or p_name.isdigit(): continue

                p_pos = get_val(row, ['pos', 'position', 'postion', 'archetype']).upper()

                if not p_name and not p_pos: continue
                if not p_pos:
                    errors.append(f"Row {i + 1}: Missing Position for player '{p_name}'")
                    continue

                # Cleanup Pos
                if " " in p_pos: p_pos = p_pos.split(" ")[0]
                if "-" in p_pos: p_pos = p_pos.split("-")[0]

                lookup_pos = p_pos
                if lookup_pos in ['RILB', 'LILB']: lookup_pos = 'MLB'
                if lookup_pos in ['ROLB', 'LOLB']: lookup_pos = 'OLB'
                if lookup_pos in ['LE', 'RE']: lookup_pos = 'DE'

                # --- USE FORCED YEAR ---
                d_year = target_year_int

                raw_school = get_val(row, ['school', 'college', 'team', 'university'], "N/A")
                p_school = normalize_school(raw_school)

                if (d_year, p_name.lower(), p_pos.lower(), p_school.lower()) in existing:
                    skipped += 1;
                    continue

                raw_race = get_val(row, ['race', 'skin', 'face/race'], "Medium African American").upper()
                if "BLK" in raw_race or "BLACK" in raw_race:
                    final_race = random.choice(
                        ["Dark African American", "Medium African American", "Light African American"])
                elif "WHT" in raw_race or "WHITE" in raw_race:
                    final_race = "White"
                elif "API" in raw_race:
                    final_race = "Pacific Asian Islander"
                elif "MEX" in raw_race:
                    final_race = "Spanish"
                elif "MUL" in raw_race:
                    final_race = "Light African American"
                else:
                    final_race = "Medium African American"

                extracted_skills = {}
                allowed_stats = pos_config.get(lookup_pos, [])
                for abbr, full_name in CSV_MAP.items():
                    if full_name in allowed_stats:
                        val = get_val(row, [abbr, full_name])
                        if val:
                            try:
                                clean_val = re.sub(r"[^0-9.]", "", val)
                                if clean_val: extracted_skills[full_name] = int(float(clean_val))
                            except:
                                continue

                skills_json = json.dumps(extracted_skills)

                p_round = get_val(row, ['round', 'projected', 'proj round'], "UDFA")
                draft_tag = "Standard"
                final_dev = "Normal"

                if engine:
                    draft_tag, _ = engine.determine_draft_outcome(p_round)
                    final_dev = engine.generate_dev_trait(draft_tag)

                entry = (
                    d_year, p_name, p_pos, p_school,
                    get_val(row, ['class', 'year'], "FR"),
                    get_int(['age'], 21),
                    get_val(row, ['ht', 'height'], "6'0"),
                    get_int(['wt', 'weight'], 200),
                    get_int(['jsy', 'jersey', 'num', 'jersey number', 'jerseynumber'], 0),
                    final_race,
                    get_val(row, ['app', 'appearance'], ""),
                    get_val(row, ['equip', 'equipment'], ""),
                    p_round, draft_tag, final_dev,
                    get_int(['ovr', 'overall'], 70),
                    get_int(['spd', 'speed'], 80),
                    get_int(['acc', 'accel', 'acceleration'], 80),
                    get_int(['agi', 'agility'], 80),
                    get_int(['str', 'strength'], 70),
                    get_int(['stm', 'stamina', 'sta'], 80),
                    get_int(['awr', 'awareness'], 60),
                    get_int(['inj', 'injury'], 85),
                    skills_json, 0,
                    get_val(row, ['logo', 'logo_path'], ""),
                    "", "{}"
                )
                new_data.append(entry)
                count += 1
            except Exception as e:
                detailed_error = traceback.format_exc()
                errors.append(f"Row {i} Error: {str(e)}\nTrace: {detailed_error}")

        if new_data:
            self.cursor.executemany("""
                        INSERT INTO rookies (draft_year, name, position, school, class_year, age, 
                                           height, weight, jersey_num, race, appearance_notes, equipment_notes,
                                           projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                                           speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, logo_path, portrait_path, raw_inputs)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, new_data)
            self.conn.commit()

        return count, skipped, errors

    def close(self):
        self.conn.close()


# --- 3. LOGO MANAGER ---
class LogoManager:
    def __init__(self):
        self.cache_dir = "logos"
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
        self.school_domains = SCHOOL_MAP.copy()

    def get_local_path(self, school_name):
        safe_name = "".join(c for c in school_name if c.isalnum()).rstrip()
        return os.path.join(self.cache_dir, f"{safe_name}.png")

    def create_placeholder(self, school_name, path):
        if not HAS_IMG_LIBS: return
        try:
            img = Image.new('RGB', (100, 100), color=(50, 50, 50))
            d = ImageDraw.Draw(img)
            img.save(path)
        except:
            pass

    def fetch_logo(self, school_name, callback=None):
        if not HAS_IMG_LIBS: return

        def run():
            local_path = self.get_local_path(school_name)
            if os.path.exists(local_path):
                if callback: callback(local_path)
                return

            clean_name = school_name.lower().strip()
            domain = clean_name.replace(" ", "") + ".edu"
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


class ScrollableFrame(tk.Frame):
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)
        self.canvas = tk.Canvas(self, bg="#1e1e1e", highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_window = tk.Frame(self.canvas, bg="#1e1e1e")
        self.scrollable_window.bind("<Configure>",
                                    lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.window_id = self.canvas.create_window((0, 0), window=self.scrollable_window, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_canvas_configure(self, event):
        self.canvas.itemconfig(self.window_id, width=event.width)

    def _on_mousewheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


# --- 4. UI ---
class MaddenScoutApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Madden Scout - Initializing...")
        self.geometry("1400x850")
        self.configure(bg="#1e1e1e")
        self.update()

        self.engine = RookieEngine()
        self.logo_mgr = LogoManager()

        self.portrait_dir = "player_portraits"
        if not os.path.exists(self.portrait_dir):
            os.makedirs(self.portrait_dir)

        self.current_screen_name = "setup"
        self.draft_year_var = tk.StringVar(value="2026")
        self.pos_var = tk.StringVar(value="QB")
        self.scout_data = {}
        self.target_db_path = "madden_draft_v17.db"

        session_resumed = self.handle_startup()

        try:
            self.db = DraftClassDB(self.target_db_path)
        except sqlite3.DatabaseError:
            import time
            bad_filename = f"{self.target_db_path}.corrupted_{int(time.time())}"
            if os.path.exists(self.target_db_path):
                try:
                    os.rename(self.target_db_path, bad_filename)
                except OSError:
                    os.remove(self.target_db_path)
            messagebox.showwarning("Database Repaired",
                                   f"Database corrupted. Archived as: {bad_filename}\nFresh DB created.")
            self.db = DraftClassDB(self.target_db_path)
            session_resumed = False

        self.title(f"Madden Scout - {os.path.basename(self.target_db_path)}")
        self.create_toolbar()
        self.main_scroll_wrapper = ScrollableFrame(self, bg="#1e1e1e")
        self.main_scroll_wrapper.pack(fill="both", expand=True, padx=5, pady=5)
        self.container = self.main_scroll_wrapper.scrollable_window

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
            if data.get('auto_resume', False) and last_db and os.path.exists(last_db):
                self.target_db_path = last_db;
                self.draft_year_var.set(data.get('last_year', '2026'))
                self.current_screen_name = data.get('last_screen', 'setup');
                return True
            if last_db and os.path.exists(last_db):
                msg = f"Found previously used database:\n{os.path.basename(last_db)}\n\nLoad this file?"
                if messagebox.askyesno("Load Database", msg, parent=self):
                    self.target_db_path = last_db;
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
        if messagebox.askyesno("Save Session", "Save progress for next time?", parent=self):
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
        edit_menu.add_separator()
        edit_menu.add_command(label="Recalculate All Overalls (Max 80)", command=self.recalculate_database)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        self.config(menu=menubar)

    def open_database(self):
        f = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db")])
        if f:
            self.db.close();
            self.db = DraftClassDB(f)
            self.target_db_path = f;
            self.save_config(auto_resume=False)
            self.title(f"Madden 26 Scout - {os.path.basename(f)}")
            self.show_roster_screen()

    def export_csv(self):
        yr = self.draft_year_var.get()
        f = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"DraftClass_{yr}.csv",
                                         filetypes=[("CSV", "*.csv")])
        if f: self.db.export_to_csv(yr, f); messagebox.showinfo("Export", "Success!")

    def import_csv(self):
        # 1. Ask for Year FIRST
        target_year = simpledialog.askstring("Input", "Which Draft Class Year is this for?", parent=self,
                                             initialvalue=self.draft_year_var.get())

        if not target_year: return  # User cancelled

        # 2. Select File
        f = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if f:
            if messagebox.askyesno("Import", f"Import players into the {target_year} Class?", parent=self):
                try:
                    # 3. Pass target_year to the DB function
                    c, s, errs = self.db.import_from_csv(f, target_year)

                    msg = f"Imported {c} players into {target_year}.\nSkipped {s} duplicates."

                    # 4. Auto-switch view to that year
                    self.draft_year_var.set(target_year)
                    msg += f"\n\nSwitched view to Class {target_year}"

                    if errs: msg += f"\n\nErrors encountered: \n{errs[0]}"
                    messagebox.showinfo("Import Results", msg, parent=self)

                    self.show_roster_screen()
                except Exception as e:
                    messagebox.showerror("Error", str(e), parent=self)

    def recalculate_database(self):
        if not messagebox.askyesno("Recalculate All?",
                                   "Update ALL players to new Max 80 OVR scale?\nIndividual stats remain same."): return
        year = self.draft_year_var.get();
        players = self.db.get_class(year);
        count = 0
        for p in players:
            try:
                skills = json.loads(p[24])
            except:
                skills = {}
            new_ovr = self.engine.calculate_ovr_from_stats(p[17], p[22], skills, p[15])
            self.db.cursor.execute("UPDATE rookies SET ovr_rating = ? WHERE id = ?", (new_ovr, p[0]))
            count += 1
        self.db.conn.commit()
        messagebox.showinfo("Success", f"Updated {count} players.");
        if self.current_screen_name == "roster": self.show_roster_screen()

    # --- UI SCREENS ---
    def show_setup_screen(self):
        self.current_screen_name = "setup"
        self.clear_container()
        self.current_logo_path = ""
        self.current_portrait_path = ""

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

        def upload_portrait():
            f = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg;*.jpeg;*.webp")])
            if f:
                try:
                    ext = os.path.splitext(f)[1]
                    unique_name = f"{uuid.uuid4()}{ext}"
                    local_path = os.path.join(self.portrait_dir, unique_name)
                    shutil.copy(f, local_path)
                    self.current_portrait_path = local_path
                    img = Image.open(local_path)
                    img.thumbnail((120, 120))
                    photo = ImageTk.PhotoImage(img)
                    self.portrait_preview.config(image=photo, text="");
                    self.portrait_preview.image = photo
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to upload: {e}")

        tk.Label(self.container, text="Madden Scout", font=("Impact", 20), bg="#1e1e1e", fg="white").pack(pady=5)
        f = tk.Frame(self.container, bg="#1e1e1e");
        f.pack()
        tk.Label(f, text="Draft Year:", bg="#1e1e1e", fg="#ccc").grid(row=0, column=0)
        tk.Entry(f, textvariable=self.draft_year_var, width=8).grid(row=0, column=1, padx=5)

        grp = tk.LabelFrame(self.container, text=" Player Bio ", bg="#1e1e1e", fg="#4cd137", font=("Arial", 10, "bold"))
        grp.pack(fill="x", pady=10, padx=20)

        input_subframe = tk.Frame(grp, bg="#1e1e1e");
        input_subframe.pack(side="left", fill="both", expand=True)
        img_subframe = tk.Frame(grp, bg="#1e1e1e");
        img_subframe.pack(side="right", padx=10, pady=10)

        tk.Label(img_subframe, text="School Logo", bg="#1e1e1e", fg="#888", font=("Arial", 8)).pack()
        self.logo_label = tk.Label(img_subframe, bg="#222", width=12, height=6);
        self.logo_label.pack(pady=5)
        tk.Label(img_subframe, text="Player Photo", bg="#1e1e1e", fg="#888", font=("Arial", 8)).pack(pady=(10, 0))
        self.portrait_preview = tk.Label(img_subframe, text="No Image", bg="#222", fg="#555", width=12, height=6)
        self.portrait_preview.pack(pady=5)
        tk.Button(img_subframe, text="Upload Photo", command=upload_portrait, bg="#333", fg="white",
                  font=("Arial", 8)).pack()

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

    def show_stats_screen(self):
        if not self.name_entry.get(): return messagebox.showerror("Error", "Name required")
        self.scout_data = {
            'draft_year': self.draft_year_var.get(), 'name': self.name_entry.get(),
            'school': self.school_entry.get(), 'pos': self.pos_var.get(), 'class': self.class_var.get(),
            'height': self.height_entry.get() or "6'0", 'weight': self.weight_entry.get() or "200",
            'jersey': self.jersey_entry.get() or "0", 'race': self.race_var.get(),
            'proj_round': self.round_var.get(), 'is_long_hair': self.chk_hair.get(),
            'is_locs': self.chk_locs.get(), 'is_beard': self.chk_beard.get(),
            'equip': self.equip_entry.get(), 'logo': self.current_logo_path,
            'portrait': self.current_portrait_path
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
            raw['skills'] = {k: v.get() for k, v in self.skill_entries.items()}
            final = self.engine.convert_stats(raw)
            self.db.save_player(final)
            messagebox.showinfo("Success",
                                f"Drafted {final['name']}\nOVR: {final['ovr']}\nOutcome: {final['draft_grade_tag']}")
            self.show_setup_screen()
        except ValueError:
            messagebox.showerror("Error", "Check numeric fields.")

    def show_creation_mode(self):
        self.current_screen_name = "creation"
        year = self.draft_year_var.get()

        # --- DEEP AUDIT: RE-PROCESS FROM RAW DATA ---
        audit_players = self.db.get_class(year)
        updates_count = 0

        for p in audit_players:
            # p: 0:id, ..., 24:skills_json, ..., 28:raw_inputs
            pid = p[0]

            # Check for raw input data to regenerate strict stats
            if len(p) > 28 and p[28] and p[28] != "{}":
                try:
                    raw_data = json.loads(p[28])
                    # Re-run the engine conversion (Apply new math)
                    # Use existing dev trait if you want to preserve it, or regenerate:
                    new_madden_data = self.engine.convert_stats(raw_data, existing_dev=p[15])

                    # Update DB with NEW strict stats
                    self.db.update_player(pid, new_madden_data)
                    updates_count += 1
                except:
                    pass  # Skip if raw data is corrupted
            else:
                # Fallback for manually created players (just fix OVR/Age)
                try:
                    skills = json.loads(p[24])
                except:
                    skills = {}
                correct_ovr = self.engine.calculate_ovr_from_stats(p[17], p[22], skills, p[15])
                correct_age = self.engine.calculate_age(p[5])
                if p[16] != correct_ovr or p[6] != correct_age:
                    self.db.cursor.execute("UPDATE rookies SET ovr_rating = ?, age = ? WHERE id = ?",
                                           (correct_ovr, correct_age, pid))
                    updates_count += 1

        if updates_count > 0:
            self.db.conn.commit()
            print(f"Deep Audit: Updated {updates_count} players with strict attribute logic.")
        # ------------------------------------------------------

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

        tk.Label(left_frame, text=f"Draft Class {year}", font=("Arial", 14, "bold"), bg="#2d2d2d", fg="#00bfff").pack(
            pady=5)
        tk.Label(left_frame, text="Click Headers to Sort", bg="#2d2d2d", fg="#FFD700", font=("Arial", 9, "bold")).pack(
            pady=2)

        # Sorting Function
        def treeview_sort_column(tv, col, reverse):
            l = [(tv.set(k, col), k) for k in tv.get_children('')]

            def get_sort_key(val):
                try:
                    return (0, float(val))
                except ValueError:
                    return (1, str(val).lower())

            l.sort(key=lambda t: get_sort_key(t[0]), reverse=reverse)
            for index, (val, k) in enumerate(l):
                tv.move(k, '', index)
            tv.heading(col, command=lambda: treeview_sort_column(tv, col, not reverse))

        cols = ("Status", "Rank", "Name", "Pos", "Round", "OVR")
        tree = ttk.Treeview(left_frame, columns=cols, show="headings", selectmode="browse")
        widths = [30, 40, 140, 50, 80, 40]
        for c, w in zip(cols, widths):
            tree.column(c, width=w, anchor="center" if c != "Name" else "w")
            tree.heading(c, text=c, command=lambda _c=c: treeview_sort_column(tree, _c, False))

        scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)

        tree.tag_configure("top5", foreground="#b8860b", font=("Arial", 10, "bold"))
        tree.tag_configure("done", foreground="#555", font=("Arial", 10, "overstrike"))
        tree.tag_configure("todo", foreground="black")

        # --- RIGHT PANE ---
        right_frame = tk.Frame(paned, bg="#1e1e1e")
        paned.add(right_frame)
        header_frm = tk.Frame(right_frame, bg="#1e1e1e")
        header_frm.pack(fill="x", padx=20, pady=10)
        self.det_logo_lbl = tk.Label(header_frm, bg="#1e1e1e");
        self.det_logo_lbl.pack(side="right")
        self.det_name_lbl = tk.Label(header_frm, text="Select a Player", font=("Impact", 28), bg="#1e1e1e", fg="white");
        self.det_name_lbl.pack(side="left", fill="x")

        details_wrapper = ScrollableFrame(right_frame, bg="#1e1e1e")
        details_wrapper.pack(fill="both", expand=True, padx=5)
        details_container = details_wrapper.scrollable_window

        def display_player_details(data):
            for widget in details_container.winfo_children(): widget.destroy()
            portrait_path = data[27] if len(data) > 27 else ""
            if portrait_path and os.path.exists(portrait_path):
                try:
                    img = Image.open(portrait_path).resize((150, 200))
                    ph = ImageTk.PhotoImage(img)
                    port_lbl = tk.Label(details_container, image=ph, bg="#1e1e1e");
                    port_lbl.image = ph
                    port_lbl.pack(side="right", anchor="n", padx=20, pady=10)
                except:
                    pass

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

            mk_field(bio_frame, "Position:", data[3], 0, 0);
            mk_field(bio_frame, "Jersey #:", data[9], 0, 2);
            mk_field(bio_frame, "Age:", data[6], 0, 4)
            mk_field(bio_frame, "Height:", data[7], 1, 0);
            mk_field(bio_frame, "Weight:", data[8], 1, 2);
            mk_field(bio_frame, "Dev Trait:", data[15], 1, 4)
            mk_field(bio_frame, "School:", data[4], 2, 0);
            mk_field(bio_frame, "Skin/Race:", data[10], 2, 2);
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
            base_stats = {"Speed": data[17], "Acceleration": data[18], "Agility": data[19], "Strength": data[20],
                          "Stamina": data[21], "Awareness": data[22], "Injury": data[23]}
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
            s_row = r_row + 2;
            s_col = 0
            for k, v in skills.items():
                lbl = tk.Label(rat_frame, text=f"{k}: {v}", bg="#1e1e1e", fg="white", font=("Arial", 11), borderwidth=1,
                               relief="flat", padx=5, pady=2)
                lbl.grid(row=s_row, column=s_col, sticky="w", padx=5, pady=2)
                s_col += 1
                if s_col > 3: s_col = 0; s_row += 1

            self.det_name_lbl.config(text=f"{data[2]} ({data[16]} OVR)")
            if data[26] and os.path.exists(data[26]):
                try:
                    img = Image.open(data[26]).resize((100, 100), Image.Resampling.LANCZOS)
                    ph = ImageTk.PhotoImage(img);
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
            item_id = sel[0];
            db_id = self.checklist_data[item_id]["id"]
            player_data = self.db.get_player_by_id(db_id)
            if player_data: display_player_details(player_data)

        def toggle_status(event):
            region = tree.identify("region", event.x, event.y)
            if region != "cell" or tree.identify_column(event.x) != "#1": return
            item = tree.selection()[0];
            data = self.checklist_data[item]
            new_status = self.db.toggle_created_status(data["id"], data["created"])
            self.checklist_data[item]["created"] = new_status
            is_done = new_status == 1;
            icon = "☑" if is_done else "☐"
            try:
                rank_int = int(tree.set(item, "Rank"))
            except:
                rank_int = 999
            tag = "done" if is_done else ("top5" if rank_int <= 5 else "todo")
            tree.item(item, values=(icon, *tree.item(item, "values")[1:]), tags=(tag,))
            on_select(None)

        def load_list():
            for i in tree.get_children(): tree.delete(i)
            players = self.db.get_class(year)
            if not players: return
            for i, r in enumerate(players):
                is_done = r[25] == 1;
                rank = i + 1;
                icon = "☑" if is_done else "☐"
                tag = "done" if is_done else ("top5" if rank <= 5 else "todo")
                iid = tree.insert("", "end", values=(icon, rank, r[2], r[3], r[13], r[16]), tags=(tag,))
                self.checklist_data[iid] = {"id": r[0], "created": r[25]}
            if tree.get_children(): tree.selection_set(tree.get_children()[0]); on_select(None)

        tree.bind("<<TreeviewSelect>>", on_select);
        tree.bind("<ButtonRelease-1>", toggle_status);
        load_list()

    def show_dashboard_screen(self):
        self.current_screen_name = "dashboard";
        self.clear_container()
        year = self.draft_year_var.get();
        stats = self.db.get_dashboard_stats(year)
        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Dashboard", font=("Impact", 20), bg="#1e1e1e", fg="#ffcc00").pack(side="left",
                                                                                                    padx=10)
        tk.Button(h, text="Back", command=self.show_setup_screen).pack(side="right", padx=10)

        c = tk.Frame(self.container, bg="#1e1e1e");
        c.pack(fill="x", pady=20)
        for t, v, cl in [("Prospects", stats['total'], "#007acc"), ("Avg OVR", stats['avg_ovr'], "#28a745")]:
            f = tk.Frame(c, bg=cl, padx=5, pady=5);
            f.pack(side="left", expand=True, fill="both", padx=10)
            tk.Label(f, text=t, bg=cl, fg="white").pack();
            tk.Label(f, text=str(v), bg=cl, fg="white", font=("Arial", 24)).pack()

    def show_roster_screen(self):
        self.current_screen_name = "roster";
        self.clear_container()
        year = self.draft_year_var.get()
        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Draft Board", font=("Arial", 16), bg="#1e1e1e", fg="white").pack(side="left", padx=10)
        tk.Button(h, text="Back", command=self.show_setup_screen).pack(side="right", padx=10)

        cols = ("Name", "Pos", "Ht", "Wt", "Round", "Tag", "OVR")
        self.tree = ttk.Treeview(self.container, columns=cols, show="headings", height=15)
        for c in cols: self.tree.heading(c, text=c); self.tree.column(c, width=70 if c != "Name" else 140)
        self.tree.pack(fill="both", expand=True)

        self.roster_data = {}
        for r in self.db.get_class(year):
            iid = self.tree.insert("", "end", values=(r[2], r[3], r[7], r[8], r[13], r[14], r[16]))
            self.roster_data[iid] = r

        self.tree.bind("<Double-1>", lambda e: self.edit_selected_player())
        menu = tk.Menu(self, tearoff=0);
        menu.add_command(label="Edit", command=self.edit_selected_player);
        menu.add_command(label="Delete", command=self.delete_selected_player)
        self.tree.bind("<Button-3>", lambda e: (self.tree.selection_set(self.tree.identify_row(e.y)),
                                                menu.tk_popup(e.x_root, e.y_root)))

    def delete_selected_player(self):
        if hasattr(self, 'tree') and self.tree.selection():
            item = self.tree.selection()[0];
            pid = self.roster_data[item][0]
            if messagebox.askyesno("Delete", "Delete player?"): self.db.delete_player(pid); self.tree.delete(item)

    def edit_selected_player(self):
        if hasattr(self, 'tree') and self.tree.selection(): self.open_edit_window(
            self.roster_data[self.tree.selection()[0]][0])

    def open_edit_window(self, pid):
        data = self.db.get_player_by_id(pid)
        win = tk.Toplevel(self);
        win.title(f"Edit {data[2]}");
        win.geometry("750x600");
        win.configure(bg="#2d2d2d")
        scroll_wrapper = ScrollableFrame(win, bg="#2d2d2d");
        scroll_wrapper.pack(fill="both", expand=True)
        content = scroll_wrapper.scrollable_window;
        content.configure(bg="#2d2d2d")

        img_col = tk.Frame(content, bg="#2d2d2d");
        img_col.grid(row=0, column=4, rowspan=10, padx=20, sticky="n")
        if data[26] and HAS_IMG_LIBS and os.path.exists(data[26]):
            try:
                img = Image.open(data[26]).resize((80, 80));
                ph = ImageTk.PhotoImage(img)
                lb = tk.Label(img_col, image=ph, bg="#2d2d2d");
                lb.image = ph;
                lb.pack(pady=5)
            except:
                pass

        curr_port_path = data[27] if len(data) > 27 else ""
        port_lbl = tk.Label(img_col, text="No Photo", bg="#000", fg="#555", width=20, height=10);
        port_lbl.pack(pady=10)
        if curr_port_path and os.path.exists(curr_port_path):
            try:
                img = Image.open(curr_port_path).resize((150, 150));
                ph = ImageTk.PhotoImage(img)
                port_lbl.config(image=ph, text="");
                port_lbl.image = ph
            except:
                pass

        new_portrait_var = tk.StringVar(value=curr_port_path)

        def change_pic():
            f = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg")])
            if f:
                try:
                    ext = os.path.splitext(f)[1];
                    unique_name = f"{uuid.uuid4()}{ext}"
                    local_path = os.path.join(self.portrait_dir, unique_name);
                    shutil.copy(f, local_path)
                    new_portrait_var.set(local_path)
                    img = Image.open(local_path).resize((150, 150));
                    ph = ImageTk.PhotoImage(img)
                    port_lbl.config(image=ph, text="");
                    port_lbl.image = ph
                except:
                    pass

        tk.Button(img_col, text="Change Photo", command=change_pic).pack()

        inputs = {}

        def add(lbl, val, r, c=0):
            tk.Label(content, text=lbl, bg="#2d2d2d", fg="white").grid(row=r, column=c, sticky="e", padx=5)
            e = tk.Entry(content, width=12);
            e.insert(0, str(val));
            e.grid(row=r, column=c + 1, padx=5);
            inputs[lbl] = e

        tk.Label(content, text="-- Bio --", bg="#2d2d2d", fg="#00bfff").grid(row=0, columnspan=4)
        add("Name", data[2], 1, 0);
        add("School", data[4], 1, 2);
        add("Height", data[7], 2, 0);
        add("Weight", data[8], 2, 2);
        add("Jersey", data[9], 3, 0)

        tk.Label(content, text="Race:", bg="#2d2d2d", fg="white").grid(row=3, column=2, sticky="e", padx=5)
        race_cb = ttk.Combobox(content,
                               values=["Dark African American", "Light African American", "Medium African American",
                                       "White", "Pacific Asian Islander", "Asian", "Indian", "Spanish"], width=15)
        race_cb.set(data[10]);
        race_cb.grid(row=3, column=3, padx=5)
        tk.Label(content, text="Dev Trait:", bg="#2d2d2d", fg="white").grid(row=3, column=6, sticky="e", padx=5)
        tk.Label(content, text=data[15], font=("Arial", 10, "bold"), bg="#2d2d2d", fg="#FFD700").grid(row=3, column=7,
                                                                                                      sticky="w",
                                                                                                      padx=5)

        tk.Label(content, text="App:", bg="#2d2d2d", fg="#ccc").grid(row=4, column=0, sticky="e")
        app_e = tk.Entry(content, width=40);
        app_e.insert(0, data[11]);
        app_e.grid(row=4, column=1, columnspan=3)
        tk.Label(content, text="Equip:", bg="#2d2d2d", fg="#ccc").grid(row=5, column=0, sticky="e")
        eq_e = tk.Entry(content, width=40);
        eq_e.insert(0, data[12]);
        eq_e.grid(row=5, column=1, columnspan=3)

        tk.Label(content, text="-- Attributes --", bg="#2d2d2d", fg="#00bfff").grid(row=6, columnspan=4, pady=5)
        add("Speed", data[17], 7, 0);
        add("Accel", data[18], 7, 2);
        add("Agility", data[19], 8, 0);
        add("Strength", data[20], 8, 2)
        add("Stamina", data[21], 9, 0);
        add("Awareness", data[22], 9, 2);
        add("Injury", data[23], 10, 0)

        skills = json.loads(data[24]);
        s_inputs = {};
        r = 11
        for k, v in skills.items():
            tk.Label(content, text=k, bg="#2d2d2d", fg="#888").grid(row=r, column=0, sticky="e")
            e = tk.Entry(content, width=5);
            e.insert(0, str(v));
            e.grid(row=r, column=1, sticky="w");
            s_inputs[k] = e;
            r += 1

        def save():
            try:
                upd_s = {k: int(v.get()) for k, v in s_inputs.items()};
                avg = sum(upd_s.values()) / len(upd_s)
                ovr = int((int(inputs['Speed'].get()) + int(inputs['Awareness'].get()) + avg) / 3)
                upd = {'name': inputs['Name'].get(), 'school': inputs['School'].get(), 'height': inputs['Height'].get(),
                       'weight': int(inputs['Weight'].get()), 'jersey_num': int(inputs['Jersey'].get()),
                       'race': race_cb.get(),
                       'app_notes': app_e.get(), 'equip_notes': eq_e.get(), 'ovr': ovr,
                       'speed': int(inputs['Speed'].get()),
                       'accel': int(inputs['Accel'].get()), 'agi': int(inputs['Agility'].get()),
                       'str': int(inputs['Strength'].get()),
                       'stam': int(inputs['Stamina'].get()), 'awr': int(inputs['Awareness'].get()),
                       'inj': int(inputs['Injury'].get()),
                       'skills': upd_s, 'logo': data[26], 'portrait': new_portrait_var.get(), 'dev_trait': data[15]}
                self.db.update_player(pid, upd);
                messagebox.showinfo("Success", "Updated!", parent=win);
                win.destroy();
                self.show_roster_screen()
            except Exception as e:
                messagebox.showerror("Error", f"Check stats: {e}", parent=win)

        tk.Button(content, text="Save Changes", command=save, bg="#28a745", fg="white").grid(row=r + 1, columnspan=4,
                                                                                             pady=15)

        def save_and_recalc():
            try:
                new_raw = {'draft_year': data[1], 'name': inputs['Name'].get(), 'pos': data[3],
                           'school': inputs['School'].get(),
                           'class': data[5], 'height': inputs['Height'].get(), 'weight': int(inputs['Weight'].get()),
                           'jersey': int(inputs['Jersey'].get()), 'race': race_cb.get(), 'equip': eq_e.get(),
                           'logo': data[26],
                           'proj_round': data[13], 'speed': int(inputs['Speed'].get()),
                           'accel': int(inputs['Accel'].get()),
                           'agi': int(inputs['Agility'].get()), 'str': int(inputs['Strength'].get()),
                           'stam': int(inputs['Stamina'].get()),
                           'awr': int(inputs['Awareness'].get()), 'inj': int(inputs['Injury'].get()),
                           'skills': {k: int(v.get()) for k, v in s_inputs.items()},
                           'is_long_hair': "Long Hair" in app_e.get(), 'is_locs': "Locs" in app_e.get(),
                           'is_beard': "Beard" in app_e.get(),
                           'portrait': new_portrait_var.get()}
                final = self.engine.convert_stats(new_raw)
                self.db.update_player(pid, final);
                messagebox.showinfo("Success", f"Recalculated!\nNew Trait: {final['dev_trait']}", parent=win);
                win.destroy();
                self.show_roster_screen()
            except Exception as e:
                messagebox.showerror("Error", f"Check stats: {e}", parent=win)

        tk.Button(content, text="Save & Recalculate", command=save_and_recalc, bg="#28a745", fg="white").grid(row=r + 2,
                                                                                                              columnspan=4,
                                                                                                              pady=5)

    def clear_container(self):
        for w in self.container.winfo_children(): w.destroy()


if __name__ == "__main__":
    app = MaddenScoutApp()
    app.mainloop()