import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3
import random
import json
import csv
import os
import threading
import re
import shutil
import uuid

# --- NEW IMPORTS FOR LOGOS ---
try:
    import requests
    from PIL import Image, ImageTk, ImageDraw

    HAS_IMG_LIBS = True
except ImportError:
    HAS_IMG_LIBS = False
    print("WARNING: 'requests' or 'pillow' library not found. Logos/Images will be disabled.")
    print("Run: pip install requests pillow")

# --- 0. Global Data Mappings ---
CSV_MAP = {
    'spd': 'speed', 'acc': 'acceleration', 'agi': 'agility', 'str': 'strength', 'stm': 'stamina', 'sta': 'stamina',
    'inj': 'injury', 'awr': 'awareness',
    'thp': 'Throw Power', 'sac': 'Short Acc', 'mac': 'Med Acc', 'dac': 'Deep Acc', 'run': 'Throw on Run',
    'pac': 'Play Action', 'tup': 'Throw Under Pressure', 'bsk': 'Break Sack',
    'car': 'Carrying', 'bcv': 'BC Vision', 'elu': 'Elusiveness', 'btk': 'Break Tackle', 'trk': 'Trucking',
    'sfa': 'Stiff Arm', 'jkm': 'Juke Move', 'spm': 'Spin Move', 'ret': 'Kick Return',
    'cth': 'Catching', 'cit': 'Catch in Traffic', 'spc': 'Spec Catch', 'rls': 'Release', 'jmp': 'Jumping',
    'srr': 'Short Route', 'mrr': 'Med Route', 'drr': 'Deep Route', 'rte': 'Route Running',
    'rbk': 'Run Block', 'rbp': 'Run Block Power', 'rbf': 'Run Block Finesse', 'pbk': 'Pass Block',
    'pbp': 'Pass Block Power', 'pbf': 'Pass Block Finesse', 'ibl': 'Impact Block', 'lbk': 'Lead Block',
    'tak': 'Tackling', 'pow': 'Hit Power', 'pmv': 'Power Move', 'fmv': 'Finesse Move', 'bsh': 'Block Shedding',
    'pur': 'Pursuit', 'prc': 'Play Rec', 'mcv': 'Man Coverage', 'zcv': 'Zone Coverage', 'prs': 'Press',
    'tgh': 'Toughness',
    'kpw': 'Kick Power', 'kac': 'Kick Accuracy'
}

SCHOOL_MAP = {
    "osu": "Ohio State", "mich": "Michigan", "bama": "Alabama", "ala": "Alabama", "fsu": "Florida State", "usc": "USC",
    "lsu": "LSU", "unc": "North Carolina",
    "psu": "Penn State", "msu": "Michigan State", "okla": "Oklahoma", "ou": "Oklahoma", "tex": "Texas", "ut": "Texas",
    "a&m": "Texas A&M", "nd": "Notre Dame",
    "uga": "Georgia", "wash": "Washington", "ore": "Oregon", "mia": "Miami", "fl": "Florida", "fla": "Florida",
    "tenn": "Tennessee", "uk": "Kentucky",
    "aub": "Auburn", "clem": "Clemson", "vt": "Virginia Tech", "uva": "Virginia", "nc state": "North Carolina State",
    "az": "Arizona", "asu": "Arizona State",
    "miss st": "Mississippi State", "ole miss": "Ole Miss", "smu": "SMU", "tcu": "TCU"
}


def normalize_school(raw_name):
    if not raw_name: return "N/A"
    clean = raw_name.lower().strip().replace(".", "").replace("_", " ")
    return SCHOOL_MAP.get(clean, raw_name.title())


# --- 1. LOGIC ENGINE ---
class RookieEngine:
    def __init__(self):
        self.archetypes = {
            'QB': ['Backfield Creator', 'Pure Runner', 'Dual Threat', 'Pocket Passer'],
            'HB': ['Elusive Bruiser', 'North/South Blocker', 'East/West Playmaker', 'Backfield Threat',
                   'North/South Receiver'],
            'WR': ['Speedster', 'Physical Route Runner', 'Elusive Route Runner', 'Gritty Possession',
                   'Contested Specialist', 'Gadget', 'Route Artist'],
            'TE': ['Vertical', 'Gritty Possession', 'Physical Route Runner', 'Possession', 'Pure Blocker'],
            'OL': ['Raw Strength', 'Pass Protector', 'Agile'],
            'EDGE': ['Speed Rusher', 'Edge Setter', 'Power Rusher', 'Physical Freak'],
            'DT': ['Gap Specialist', 'Physical Freak', 'Power Rusher', 'Speed Rusher'],
            'LB': ['Lurker', 'Thumper', 'Signal Caller'],
            'CB': ['Bump and Run', 'Field', 'Zone', 'Boundary'],
            'S': ['Coverage Specialist', 'Box Specialist', 'Hybrid'],
            'K': ['Power', 'Accuracy'],
            'P': ['Power', 'Accuracy']
        }

        self.archetype_weights = {
            'Backfield Creator': {'primary': ['Agility', 'Throw on Run', 'Juke Move', 'Break Sack'],
                                  'secondary': ['Short Acc', 'Spin Move']},
            'Pure Runner': {'primary': ['Speed', 'Acceleration', 'Juke Move', 'Carrying'],
                            'secondary': ['Agility', 'Throw on Run']},
            'Dual Threat': {'primary': ['Speed', 'Throw on Run', 'Short Acc', 'Break Sack'],
                            'secondary': ['Med Acc', 'Agility']},
            'Pocket Passer': {'primary': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc'],
                              'secondary': ['Play Action', 'Awareness']},
            'Elusive Bruiser': {'primary': ['Trucking', 'Juke Move', 'Break Tackle'],
                                'secondary': ['Speed', 'Strength']},
            'North/South Blocker': {'primary': ['Trucking', 'Impact Block', 'Strength'],
                                    'secondary': ['Carrying', 'Stiff Arm']},
            'East/West Playmaker': {'primary': ['Agility', 'Change of Direction', 'Spin Move'],
                                    'secondary': ['Speed', 'Acceleration']},
            'Backfield Threat': {'primary': ['Catching', 'Short Route', 'Agility'],
                                 'secondary': ['Juke Move', 'Speed']},
            'North/South Receiver': {'primary': ['Trucking', 'Catching', 'Stiff Arm'],
                                     'secondary': ['Route Running', 'Strength']},
            'Speedster': {'primary': ['Speed', 'Acceleration', 'Deep Route', 'Agility'],
                          'secondary': ['Carrying', 'BC Vision']},
            'Physical Route Runner': {'primary': ['Short Route', 'Med Route', 'Strength'],
                                      'secondary': ['Catch in Traffic', 'Release']},
            'Elusive Route Runner': {'primary': ['Short Route', 'Med Route', 'Agility', 'Change of Direction'],
                                     'secondary': ['Speed', 'Juke Move']},
            'Gritty Possession': {'primary': ['Catch in Traffic', 'Toughness', 'Sure Hands'],
                                  'secondary': ['Strength', 'Short Route']},
            'Contested Specialist': {'primary': ['Spec Catch', 'Jumping', 'Catch in Traffic', 'Height'],
                                     'secondary': ['Strength', 'Release']},
            'Gadget': {'primary': ['Speed', 'Acceleration', 'Spin Move', 'Juke Move'],
                       'secondary': ['Catching', 'Throw Power']},
            'Route Artist': {'primary': ['Short Route', 'Med Route', 'Deep Route'],
                             'secondary': ['Agility', 'Release']},
            'Vertical': {'primary': ['Speed', 'Deep Route', 'Catching'], 'secondary': ['Jumping', 'Spec Catch']},
            'Pure Blocker': {'primary': ['Run Block', 'Impact Block', 'Strength'],
                             'secondary': ['Pass Block', 'Lead Block']},
            'Possession': {'primary': ['Catching', 'Catch in Traffic'], 'secondary': ['Awareness', 'Short Route']},
            'Raw Strength': {'primary': ['Run Block Power', 'Strength', 'Impact Block'], 'secondary': ['Run Block']},
            'Pass Protector': {'primary': ['Pass Block Power', 'Pass Block Finesse'],
                               'secondary': ['Pass Block', 'Awareness']},
            'Agile': {'primary': ['Run Block Finesse', 'Agility', 'Lead Block'],
                      'secondary': ['Run Block', 'Acceleration']},
            'Speed Rusher': {'primary': ['Speed', 'Acceleration', 'Finesse Move'],
                             'secondary': ['Pursuit', 'Tackling']},
            'Power Rusher': {'primary': ['Strength', 'Power Move', 'Block Shedding'],
                             'secondary': ['Tackling', 'Hit Power']},
            'Physical Freak': {'primary': ['Speed', 'Strength', 'Acceleration', 'Jump'],
                               'secondary': ['Power Move', 'Finesse Move']},
            'Edge Setter': {'primary': ['Block Shedding', 'Strength', 'Tackling'],
                            'secondary': ['Play Rec', 'Hit Power']},
            'Gap Specialist': {'primary': ['Block Shedding', 'Tackling', 'Awareness'],
                               'secondary': ['Strength', 'Pursuit']},
            'Lurker': {'primary': ['Zone Coverage', 'Jumping', 'Catching', 'Agility'],
                       'secondary': ['Tackling', 'Speed']},
            'Thumper': {'primary': ['Hit Power', 'Tackling', 'Strength', 'Block Shedding'],
                        'secondary': ['Pursuit', 'Zone Coverage']},
            'Signal Caller': {'primary': ['Play Rec', 'Awareness', 'Tackling'],
                              'secondary': ['Zone Coverage', 'Pursuit']},
            'Bump and Run': {'primary': ['Press', 'Man Coverage', 'Strength'], 'secondary': ['Speed', 'Agility']},
            'Field': {'primary': ['Zone Coverage', 'Agility', 'Speed'], 'secondary': ['Play Rec', 'Catching']},
            'Zone': {'primary': ['Zone Coverage', 'Play Rec', 'Awareness'], 'secondary': ['Catching', 'Tackling']},
            'Boundary': {'primary': ['Man Coverage', 'Press', 'Tackling'], 'secondary': ['Height', 'Jumping']},
            'Coverage Specialist': {'primary': ['Zone Coverage', 'Man Coverage', 'Speed'],
                                    'secondary': ['Play Rec', 'Catching']},
            'Box Specialist': {'primary': ['Tackling', 'Hit Power', 'Block Shedding'],
                               'secondary': ['Pursuit', 'Strength']},
            'Hybrid': {'primary': ['Zone Coverage', 'Tackling', 'Speed'], 'secondary': ['Man Coverage', 'Hit Power']}
        }

        self.pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action',
                   'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'BC Vision'],
            'HB': ['Carrying', 'BC Vision', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                   'Stiff Arm', 'Trucking', 'Catching', 'Kick Return', 'Catch in Traffic', 'Jumping', 'Short Route',
                   'Med Route', 'Deep Route', 'Pass Block', 'Release'],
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

    def get_pos_archetypes(self, pos):
        if pos in self.archetypes: return self.archetypes[pos]
        if pos in ['OT', 'G', 'C']: return self.archetypes['OL']
        if pos in ['DE', 'LE', 'RE']: return self.archetypes['EDGE']
        if pos in ['DT']: return self.archetypes['DT']
        if pos in ['OLB', 'MLB', 'ROLB', 'LOLB', 'WILL', 'MIKE', 'SAM']: return self.archetypes['LB']
        if pos in ['CB']: return self.archetypes['CB']
        if pos in ['FS', 'SS', 'S']: return self.archetypes['S']
        return ["Balanced"]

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

    def get_round_modifier(self, round_str):
        mapping = {"1st Round": 1.0, "2nd Round": 0.95, "3rd Round": 0.90, "4th Round": 0.85, "5th Round": 0.80,
                   "6th Round": 0.75, "7th Round": 0.70, "UDFA": 0.65}
        return mapping.get(round_str, 0.70)

    def determine_draft_outcome(self, proj_round):
        roll = random.random()
        if "1st" in proj_round or "2nd" in proj_round:
            if roll < 0.15:
                return "BUST", 0.75
            elif roll < 0.90:
                return "Standard", 0.92
            else:
                return "GENERATIONAL", 1.05
        elif "UDFA" in proj_round or "7th" in proj_round:
            if roll < 0.70:
                return "Standard", 0.85
            elif roll < 0.95:
                return "SLEEPER", 1.10
            else:
                return "GEM", 1.20
        else:
            if roll < 0.10:
                return "BUST", 0.70
            elif roll < 0.80:
                return "Standard", 0.90
            else:
                return "SLEEPER", 1.05

    def generate_dev_trait(self, outcome):
        if outcome == "GENERATIONAL": return "X-Factor"
        if outcome == "GEM": return "Superstar"
        if outcome == "SLEEPER": return random.choice(["Star", "Superstar"])
        if outcome == "BUST": return "Normal"
        return random.choices(['Normal', 'Star', 'Superstar'], weights=[70, 25, 5])[0]

    def convert_attribute(self, raw_val, outcome_tag, is_athletic=False, age=22, is_elite_player=False):
        try:
            val = int(raw_val)
        except:
            val = 70

        is_elite_skill = val >= 97

        if is_athletic:
            penalty = 0.96
            if is_elite_player: penalty += 0.02
            if is_elite_skill: penalty += 0.015
        else:
            penalty = 0.85
            if is_elite_player: penalty += 0.05
            if is_elite_skill: penalty += 0.08

            age_bonus = (age - 20) * 0.015
            penalty += age_bonus

        if outcome_tag == "BUST":
            penalty -= 0.10
        elif outcome_tag == "GENERATIONAL":
            penalty += 0.08
        elif outcome_tag == "GEM":
            penalty += 0.05
        elif outcome_tag == "SLEEPER":
            penalty += 0.03

        nfl_val = val * penalty
        nfl_val += random.randint(-2, 2)

        hard_cap = 99 if outcome_tag == "GENERATIONAL" else 96
        return max(60, min(int(nfl_val), hard_cap))

    def calculate_ovr_from_stats(self, speed, awr, skills, dev_trait):
        avg_skill = sum(skills.values()) / len(skills) if skills else 70
        base_calc = (speed * 0.28) + (awr * 0.25) + (avg_skill * 0.47)
        adjusted_ovr = base_calc - 10
        limit = 74
        if "Star" in dev_trait: limit = 76
        if "Superstar" in dev_trait: limit = 78
        if "X-Factor" in dev_trait: limit = 80
        final_ovr = min(int(adjusted_ovr), limit)
        return max(55, final_ovr)

    def convert_stats(self, raw, existing_dev=None):
        tag, luck_mod = self.determine_draft_outcome(raw['proj_round'])
        round_modifier = self.get_round_modifier(raw['proj_round'])

        if 'skills' not in raw or not isinstance(raw['skills'], dict): raw['skills'] = {}
        pos = raw['pos']
        required_stats = self.pos_config.get(pos, [])

        archetype = raw.get('archetype', 'Balanced').strip().title()
        boosts = self.archetype_weights.get(archetype, {'primary': [], 'secondary': []})

        # --- GENERATE MISSING STATS (Archetype-Aware Randomness) ---
        for stat_name in required_stats:
            if stat_name not in raw['skills'] or not raw['skills'][stat_name]:
                # Base is randomized for EVERY missing attribute
                random_base = random.randint(60, 70) + (10 * round_modifier)

                # Apply specific Archetype Boosts using proper math (+= / -=)
                if stat_name in boosts['primary']:
                    random_base += random.randint(12, 18)
                elif stat_name in boosts['secondary']:
                    random_base += random.randint(6, 10)
                else:
                    random_base -= random.randint(0, 3)

                random_base += random.randint(-4, 4)
                raw['skills'][stat_name] = max(60, min(int(random_base), 99))

        college_ovr = int(raw.get('ovr', 70))
        is_elite_player = college_ovr >= 96

        try:
            p_weight = int(raw['weight'])
        except:
            p_weight = 220
        age = self.calculate_age(raw['class'])

        if pos in ['QB', 'HB', 'FB', 'TE', 'C', 'G', 'OT', 'DT', 'DE', 'LE', 'RE', 'OLB', 'MLB']:
            p_weight += random.randint(5, 15)

        if existing_dev:
            final_dev = existing_dev
        else:
            final_dev = self.generate_dev_trait(tag)

        # Safely get jersey number without syntax crash
        try:
            j_num = int(raw.get('jersey', 0))
        except:
            j_num = 0

        final_spd = self.convert_attribute(raw.get('speed', 70), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)
        final_acc = self.convert_attribute(raw.get('accel', 70), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)
        final_agi = self.convert_attribute(raw.get('agi', 70), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)
        final_str = self.convert_attribute(raw.get('str', 70), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)
        final_jmp = self.convert_attribute(raw.get('jmp', 70), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)
        final_stm = self.convert_attribute(raw.get('stam', 80), tag, is_athletic=True, age=age,
                                           is_elite_player=is_elite_player)

        raw_awr = int(raw.get('awr', 60))
        final_awr = self.convert_attribute(raw_awr, tag, is_athletic=False, age=age, is_elite_player=is_elite_player)
        final_awr = int(final_awr * 0.90)
        final_awr = max(55, final_awr)
        final_inj = int(raw.get('inj', 85))

        skill_dict = {}
        for k, v in raw['skills'].items():
            new_val = self.convert_attribute(v, tag, is_athletic=False, age=age, is_elite_player=is_elite_player)
            skill_dict[k] = new_val

        final_ovr = self.calculate_ovr_from_stats(final_spd, final_awr, skill_dict, final_dev)

        madden = {
            'draft_year': raw['draft_year'], 'name': raw['name'], 'pos': raw['pos'], 'school': raw['school'],
            'class': raw['class'], 'age': age, 'height': raw['height'], 'weight': p_weight,
            'jersey_num': j_num,
            'race': raw['race'], 'app_notes': raw.get('app_notes', ''),
            'equip_notes': raw['equip'], 'logo': raw.get('logo', ''), 'portrait': raw.get('portrait', ''),
            'projected_round': raw['proj_round'], 'draft_grade_tag': tag, 'dev_trait': final_dev,
            'speed': final_spd, 'accel': final_acc, 'agi': final_agi, 'str': final_str,
            'stam': final_stm, 'awr': final_awr, 'inj': final_inj, 'ovr': final_ovr, 'skills': skill_dict,
            'archetype': archetype,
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
                id INTEGER PRIMARY KEY AUTOINCREMENT, draft_year INTEGER, name TEXT, position TEXT, school TEXT, class_year TEXT, 
                age INTEGER, height TEXT, weight INTEGER, jersey_num INTEGER, race TEXT, appearance_notes TEXT, equipment_notes TEXT,
                projected_round TEXT, draft_grade_tag TEXT, dev_trait TEXT, ovr_rating INTEGER, speed INTEGER, acceleration INTEGER,
                agility INTEGER, strength INTEGER, stamina INTEGER, awareness INTEGER, injury INTEGER, skills_json TEXT,
                is_created INTEGER DEFAULT 0, logo_path TEXT, portrait_path TEXT, raw_inputs TEXT, archetype TEXT
            )
        """)
        self.conn.commit()

    def check_schema_update(self):
        try:
            self.cursor.execute("SELECT archetype FROM rookies LIMIT 1")
        except sqlite3.OperationalError:
            self.cursor.execute("ALTER TABLE rookies ADD COLUMN archetype TEXT DEFAULT 'Balanced'")
            self.conn.commit()

    def save_player(self, data):
        skills_str = json.dumps(data['skills'])
        raw_str = json.dumps(data.get('raw_data', {}))
        self.cursor.execute("""
            INSERT INTO rookies (draft_year, name, position, school, class_year, age, height, weight, jersey_num, race, 
                               appearance_notes, equipment_notes, projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                               speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, 
                               logo_path, portrait_path, raw_inputs, archetype)
            VALUES (:draft_year, :name, :pos, :school, :class, :age, :height, :weight, :jersey_num, :race, 
                    :app_notes, :equip_notes, :projected_round, :draft_grade_tag, :dev_trait, :ovr, 
                    :speed, :accel, :agi, :str, :stam, :awr, :inj, :skills_json, 0, :logo, :portrait, :raw, :archetype)
        """, {**data, 'skills_json': skills_str, 'raw': raw_str})
        self.conn.commit()

    def update_player(self, player_id, data):
        skills_str = json.dumps(data['skills'])
        raw_str = json.dumps(data.get('raw_data', {}))
        arch = data.get('archetype', 'Balanced')
        self.cursor.execute("""
            UPDATE rookies SET name = :name, school = :school, height = :height, weight = :weight,
                jersey_num = :jersey_num, race = :race, appearance_notes = :app_notes, equipment_notes = :equip_notes,
                ovr_rating = :ovr, speed = :speed, acceleration = :accel, agility = :agi, 
                strength = :str, stamina = :stam, awareness = :awr, injury = :inj, 
                skills_json = :skills_json, logo_path = :logo, portrait_path = :portrait, dev_trait = :dev_trait,
                archetype = :archetype, raw_inputs = :raw
            WHERE id = :id
        """, {**data, 'skills_json': skills_str, 'raw': raw_str, 'id': player_id, 'archetype': arch})
        self.conn.commit()

    def raw_sql_update(self, player_id, col_dict):
        """Allows direct updating of the DB for the Raw Database Editor"""
        query = "UPDATE rookies SET " + ", ".join([f"{k} = :{k}" for k in col_dict.keys()]) + " WHERE id = :id"
        col_dict['id'] = player_id
        self.cursor.execute(query, col_dict)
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
                 "Logo", "Portrait", "Raw", "Archetype"])
            writer.writerows(data)

    def import_from_csv(self, filename, forced_year):
        """
        Improved Importer: Extracts raw data and IMMEDIATELY runs it through
        the RookieEngine so the DB is populated with correctly scaled Madden ratings.
        """
        try:
            engine = RookieEngine()
        except NameError:
            engine = None

        rows = []
        for enc in ['utf-8-sig', 'utf-8', 'cp1252', 'latin1']:
            try:
                with open(filename, 'r', encoding=enc) as f:
                    rows = list(csv.DictReader(f))
                break
            except UnicodeDecodeError:
                continue

        if not rows: return 0, 0, ["Error reading file"], []

        headers = list(rows[0].keys())
        header_map = {re.sub(r'[^a-zA-Z0-9]', '', h).lower(): h for h in headers}

        def get_val(row_dict, candidates):
            for k in candidates:
                clean = re.sub(r'[^a-zA-Z0-9]', '', k).lower()
                if clean in header_map: return str(row_dict.get(header_map[clean])).strip()
            return ""

        def get_int(row_dict, keys, d=0):
            v = get_val(row_dict, keys)
            try:
                return int(float(re.sub(r"[^0-9.]", "", v)))
            except:
                return d

        self.cursor.execute("SELECT draft_year, name, position, school FROM rookies")
        existing = set(
            (int(r[0]), str(r[1]).lower(), str(r[2]).lower(), str(r[3]).lower()) for r in self.cursor.fetchall())

        new_data = []
        count = 0
        skipped = 0
        errors = []

        try:
            target_year = int(forced_year)
        except:
            target_year = 2026

        for i, row in enumerate(rows):
            try:
                # 1. Name Logic
                f_name = get_val(row, ['first', 'firstname', 'first name'])
                l_name = get_val(row, ['last', 'lastname', 'last name'])
                if f_name and l_name:
                    name = f"{f_name} {l_name}".strip()
                else:
                    name = get_val(row, ['name', 'playername', 'fullname', 'player', 'full name'])
                    if not name and f_name: name = f_name

                if not name or "player count" in name.lower() or name.isdigit(): continue

                # 2. Position
                pos = get_val(row, ['pos', 'position', 'postion', 'archetype']).upper().split(" ")[0].split("-")[0]
                if not pos: continue
                lookup = pos
                if lookup in ['RILB', 'LILB']: lookup = 'MLB'
                if lookup in ['ROLB', 'LOLB']: lookup = 'OLB'
                if lookup in ['LE', 'RE']: lookup = 'DE'

                # 3. School & Duplicates
                school = normalize_school(get_val(row, ['school', 'college', 'team']))
                if (target_year, name.lower(), pos.lower(), school.lower()) in existing: skipped += 1; continue

                # 4. Race
                race = get_val(row, ['race', 'skin', 'face/race']).upper()
                if "BLK" in race or "BLACK" in race:
                    final_race = "Dark African American"
                elif "WHT" in race or "WHITE" in race:
                    final_race = "White"
                elif "LBLK" in race:
                    final_race = "Light African American"
                elif "API" in race:
                    final_race = "Asian"
                else:
                    final_race = "Medium African American"

                # 5. Extract Skills
                extracted = {}
                allowed = engine.pos_config.get(lookup, []) if engine else []
                for abr, full in CSV_MAP.items():
                    if full in allowed:
                        v = get_val(row, [abr, full])
                        if v:
                            try:
                                extracted[full] = int(float(re.sub(r"[^0-9.]", "", v)))
                            except:
                                pass

                # 6. Archetype & Round
                raw_arch = get_val(row, ['archetype', 'style', 'playstyle'])
                if not raw_arch or len(raw_arch) < 3:
                    if engine:
                        final_arch = engine.get_pos_archetypes(lookup)[0]
                    else:
                        final_arch = "Balanced"
                else:
                    final_arch = raw_arch.title()

                p_round = get_val(row, ['round', 'projected', 'proj round']) or "UDFA"

                # 7. Package Data for Engine
                raw_dict = {
                    'draft_year': target_year,
                    'name': name,
                    'pos': pos,
                    'school': school,
                    'class': get_val(row, ['class', 'year']) or "FR",
                    'age': get_int(row, ['age'], 21),
                    'height': get_val(row, ['ht', 'height']) or "6'0",
                    'weight': get_int(row, ['wt', 'weight'], 200),
                    'jersey': get_int(row, ['jsy', 'jersey', 'num'], 0),
                    'race': final_race,
                    'equip': "",
                    'proj_round': p_round,
                    'ovr': get_int(row, ['ovr', 'overall', 'rating'], 70),
                    'speed': get_int(row, ['spd', 'speed'], 80),
                    'accel': get_int(row, ['acc', 'accel', 'acceleration'], 80),
                    'agi': get_int(row, ['agi', 'agility'], 80),
                    'str': get_int(row, ['str', 'strength'], 70),
                    'stam': get_int(row, ['stm', 'stamina', 'sta'], 80),
                    'awr': get_int(row, ['awr', 'awareness'], 60),
                    'inj': get_int(row, ['inj', 'injury'], 85),
                    'archetype': final_arch,
                    'skills': extracted
                }

                # 8. PROCESS THROUGH ENGINE IMMEDIATELY
                if engine:
                    final_data = engine.convert_stats(raw_dict)
                else:
                    final_data = raw_dict  # Fallback

                # 9. INSERT ENTRY (Exactly 29 bindings)
                entry = (
                    target_year, final_data['name'], final_data['pos'], final_data['school'],
                    final_data['class'], final_data['age'], final_data['height'], final_data['weight'],
                    final_data.get('jersey_num', 0), final_data['race'], final_data.get('app_notes', ''),
                    final_data.get('equip_notes', ''),
                    final_data.get('projected_round', 'UDFA'), final_data.get('draft_grade_tag', 'Standard'),
                    final_data.get('dev_trait', 'Normal'),
                    final_data['ovr'], final_data['speed'], final_data['accel'], final_data['agi'],
                    final_data['str'], final_data['stam'], final_data['awr'], final_data['inj'],
                    json.dumps(final_data['skills']), 0, "", "", json.dumps(raw_dict), final_data['archetype']
                )
                new_data.append(entry)
                count += 1
            except Exception as e:
                errors.append(f"Row {i}: {e}")

        if new_data:
            self.cursor.executemany("""
                INSERT INTO rookies (draft_year, name, position, school, class_year, age, height, weight, jersey_num, race, 
                                   appearance_notes, equipment_notes, projected_round, draft_grade_tag, dev_trait, ovr_rating, 
                                   speed, acceleration, agility, strength, stamina, awareness, injury, skills_json, is_created, logo_path, portrait_path, raw_inputs, archetype)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, new_data)
            self.conn.commit()
        return count, skipped, errors, []

    def close(self):
        self.conn.close()


# --- 3. LOGO MANAGER ---
class LogoManager:
    def __init__(self):
        self.cache_dir = "logos"
        if not os.path.exists(self.cache_dir): os.makedirs(self.cache_dir)

    def get_local_path(self, school_name):
        safe_name = "".join(c for c in school_name if c.isalnum()).rstrip()
        return os.path.join(self.cache_dir, f"{safe_name}.png")

    def create_placeholder(self, school_name, path):
        if not HAS_IMG_LIBS: return
        try:
            img = Image.new('RGB', (100, 100), color=(50, 50, 50))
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
                else:
                    self.create_placeholder(school_name, local_path)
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
        if not os.path.exists(self.portrait_dir): os.makedirs(self.portrait_dir)

        self.current_screen_name = "setup"
        self.draft_year_var = tk.StringVar(value="2026")
        self.pos_var = tk.StringVar(value="QB")
        self.target_db_path = "madden_draft_v17.db"

        session_resumed = self.handle_startup()

        try:
            self.db = DraftClassDB(self.target_db_path)
        except sqlite3.DatabaseError:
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
                self.target_db_path = last_db
                self.draft_year_var.set(data.get('last_year', '2026'))
                self.current_screen_name = data.get('last_screen', 'setup')
                return True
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
        elif self.current_screen_name == "raw_db":
            self.show_raw_db_screen()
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
        view_menu.add_separator()
        view_menu.add_command(label="Raw Database Editor", command=self.show_raw_db_screen)  # NEW FEATURE
        view_menu.add_command(label="Add New Player", command=self.show_setup_screen)
        menubar.add_cascade(label="View", menu=view_menu)

        self.config(menu=menubar)

    def open_database(self):
        f = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db")])
        if f:
            self.db.close();
            self.db = DraftClassDB(f);
            self.target_db_path = f
            self.save_config(auto_resume=False);
            self.title(f"Madden 26 Scout - {os.path.basename(f)}")
            self.show_roster_screen()

    def export_csv(self):
        yr = self.draft_year_var.get()
        f = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"DraftClass_{yr}.csv",
                                         filetypes=[("CSV", "*.csv")])
        if f: self.db.export_to_csv(yr, f); messagebox.showinfo("Export", "Success!")

    def import_csv(self):
        target_year = simpledialog.askstring("Input", "Which Draft Class Year is this for?", parent=self,
                                             initialvalue=self.draft_year_var.get())
        if not target_year: return
        f = filedialog.askopenfilename(filetypes=[("CSV Files", "*.csv")])
        if f:
            if messagebox.askyesno("Import", f"Import players into the {target_year} Class?", parent=self):
                try:
                    c, s, errs, _ = self.db.import_from_csv(f, target_year)
                    msg = f"Imported {c} players into {target_year}.\nSkipped {s} duplicates."
                    self.draft_year_var.set(target_year)
                    if errs: msg += f"\n\nErrors encountered: \n{errs[0]}"
                    messagebox.showinfo("Import Results", msg, parent=self)
                    self.show_roster_screen()
                except Exception as e:
                    messagebox.showerror("Error", str(e), parent=self)

    # --- NEW: RAW DATABASE EDITOR SCREEN ---
    def show_raw_db_screen(self):
        """Allows direct viewing and editing of the raw database rows."""
        self.current_screen_name = "raw_db"
        for w in self.container.winfo_children(): w.destroy()

        # Header
        h = tk.Frame(self.container, bg="#1e1e1e")
        h.pack(fill="x", pady=10)
        tk.Label(h, text="Raw Database Editor", font=("Impact", 24), bg="#1e1e1e", fg="#ffcc00").pack(side="left",
                                                                                                      padx=20)
        tk.Button(h, text="Back to Setup", command=self.show_setup_screen, bg="#333", fg="white").pack(side="right",
                                                                                                       padx=20)
        tk.Label(self.container, text="Double-click any row to force an update directly to the database.", bg="#1e1e1e",
                 fg="gray").pack(anchor="w", padx=20)

        # Treeview
        tree_frame = tk.Frame(self.container, bg="#1e1e1e")
        tree_frame.pack(fill="both", expand=True, padx=20, pady=10)

        cols = ("ID", "Year", "Name", "Pos", "School", "OVR", "Spd", "Acc", "Agi", "Str", "Stam", "Awr", "Inj",
                "Dev Trait")
        tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=25)

        widths = [40, 60, 150, 50, 150, 50, 50, 50, 50, 50, 50, 50, 50, 100]
        for c, w in zip(cols, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="center" if c != "Name" else "w")

        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Load Data
        self.db.cursor.execute(
            "SELECT id, draft_year, name, position, school, ovr_rating, speed, acceleration, agility, strength, stamina, awareness, injury, dev_trait FROM rookies ORDER BY ovr_rating DESC")
        for r in self.db.cursor.fetchall():
            tree.insert("", "end", values=r)

        tree.bind("<Double-1>", lambda e: self.open_raw_edit_window(tree))

    def open_raw_edit_window(self, tree):
        sel = tree.selection()
        if not sel: return
        row_id = tree.item(sel[0], "values")[0]  # Get DB ID

        data = self.db.get_player_by_id(row_id)
        if not data: return

        win = tk.Toplevel(self)
        win.title(f"RAW DB EDIT: ID {row_id}")
        win.geometry("500x600")
        win.configure(bg="#2d2d2d")

        tk.Label(win, text="Direct Database Override", font=("Arial", 14, "bold"), bg="#2d2d2d", fg="red").pack(pady=10)

        f = tk.Frame(win, bg="#2d2d2d")
        f.pack(pady=10)

        entries = {}
        # Mapping DB tuple indices to labels
        fields = [
            ("Name", 2), ("Position", 3), ("School", 4),
            ("OVR", 16), ("Speed", 17), ("Accel", 18), ("Agility", 19),
            ("Strength", 20), ("Stamina", 21), ("Awareness", 22),
            ("Injury", 23), ("Dev Trait", 15), ("Archetype", 29)
        ]

        for i, (label_text, idx) in enumerate(fields):
            val = data[idx] if idx < len(data) else ""
            tk.Label(f, text=label_text + ":", bg="#2d2d2d", fg="white").grid(row=i, column=0, sticky="e", padx=5,
                                                                              pady=2)
            e = tk.Entry(f, width=20)
            e.insert(0, str(val))
            e.grid(row=i, column=1, padx=5, pady=2)
            entries[label_text] = e

        def force_save():
            # Gather updates
            col_dict = {
                'name': entries['Name'].get(), 'position': entries['Position'].get(),
                'school': entries['School'].get(), 'ovr_rating': int(entries['OVR'].get() or 0),
                'speed': int(entries['Speed'].get() or 0), 'acceleration': int(entries['Accel'].get() or 0),
                'agility': int(entries['Agility'].get() or 0), 'strength': int(entries['Strength'].get() or 0),
                'stamina': int(entries['Stamina'].get() or 0), 'awareness': int(entries['Awareness'].get() or 0),
                'injury': int(entries['Injury'].get() or 0), 'dev_trait': entries['Dev Trait'].get(),
                'archetype': entries['Archetype'].get()
            }
            try:
                self.db.raw_sql_update(row_id, col_dict)
                messagebox.showinfo("Success", "Raw database updated!")
                win.destroy()
                self.show_raw_db_screen()  # Refresh
            except Exception as ex:
                messagebox.showerror("Error", f"Update failed: {ex}")

        tk.Button(win, text="FORCE SAVE TO DATABASE", command=force_save, bg="red", fg="white").pack(pady=20)

    # --- UI SCREENS ---
    def show_setup_screen(self):
        for w in self.container.winfo_children(): w.destroy()
        self.current_logo_path = "";
        self.current_portrait_path = ""
        tk.Label(self.container, text="New Prospect", font=("Impact", 20), bg="#1e1e1e", fg="white").pack(pady=10)

        f = tk.Frame(self.container, bg="#1e1e1e");
        f.pack()
        tk.Label(f, text="Year:", bg="#1e1e1e", fg="#ccc").grid(row=0, column=0)
        tk.Entry(f, textvariable=self.draft_year_var, width=8).grid(row=0, column=1)

        def update_logo(path):
            if HAS_IMG_LIBS and os.path.exists(path):
                img = ImageTk.PhotoImage(Image.open(path).resize((80, 80)))
                self.logo_lbl.config(image=img);
                self.logo_lbl.image = img
                self.current_logo_path = path

        gf = tk.LabelFrame(self.container, text="Bio", bg="#1e1e1e", fg="#4cd137");
        gf.pack(padx=20, pady=10)
        self.logo_lbl = tk.Label(gf, bg="#222", width=10, height=5);
        self.logo_lbl.grid(row=0, column=4, rowspan=2, padx=10)

        tk.Label(gf, text="Name:", bg="#1e1e1e", fg="white").grid(row=0, column=0)
        self.name_e = tk.Entry(gf);
        self.name_e.grid(row=0, column=1)
        tk.Label(gf, text="School:", bg="#1e1e1e", fg="white").grid(row=0, column=2)
        self.school_e = tk.Entry(gf);
        self.school_e.grid(row=0, column=3)
        self.school_e.bind("<FocusOut>", lambda e: self.logo_mgr.fetch_logo(self.school_e.get(), update_logo))

        tk.Label(gf, text="Pos:", bg="#1e1e1e", fg="white").grid(row=1, column=0)
        pos_menu = tk.OptionMenu(gf, self.pos_var, *self.engine.pos_config.keys())
        pos_menu.grid(row=1, column=1)

        tk.Label(gf, text="Archetype:", bg="#1e1e1e", fg="#f0ad4e").grid(row=1, column=2)
        self.arch_var = tk.StringVar()
        self.arch_cb = ttk.Combobox(gf, textvariable=self.arch_var, width=15);
        self.arch_cb.grid(row=1, column=3)

        def update_archetypes(*args):
            opts = self.engine.get_pos_archetypes(self.pos_var.get())
            self.arch_cb['values'] = opts
            if opts: self.arch_cb.set(opts[0])

        self.pos_var.trace_add("write", update_archetypes);
        update_archetypes()

        tk.Label(gf, text="Class:", bg="#1e1e1e", fg="white").grid(row=2, column=0)
        self.cls_var = tk.StringVar(value="JR")
        tk.OptionMenu(gf, self.cls_var, "FR", "SO", "JR", "SR").grid(row=2, column=1)
        tk.Label(gf, text="Height:", bg="#1e1e1e", fg="#ccc").grid(row=2, column=2)
        self.ht_e = tk.Entry(gf, width=8);
        self.ht_e.grid(row=2, column=3)

        tk.Label(gf, text="Weight:", bg="#1e1e1e", fg="#ccc").grid(row=3, column=0)
        self.wt_e = tk.Entry(gf, width=8);
        self.wt_e.grid(row=3, column=1)
        tk.Label(gf, text="Round:", bg="#1e1e1e", fg="#f0ad4e").grid(row=3, column=2)
        self.rd_var = tk.StringVar(value="1st Round")
        tk.OptionMenu(gf, self.rd_var, "1st Round", "2nd Round", "3rd Round", "UDFA").grid(row=3, column=3)

        tk.Button(self.container, text="Next ->", command=self.show_stats_entry, bg="#007acc", fg="white").pack(pady=15)

    def show_stats_entry(self):
        if not self.name_e.get(): return messagebox.showerror("Error", "Name required")
        self.raw_inputs = {
            'draft_year': self.draft_year_var.get(), 'name': self.name_e.get(), 'school': self.school_e.get(),
            'pos': self.pos_var.get(), 'class': self.cls_var.get(), 'height': self.ht_e.get(),
            'weight': self.wt_e.get(), 'proj_round': self.rd_var.get(), 'race': "Unknown",
            'logo': self.current_logo_path, 'portrait': self.current_portrait_path,
            'jersey': '0', 'equip': '', 'archetype': self.arch_var.get()
        }

        for w in self.container.winfo_children(): w.destroy()
        tk.Label(self.container, text=f"Scouting {self.raw_inputs['name']}", font=("Arial", 14), bg="#1e1e1e",
                 fg="white").pack(pady=10)

        sf = tk.Frame(self.container, bg="#1e1e1e");
        sf.pack()
        self.stat_entries = {}

        tk.Label(sf, text="-- Core Physicals --", bg="#1e1e1e", fg="#ccc").grid(row=0, columnspan=4)
        r = 1;
        c = 0
        for s in ['Speed', 'Acceleration', 'Agility', 'Strength', 'Stamina', 'Awareness']:
            tk.Label(sf, text=s, bg="#1e1e1e", fg="white").grid(row=r, column=c, sticky="e")
            e = tk.Entry(sf, width=5);
            e.insert(0, "80");
            e.grid(row=r, column=c + 1)
            self.stat_entries[s] = e
            c += 2
            if c > 2: c = 0; r += 1

        tk.Label(sf, text="-- Position Skills --", bg="#1e1e1e", fg="#00bfff").grid(row=r, columnspan=4, pady=5);
        r += 1
        for s in self.engine.pos_config.get(self.raw_inputs['pos'], []):
            tk.Label(sf, text=s, bg="#1e1e1e", fg="#888").grid(row=r, column=c, sticky="e")
            e = tk.Entry(sf, width=5);
            e.insert(0, "75");
            e.grid(row=r, column=c + 1)
            self.stat_entries[s] = e
            c += 2
            if c > 2: c = 0; r += 1

        tk.Button(self.container, text="Generate", command=self.process_player, bg="#28a745", fg="white").pack(pady=20)

    def process_player(self):
        try:
            raw = self.raw_inputs.copy()
            raw['speed'] = self.stat_entries['Speed'].get()
            raw['accel'] = self.stat_entries['Acceleration'].get()
            raw['agi'] = self.stat_entries['Agility'].get()
            raw['str'] = self.stat_entries['Strength'].get()
            raw['stam'] = self.stat_entries['Stamina'].get()
            raw['awr'] = self.stat_entries['Awareness'].get()
            raw['inj'] = 85
            raw['skills'] = {k: v.get() for k, v in self.stat_entries.items() if
                             k not in ['Speed', 'Acceleration', 'Agility', 'Strength', 'Stamina', 'Awareness']}
            final = self.engine.convert_stats(raw)
            self.db.save_player(final)
            messagebox.showinfo("Success",
                                f"Drafted {final['name']}\nOVR: {final['ovr']}\nOutcome: {final['draft_grade_tag']}")
            self.show_setup_screen()
        except ValueError:
            messagebox.showerror("Error", "Check numeric fields.")

    def show_creation_mode(self):
        self.current_screen_name = "creation"
        for w in self.container.winfo_children(): w.destroy()

        year = self.draft_year_var.get()
        audit_players = self.db.get_class(year)
        updates_count = 0

        # UI Setup for the checklist
        win = tk.Toplevel(self)
        win.title(f"Madden Creation Station - Class {year}")
        win.geometry("1400x800")
        win.configure(bg="#1e1e1e")

        paned = tk.PanedWindow(win, orient=tk.HORIZONTAL, bg="#1e1e1e", sashwidth=4, sashrelief="ridge")
        paned.pack(fill="both", expand=True, padx=5, pady=5)

        left_frame = tk.Frame(paned, bg="#2d2d2d", width=450);
        paned.add(left_frame)
        tk.Label(left_frame, text=f"Draft Class {year}", font=("Arial", 14, "bold"), bg="#2d2d2d", fg="#00bfff").pack(
            pady=5)

        cols = ("Status", "Rank", "Name", "Pos", "Round", "OVR")
        tree = ttk.Treeview(left_frame, columns=cols, show="headings", selectmode="browse")
        widths = [30, 40, 140, 50, 80, 40]
        for c, w in zip(cols, widths):
            tree.column(c, width=w, anchor="center" if c != "Name" else "w")
            tree.heading(c, text=c)

        scrollbar = ttk.Scrollbar(left_frame, orient="vertical", command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        scrollbar.pack(side="right", fill="y", pady=5)

        tree.tag_configure("top5", foreground="#b8860b", font=("Arial", 10, "bold"))
        tree.tag_configure("done", foreground="#555", font=("Arial", 10, "overstrike"))
        tree.tag_configure("todo", foreground="black")

        right_frame = tk.Frame(paned, bg="#1e1e1e");
        paned.add(right_frame)
        header_frm = tk.Frame(right_frame, bg="#1e1e1e");
        header_frm.pack(fill="x", padx=20, pady=10)
        self.det_name_lbl = tk.Label(header_frm, text="Select a Player", font=("Impact", 28), bg="#1e1e1e", fg="white");
        self.det_name_lbl.pack(side="left", fill="x")

        details_wrapper = ScrollableFrame(right_frame, bg="#1e1e1e")
        details_wrapper.pack(fill="both", expand=True, padx=5)
        details_container = details_wrapper.scrollable_window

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

            mk_field(bio_frame, "Position:", data[3], 0, 0);
            mk_field(bio_frame, "Jersey #:", data[9], 0, 2);
            mk_field(bio_frame, "Age:", data[6], 0, 4)
            mk_field(bio_frame, "Height:", data[7], 1, 0);
            mk_field(bio_frame, "Weight:", data[8], 1, 2);
            mk_field(bio_frame, "Dev Trait:", data[15], 1, 4)
            mk_field(bio_frame, "School:", data[4], 2, 0);
            mk_field(bio_frame, "College Yr:", data[5], 2, 4)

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

            skills = json.loads(data[24]) if data[24] else {}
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
            if region != "cell" or tree.identify_column(event.x) != "#1": return
            item = tree.selection()[0]
            data = self.checklist_data[item]
            new_status = self.db.toggle_created_status(data["id"], data["created"])
            self.checklist_data[item]["created"] = new_status
            is_done = new_status == 1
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
                is_done = r[25] == 1
                rank = i + 1
                icon = "☑" if is_done else "☐"
                tag = "done" if is_done else ("top5" if rank <= 5 else "todo")
                iid = tree.insert("", "end", values=(icon, rank, r[2], r[3], r[13], r[16]), tags=(tag,))
                self.checklist_data[iid] = {"id": r[0], "created": r[25]}
            if tree.get_children(): tree.selection_set(tree.get_children()[0]); on_select(None)

        tree.bind("<<TreeviewSelect>>", on_select)
        tree.bind("<ButtonRelease-1>", toggle_status)
        load_list()

    def show_dashboard_screen(self):
        self.current_screen_name = "dashboard"
        self.clear_container()
        year = self.draft_year_var.get()
        stats = self.db.get_dashboard_stats(year)

        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Class Dashboard", font=("Impact", 24), bg="#1e1e1e", fg="#ffcc00").pack(side="left",
                                                                                                          padx=20)

        summary_frame = tk.Frame(self.container, bg="#1e1e1e");
        summary_frame.pack(fill="x", pady=10, padx=20)

        def draw_card(parent, title, value, color):
            f = tk.Frame(parent, bg=color, padx=2, pady=2);
            f.pack(side="left", expand=True, fill="both", padx=10)
            inner = tk.Frame(f, bg="#2d2d2d");
            inner.pack(fill="both", expand=True)
            tk.Label(inner, text=title, bg="#2d2d2d", fg="#ccc", font=("Arial", 10)).pack(pady=(10, 0))
            tk.Label(inner, text=str(value), bg="#2d2d2d", fg="white", font=("Arial", 28, "bold")).pack(pady=(0, 10))

        draw_card(summary_frame, "Total Prospects", stats['total'], "#007acc")
        draw_card(summary_frame, "Average OVR", stats['avg_ovr'], "#28a745")

    def show_roster_screen(self):
        self.current_screen_name = "roster"
        self.clear_container()
        year = self.draft_year_var.get()
        h = tk.Frame(self.container, bg="#1e1e1e");
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Draft Board", font=("Arial", 16), bg="#1e1e1e", fg="white").pack(side="left", padx=10)

        cols = ("Name", "Pos", "Ht", "Wt", "Round", "Tag", "OVR")
        self.tree = ttk.Treeview(self.container, columns=cols, show="headings", height=15)
        for c in cols: self.tree.heading(c, text=c); self.tree.column(c, width=70 if c != "Name" else 140)
        self.tree.pack(fill="both", expand=True)

        self.roster_data = {}
        for r in self.db.get_class(year):
            iid = self.tree.insert("", "end", values=(r[2], r[3], r[7], r[8], r[13], r[14], r[16]))
            self.roster_data[iid] = r

    def clear_container(self):
        for w in self.container.winfo_children(): w.destroy()


if __name__ == "__main__":
    app = MaddenScoutApp()
    app.mainloop()