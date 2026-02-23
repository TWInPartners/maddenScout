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
        # 1. CFB 26 ARCHETYPES
        self.archetypes = {
            'QB': ['Backfield Creator', 'Pure Runner', 'Dual Threat', 'Pocket Passer'],
            'HB': ['Elusive Bruiser', 'North/South Blocker', 'East/West Playmaker', 'Backfield Threat',
                   'North/South Receiver'],
            'WR': ['Speedster', 'Physical Route Runner', 'Elusive Route Runner', 'Gritty Possession', 'Contested Specialist', 'Gadget', 'Route Artist'],
            'TE': ['Vertical', 'Gritty Possession', 'Physical Route Runner', 'Possession', 'Pure Blocker'],
            'OL': ['Raw Strength', 'Pass Protector', 'Agile'],  # OT, G, C (User Defined)
            'EDGE': ['Speed Rusher', 'Edge Setter', 'Power Rusher', 'Physical Freak'],  # DE, OLB
            'DT': ['Gap Specialist', 'Physical Freak', 'Power Rusher', 'Speed Rusher'],
            'LB': ['Lurker', 'Thumper', 'Signal Caller'],  # MLB, WLB, SLB
            'CB': ['Bump and Run', 'Field', 'Zone', 'Boundary'],
            'S': ['Coverage Specialist', 'Box Specialist', 'Hybrid'],  # FS, SS
            'K': ['Power', 'Accuracy'],
            'P': ['Power', 'Accuracy']
        }

        # 2. DYNAMIC ATTRIBUTE WEIGHTS (The "Straddle" Logic)
        self.archetype_weights = {
            # --- QUARTERBACKS ---
            'Backfield Creator': {'primary': ['Agility', 'Throw on Run', 'Juke Move', 'Break Sack'],
                                  'secondary': ['Short Acc', 'Spin Move']},
            'Pure Runner': {'primary': ['Speed', 'Acceleration', 'Juke Move', 'Carrying'],
                            'secondary': ['Agility', 'Throw on Run']},
            'Dual Threat': {'primary': ['Speed', 'Throw on Run', 'Short Acc', 'Break Sack'],
                            'secondary': ['Med Acc', 'Agility']},
            'Pocket Passer': {'primary': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc'],
                              'secondary': ['Play Action', 'Awareness']},

            # --- HALFBACKS ---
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

            # --- RECEIVERS ---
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

            # --- TIGHT ENDS ---
            'Vertical': {'primary': ['Speed', 'Deep Route', 'Catching'], 'secondary': ['Jumping', 'Spec Catch']},
            'Physical Route Runner': {'primary': ['Short Route', 'Med Route', 'Strength'],
                                      'secondary': ['Catch in Traffic', 'Release']},
            'Pure Blocker': {'primary': ['Run Block', 'Impact Block', 'Strength'],
                             'secondary': ['Pass Block', 'Lead Block']},
            'Possession': {'primary': ['Catching', 'Catch in Traffic'], 'secondary': ['Awareness', 'Short Route']},

            # --- OFFENSIVE LINE (User Defined) ---
            'Raw Strength': {'primary': ['Run Block Power', 'Strength', 'Impact Block'], 'secondary': ['Run Block']},
            'Pass Protector': {'primary': ['Pass Block Power', 'Pass Block Finesse'],
                               'secondary': ['Pass Block', 'Awareness']},
            'Agile': {'primary': ['Run Block Finesse', 'Agility', 'Lead Block'],
                      'secondary': ['Run Block', 'Acceleration']},

            # --- DEFENSIVE FRONT (EDGE/DT) ---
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

            # --- LINEBACKERS ---
            'Lurker': {'primary': ['Zone Coverage', 'Jumping', 'Catching', 'Agility'],
                       'secondary': ['Tackling', 'Speed']},
            'Thumper': {'primary': ['Hit Power', 'Tackling', 'Strength', 'Block Shedding'],
                        'secondary': ['Pursuit', 'Zone Coverage']},
            'Signal Caller': {'primary': ['Play Rec', 'Awareness', 'Tackling'],
                              'secondary': ['Zone Coverage', 'Pursuit']},

            # --- CORNERBACKS ---
            'Bump and Run': {'primary': ['Press', 'Man Coverage', 'Strength'], 'secondary': ['Speed', 'Agility']},
            'Field': {'primary': ['Zone Coverage', 'Agility', 'Speed'], 'secondary': ['Play Rec', 'Catching']},
            'Zone': {'primary': ['Zone Coverage', 'Play Rec', 'Awareness'], 'secondary': ['Catching', 'Tackling']},
            'Boundary': {'primary': ['Man Coverage', 'Press', 'Tackling'], 'secondary': ['Height', 'Jumping']},

            # --- SAFETIES ---
            'Coverage Specialist': {'primary': ['Zone Coverage', 'Man Coverage', 'Speed'],
                                    'secondary': ['Play Rec', 'Catching']},
            'Box Specialist': {'primary': ['Tackling', 'Hit Power', 'Block Shedding'],
                               'secondary': ['Pursuit', 'Strength']},
            'Hybrid': {'primary': ['Zone Coverage', 'Tackling', 'Speed'], 'secondary': ['Man Coverage', 'Hit Power']}
        }

        self.pos_config = {
            'QB': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Play Action', 'Throw Under Pressure', 'Carrying', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move', 'BC Vision'],
            'HB': ['Carrying', 'BC Vision', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move', 'Stiff Arm', 'Trucking', 'Catching', 'Kick Return', 'Catch in Traffic', 'Jumping', 'Short Route', 'Med Route', 'Deep Route', 'Pass Block', 'Release'],
            'WR': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Short Route', 'Med Route', 'Deep Route', 'Kick Return', 'Carrying', 'Release', 'Change of Direction', 'Juke Move', 'Spin Move', 'Break Tackle', 'Jumping', 'BC Vision'],
            'TE': ['Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Short Route', 'Med Route', 'Deep Route', 'Release', 'BC Vision', 'Lead Block', 'Break Tackle', 'Trucking', 'Stiff Arm', 'Impact Blocking', 'Change of Direction'],
            'OT': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'G': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'C': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Impact Block', 'Change of Direction', 'Lead Block', 'Toughness'],
            'DT': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec', 'Impact Block'],
            'DE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec', 'Impact Block'],
            'LE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec', 'Impact Block'],
            'RE': ['Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Toughness', 'Play Rec', 'Impact Block'],
            'OLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MLB': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec', 'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'WILL': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'MIKE': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Play Rec', 'Change of Direction', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'SAM': ['Tackling', 'Block Shedding', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Hit Power', 'Change of Direction', 'Press', 'Play Rec', 'Toughness', 'Jumping', 'Power Move', 'Finesse Move'],
            'CB': ['Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Change of Direction', 'Spec Catch', 'Catch in Traffic', 'Carrying', 'Jumping', 'Hit Power', 'Tackling', 'Pursuit'],
            'S': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding', 'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'FS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding', 'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'SS': ['Zone Coverage', 'Man Coverage', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec', 'Block Shedding', 'Jumping', 'Toughness', 'Catching', 'Catch in Traffic', 'Carrying', 'Spec Catch', 'Press'],
            'K': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Power'],
            'P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Power'],
            'K/P': ['Kick Power', 'Kick Accuracy', 'Carrying', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Power']
        }

    def get_pos_archetypes(self, pos):
        """Helper to get CFB 26 archetypes for the UI Combobox."""
        if pos in self.archetypes: return self.archetypes[pos]
        # Positional Groupings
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
        if "FR" in clean: base = 19
        elif "SO" in clean: base = 20
        elif "JR" in clean: base = 21
        elif "SR" in clean: base = 22
        elif "GRAD" in clean: base = 23
        return base + 1 if "RS" in clean else base

    def get_round_modifier(self, round_str):
        mapping = {"1st Round": 1.0, "2nd Round": 0.95, "3rd Round": 0.90, "4th Round": 0.85, "5th Round": 0.80, "6th Round": 0.75, "7th Round": 0.70, "UDFA": 0.65}
        return mapping.get(round_str, 0.70)

    def determine_draft_outcome(self, proj_round):
        roll = random.random()
        if "1st" in proj_round or "2nd" in proj_round:
            if roll < 0.15: return "BUST", 0.75
            elif roll < 0.90: return "Standard", 0.92
            else: return "GENERATIONAL", 1.05
        elif "UDFA" in proj_round or "7th" in proj_round:
            if roll < 0.70: return "Standard", 0.85
            elif roll < 0.95: return "SLEEPER", 1.10
            else: return "GEM", 1.20
        else:
            if roll < 0.10: return "BUST", 0.70
            elif roll < 0.80: return "Standard", 0.90
            else: return "SLEEPER", 1.05

    def generate_dev_trait(self, outcome):
        if outcome == "GENERATIONAL": return "X-Factor"
        if outcome == "GEM": return "Superstar"
        if outcome == "SLEEPER": return random.choice(["Star", "Superstar"])
        if outcome == "BUST": return "Normal"
        return random.choices(['Normal', 'Star', 'Superstar'], weights=[70, 25, 5])[0]

    def convert_attribute(self, raw_val, outcome_tag, is_athletic=False, age=22, is_elite_player=False):
        try: val = int(raw_val)
        except: val = 70

        # --- ELITE SKILL CHECK ---
        # If this specific skill is 96+, don't tax it as harshly
        is_elite_skill = val >= 97

        if is_athletic:
            penalty = 0.96
            if is_elite_player: penalty += 0.02
            if is_elite_skill: penalty += 0.015 # Boost for elite speed/str
        else:
            # Pro Tax Logic: 85% of college rating
            penalty = 0.85
            if is_elite_player: penalty += 0.05
            if is_elite_skill: penalty += 0.08 # Massive boost to save elite skills (0.93 factor)

            age_bonus = (age - 20) * 0.015
            penalty += age_bonus

        if outcome_tag == "BUST": penalty -= 0.12
        elif outcome_tag == "GENERATIONAL": penalty += 0.08
        elif outcome_tag == "GEM": penalty += 0.05
        elif outcome_tag == "SLEEPER": penalty += 0.03

        nfl_val = val * penalty
        nfl_val += random.randint(-2, 2)

        hard_cap = 99 if outcome_tag == "GENERATIONAL" else 96

        # --- TUNED: HARD FLOOR AT 60 ---
        return max(60, min(int(nfl_val), hard_cap))

    def calculate_ovr_from_stats(self, speed, awr, skills, dev_trait):
        avg_skill = sum(skills.values()) / len(skills) if skills else 70
        # Weighted calculation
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

        # --- ARCHETYPE-BASED GENERATION ---
        if 'skills' not in raw or not isinstance(raw['skills'], dict): raw['skills'] = {}
        pos = raw['pos']
        required_stats = self.pos_config.get(pos, [])

        # Use raw archetype directly (No translation!)
        archetype = raw.get('archetype', 'Balanced').strip().title()

        # Get specific boost lists
        # If archetype is not found, defaults to empty lists (no extra boost)
        boosts = self.archetype_weights.get(archetype, {'primary': [], 'secondary': []})

        # Higher base fill for drafted players
        base_fill_value = 70 + (10 * round_modifier)

        # GENERATE ALL MISSING STATS (Archetype-Aware Randomness)
        for stat_name in required_stats:
            #If missing OR empty/zero
            if stat_name not in raw['skills'] or not raw['skills'][stat_name]:

                # Apply Dynamic Boosts
                random_base =random.randint(60, 70) + (10 * round_modifier)
                # Apply Archetype Boosts (The "Realism" layer)
                if stat_name in boosts['primary']:
                    # Primary stats get a huge boost (making them a strength)
                    random_base = random.randint(12, 18)
                elif stat_name in boosts['secondary']:
                    # Secondary stats get moderate boost
                    random_base = random.randint(6, 10)
                else:
                    # Weakness: No boost, maybe slight penalty
                    random_base = random.randint(0, 3)

                # Final Random Variance
                random_base += random.randint(-4, 4)

                # Store (Clamp 60-99)
                raw['skills'][stat_name] = max(60, min(int(random_base), 99))

        # --- ELITE PLAYER CHECK (Based on College OVR) ---
        college_ovr = int(raw.get('ovr', 70))
        is_elite_player = college_ovr >= 96

        try: p_weight = int(raw['weight'])
        except: p_weight = 220
        age = self.calculate_age(raw['class'])

        # Weight adjustment (Fixed: Includes all relevant positions)
        if pos in ['QB', 'HB', 'FB', 'TE', 'C', 'G', 'OT', 'DT', 'DE', 'LE', 'RE', 'OLB', 'MLB']:
            p_weight += random.randint(5, 15)

        if existing_dev: final_dev = existing_dev
        else: final_dev = self.generate_dev_trait(tag)

        # Convert Stats (Pass is_elite_player)
        final_spd = self.convert_attribute(raw.get('speed', 70), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)
        final_acc = self.convert_attribute(raw.get('accel', 70), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)
        final_agi = self.convert_attribute(raw.get('agi', 70), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)
        final_str = self.convert_attribute(raw.get('str', 70), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)
        final_jmp = self.convert_attribute(raw.get('jmp', 70), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)
        final_stm = self.convert_attribute(raw.get('stam', 80), tag, is_athletic=True, age=age, is_elite_player=is_elite_player)

        raw_awr = int(raw.get('awr', 60))
        final_awr = self.convert_attribute(raw_awr, tag, is_athletic=False, age=age, is_elite_player=is_elite_player)
        final_awr = int(final_awr * 0.90)
        final_awr = max(55, final_awr)
        final_inj = int(raw.get('inj', 85))

        skill_dict = {}
        for k, v in raw['skills'].items():
            # Force "Pro Tax" conversion on every skill in the list
            new_val = self.convert_attribute(v, tag, is_athletic=False, age=age, is_elite_player=is_elite_player)
            skill_dict[k] = new_val

        final_ovr = self.calculate_ovr_from_stats(final_spd, final_awr, skill_dict, final_dev)

        madden = {
            'draft_year': raw['draft_year'], 'name': raw['name'], 'pos': raw['pos'], 'school': raw['school'],
            'class': raw['class'], 'age': age, 'height': raw['height'], 'weight': p_weight,
            'jersey_num': int(raw.get['jersey', 0]), 'race': raw['race'], 'app_notes': raw.get('app_notes', ''),
            'equip_notes': raw['equip'], 'logo': raw.get('logo', ''), 'portrait': raw.get('portrait', ''),
            'projected_round': raw['proj_round'], 'draft_grade_tag': tag, 'dev_trait': final_dev,
            'speed': final_spd, 'accel': final_acc, 'agi': final_agi, 'str': final_str,
            'stam': final_stm, 'awr': final_awr, 'inj': final_inj, 'ovr': final_ovr, 'skills': skill_dict,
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
        # Check for archetype column
        try:
            self.cursor.execute("SELECT archetype FROM rookies LIMIT 1")
        except sqlite3.OperationalError:
            print("Adding archetype column to DB...")
            self.cursor.execute("ALTER TABLE rookies ADD COLUMN archetype TEXT DEFAULT 'Balanced'")
            self.conn.commit()

    def save_player(self, data):
        skills_str = json.dumps(data['skills']);
        raw_str = json.dumps(data.get('raw_data', {}))
        p_path = data.get('portrait', '')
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
        skills_str = json.dumps(data['skills']);
        raw_str = json.dumps(data.get('raw_data', {}))
        p_path = data.get('portrait', '')
        # Ensure archetype is present in data, default to 'Balanced' if not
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

    # ... (Keep existing toggle_created_status, get_class, get_player_by_id, delete_player, get_dashboard_stats) ...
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
        row = self.cursor.fetchone();
        total = row[0] if row else 0;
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
        Robust Importer: Uses User-Defined Year

        Imports raw college data.
        Saves College OVR to the main rating slot.
        Conversion to Madden OVR happens later in Creation Mode.
        """
        # --- 1. SETUP ENGINE ---
        try:
            engine = RookieEngine()
        except NameError:
            engine = None

        # Read File
        rows = []
        for enc in ['utf-8-sig', 'utf-8', 'cp1252', 'latin1']:
            try:
                with open(filename, 'r', encoding=enc) as f:
                    rows = list(csv.DictReader(f))
                break
            except UnicodeDecodeError:
                continue

        if not rows: return 0, 0, ["Error reading file"], []

        # Analyze Headers
        headers = list(rows[0].keys());
        header_map = {re.sub(r'[^a-zA-Z0-9]', '', h).lower(): h for h in headers}

        # Helpers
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
                # NAME LOGIC
                name = get_val(row, ['name', 'playername', 'fullname', 'player', 'full name'])
                if not name:
                    f = get_val(row, ['first', 'firstname', 'first name'])
                    l = get_val(row, ['last', 'lastname', 'last name'])
                    if f or l: name = f"{f} {l}".strip()

                if "player count" in name.lower() or "total" in name.lower() or len(
                    name) < 2 or name.isdigit(): continue

                # POSITION
                pos = get_val(row, ['pos', 'position', 'postion', 'archetype']).upper().split(" ")[0].split("-")[0]
                if not pos: errors.append(f"Row {i}: Missing Position"); continue

                lookup = pos
                if lookup in ['RILB', 'LILB']: lookup = 'MLB'
                if lookup in ['ROLB', 'LOLB']: lookup = 'OLB'
                if lookup in ['LE', 'RE']: lookup = 'DE'

                # SCHOOL & RACE
                school = normalize_school(get_val(row, ['school', 'college', 'team']))
                if (target_year, name.lower(), pos.lower(), school.lower()) in existing: skipped += 1; continue

                race = get_val(row, ['race', 'skin', 'face/race']).upper()
                if "BLK" in race:
                    final_race = "Dark African American"
                elif "LBLK" in race:
                    final_race ="Light African American"
                elif "MUL" in race:
                    final_race ="Medium African American"
                elif "MEX" in race:
                    final_race = "Spanish"
                elif "WHT" in race:
                    final_race = "White"
                elif "API" in race:
                    final_race = "Asian"
                else:
                    final_race = "Medium African American"

                # EXTRACT SKILLS JSON
                extracted = {}
                allowed = engine.pos_config.get(lookup, [])
                for abr, full in CSV_MAP.items():
                    if full in allowed:
                        v = get_val(row, [abr, full])
                        if v:
                            try:
                                extracted[full] = int(float(re.sub(r"[^0-9.]", "", v)))
                            except:
                                pass

                # ARCHETYPE & ROUND
                raw_arch = get_val(row, ['archetype', 'style', 'playstyle'])
                if not raw_arch or len(raw_arch) < 3:
                   if engine:
                        valid_archs = engine.get_pos_archetypes(lookup)
                        final_arch = valid_archs[0]
                   else: final_arch = "Balanced"
                else: final_arch = raw_arch.title()
                # --------------------------------

                p_round = get_val(row, ['round', 'projected', 'proj round']) or "UDFA"
                tag, _ = engine.determine_draft_outcome(p_round) if engine else ("Standard", 1.0)
                dev = engine.generate_dev_trait(tag) if engine else "Normal"

                # CAPTURE ATTRIBUTES(Raw from CSV)
                raw_college_ovr = get_int(row, ['ovr', 'overall', 'rating'], 70)
                p_spd = get_int(row, ['spd', 'speed'], 80)
                p_acc = get_int(row, ['acc', 'accel', 'acceleration'], 80)
                p_agi = get_int(row, ['agi', 'agility'], 80)
                p_str = get_int(row, ['str', 'strength'], 70)
                p_stm = get_int(row, ['stm', 'stamina', 'sta'], 80)
                p_awr = get_int(row, ['awr', 'awareness'], 60)
                p_inj = get_int(row, ['inj', 'injury'], 85)

                # Inject archetype into raw data for engine
                raw_dict = extracted.copy()
                raw_dict['archetype'] = final_arch
                raw_dict['proj_round'] = p_round
                raw_dict['pos'] = pos
                raw_dict['ovr'] = get_int(row, ['ovr', 'overall'])

                # INSERT ENTRY (Fixed bindings: 29 items)
                # IMPORTANT: We save raw_college_ovr into the main OVR slot.
                # Creation Mode will detect this later and convert it.
                entry = (
                    target_year, name, pos, school, get_val(row, ['class', 'year']) or "FR",
                    get_int(row, ['age'], 21), get_val(row, ['ht', 'height']) or "6'0",
                    get_int(row, ['wt', 'weight'], 200),
                    get_int(row, ['jsy', 'jersey', 'num'], 0), final_race, "", "",
                    p_round, tag, dev,
                    raw_college_ovr,
                    p_spd, p_acc, p_agi, p_str, p_stm, p_awr, p_inj,  # <-- Added: 7 Physical Stats
                    json.dumps(extracted), 0, "", "", json.dumps(raw_dict), final_arch
                )
                new_data.append(entry); count += 1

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
                    c, s, errs, _ = self.db.import_from_csv(f, target_year)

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
                # Open and convert to RGBA to ensure transparency is handled
                img = Image.open(path).convert("RGBA")

                # Calculate aspect ratio to prevent squishing
                img.thumbnail((120, 120), Image.Resampling.LANCZOS)

                photo = ImageTk.PhotoImage(img)
                self.logo_lbl.config(image=photo, width=120, height=120);
                self.logo_lbl.image = photo
                self.current_logo_path = path

        def upload_pic():
            f = filedialog.askopenfilename(filetypes=[("Images", "*.png;*.jpg")])
            if f:
                path = os.path.join(self.portrait_dir, f"{uuid.uuid4()}{os.path.splitext(f)[1]}")
                shutil.copy(f, path);
                self.current_portrait_path = path
                img = ImageTk.PhotoImage(Image.open(path).resize((100, 100)));
                self.port_lbl.config(image=img, text="");
                self.port_lbl.image = img

        gf = tk.LabelFrame(self.container, text="Bio", bg="#1e1e1e", fg="#4cd137");
        gf.pack(padx=20, pady=10)
        self.logo_lbl = tk.Label(gf, bg="#222", width=10, height=5);
        self.logo_lbl.grid(row=0, column=4, rowspan=3, padx=15, sticky="nsew")
        self.port_lbl = tk.Label(gf, text="No Img", bg="#222", fg="#555", width=10, height=5);
        self.port_lbl.grid(row=2, column=4, rowspan=2, padx=10)
        tk.Button(gf, text="Upload", command=upload_pic, bg="#333", fg="white").grid(row=4, column=4)

        tk.Label(gf, text="Name:", bg="#1e1e1e", fg="white").grid(row=0, column=0);
        self.name_e = tk.Entry(gf);
        self.name_e.grid(row=0, column=1)
        tk.Label(gf, text="School:", bg="#1e1e1e", fg="white").grid(row=0, column=2);
        self.school_e = tk.Entry(gf);
        self.school_e.grid(row=0, column=3)
        self.school_e.bind("<FocusOut>", lambda e: self.logo_mgr.fetch_logo(self.school_e.get(), update_logo))

        # Position & Archetype Logic
        tk.Label(gf, text="Pos:", bg="#1e1e1e", fg="white").grid(row=1, column=0)
        pos_menu = tk.OptionMenu(gf, self.pos_var, *self.engine.pos_config.keys())
        pos_menu.grid(row=1, column=1)

        tk.Label(gf, text="Jersey #:", bg="#1e1e1e", fg="white").grid(row=2, column=0)
        self.jersey_var = tk.Entry(gf, width=8)
        self.jersey_var.grid(row=2, column=1)

        tk.Label(gf, text="Archetype:", bg="#1e1e1e", fg="#f0ad4e").grid(row=1, column=2)
        self.arch_var = tk.StringVar()
        self.arch_cb = ttk.Combobox(gf, textvariable=self.arch_var, width=15)
        self.arch_cb.grid(row=1, column=3)

        def update_archetypes(*args):
            opts = self.engine.get_pos_archetypes(self.pos_var.get())
            self.arch_cb['values'] = opts
            if opts: self.arch_cb.set(opts[0])

        self.pos_var.trace_add("write", update_archetypes)
        update_archetypes()  # Init

        tk.Label(gf, text="Class:", bg="#1e1e1e", fg="white").grid(row=2, column=2);
        self.cls_var = tk.StringVar(value="JR");
        tk.OptionMenu(gf, self.cls_var, "SO(RS)", "JR", "JR(RS)", "SR", "SR(RS)").grid(row=2, column=3)
        tk.Label(gf, text="College OVR:", bg="#1e1e1e", fg="#4cd137").grid(row=2, column=4)
        self.college_ovr_e = tk.Entry(gf, width=8)
        self.college_ovr_e.insert(0, "75")
        self.college_ovr_e.grid(row=2, column=5)
        tk.Label(gf, text="Height:", bg="#1e1e1e", fg="#ccc").grid(row=3, column=2);
        self.ht_e = tk.Entry(gf, width=8);
        self.ht_e.grid(row=3, column=3)

        tk.Label(gf, text="Weight:", bg="#1e1e1e", fg="#ccc").grid(row=3, column=0);
        self.wt_e = tk.Entry(gf, width=8);
        self.wt_e.grid(row=3, column=1)
        tk.Label(gf, text="Round:", bg="#1e1e1e", fg="#f0ad4e").grid(row=4, column=2);
        self.rd_var = tk.StringVar(value="1st Round");
        tk.OptionMenu(gf, self.rd_var, "1st Round", "2nd Round", "3rd Round", "UDFA").grid(row=4, column=3)

        tk.Label(gf, text="Race:", bg="#1e1e1e", fg="#ccc").grid(row=4, column=0);
        self.race_var = tk.StringVar(value="Dark African American");
        tk.OptionMenu(gf, self.race_var, "Dark African American", "Medium African American", "Light African American", "White", "Asian", "Spanish").grid(row=4,
                                                                                                          column=1)

        tk.Button(self.container, text="Next ->", command=self.show_stats_entry, bg="#007acc", fg="white").pack(pady=15)

    def show_stats_entry(self):
        if not self.name_e.get(): return messagebox.showerror("Error", "Name required")
        self.raw_inputs = {
            'draft_year': self.draft_year_var.get(), 'name': self.name_e.get(), 'school': self.school_e.get(),
            'pos': self.pos_var.get(), 'class': self.cls_var.get(), 'ovr': self.college_ovr_e.get(), 'height': self.ht_e.get(),
            'weight': self.wt_e.get(),
            'proj_round': self.rd_var.get(), 'race': self.race_var.get(), 'logo': self.current_logo_path,
            'portrait': self.current_portrait_path,
            'jersey': self.jersey_var.get(), 'equip': '', 'archetype': self.arch_var.get()
        }

        for w in self.container.winfo_children(): w.destroy()
        tk.Label(self.container, text=f"Scouting {self.raw_inputs['name']}", font=("Arial", 14), bg="#1e1e1e",
                 fg="white").pack(pady=10)

        sf = tk.Frame(self.container, bg="#1e1e1e");
        sf.pack()
        self.stat_entries = {}
        # Core
        tk.Label(sf, text="-- Core Physicals --", bg="#1e1e1e", fg="#ccc").grid(row=0, columnspan=4)
        r = 1;
        c = 0
        for s in ['Speed', 'Acceleration', 'Agility', 'Strength', 'Stamina', 'Awareness']:
            tk.Label(sf, text=s, bg="#1e1e1e", fg="white").grid(row=r, column=c, sticky="e")
            e = tk.Entry(sf, width=5);
            e.insert(0, "80");
            e.grid(row=r, column=c + 1);
            self.stat_entries[s] = e
            c += 2;
            if c > 2: c = 0; r += 1

        # Positional
        tk.Label(sf, text="-- Position Skills --", bg="#1e1e1e", fg="#00bfff").grid(row=r, columnspan=4, pady=5);
        r += 1
        for s in self.engine.pos_config.get(self.raw_inputs['pos'], []):
            tk.Label(sf, text=s, bg="#1e1e1e", fg="#888").grid(row=r, column=c, sticky="e")
            e = tk.Entry(sf, width=5);
            e.insert(0, "75");
            e.grid(row=r, column=c + 1);
            self.stat_entries[s] = e
            c += 2;
            if c > 2: c = 0; r += 1

        tk.Button(self.container, text="Generate", command=self.process_player, bg="#28a745", fg="white").pack(pady=20)
        return None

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

        tk.Label(sf, text="-- CFB Ratings --", bg="#1e1e1e", fg="#569cd6").pack(pady=10)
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
        tk.Button(b, text="Generate Prospect", command=self.process_player(), bg="#28a745", fg="white").pack(side="left")

    def process_player(self):
        try:
            # 1. Use the correct dictionary name (stat_entries)
            # and match the keys used in show_stats_entry
            raw = self.raw_inputs.copy()
            raw['speed'] = self.stat_entries['Speed'].get()
            raw['accel'] = self.stat_entries['Acceleration'].get()
            raw['agi'] = self.stat_entries['Agility'].get()
            raw['str'] = self.stat_entries['Strength'].get()
            raw['stam'] = self.stat_entries['Stamina'].get()
            raw['awr'] = self.stat_entries['Awareness'].get()

            # 2. Safety check for 'Injury' if it wasn't explicitly in the UI loop
            raw['inj'] = self.stat_entries.get('Injury', tk.Entry()).get() or "85"

            # 3. Correctly map the skills from the entry fields
            # This filters out the core physicals to only include position skills
            core_physicals = ['Speed', 'Acceleration', 'Agility', 'Strength', 'Stamina', 'Awareness', 'Injury']
            raw['skills'] = {k: v.get() for k, v in self.stat_entries.items() if k not in core_physicals}

            # 4. Run the conversion engine
            final = self.engine.convert_stats(raw)

            # 5. Save to database
            self.db.save_player(final)

            messagebox.showinfo("Success",
                                f"Drafted {final['name']}\nOVR: {final['ovr']}\nOutcome: {final['draft_grade_tag']}")

            # 6. Return to setup for the next player
            self.show_setup_screen()
        except ValueError:
            messagebox.showerror("Error", f"Failed to generate player: {str(e)}.")

    def show_creation_mode(self):
        self.current_screen_name = "creation"
        for w in self.container.winfo_children(): w.destroy()

        year = self.draft_year_var.get()

        # --- FULL DATABASE AUDIT: FIX MISSING SKILLS, AGE, & OVR ---
        audit_players = self.db.get_class(year)
        updates_count = 0

        print("Checking for players needing Madden conversion...")

        for p in audit_players:
            # p indices: 0:id, 2:name, 3:pos, 5:class, 6:age, 13:round, 15:dev, 16:ovr, 17:spd, 22:awr, 24:skills_json
            pid = p[0]
            current_ovr = p[16]
            raw_str = p[28]

            # Reconstruct Raw Data
            if raw_str and len(raw_str) > 5:
                try:
                    raw_data = json.loads(raw_str)
                except:
                    raw_data = {}
            else:
                # Manual Fallback if raw JSON is missing
                try:
                    sk = json.loads(p[24])
                except:
                    sk ={}
                    raw_data = {'name': p[2], 'pos': p[3], 'skills': sk}

            # Re-inject DB fields into Raw Data (Crucial for Engine)
            # This ensures the engine has the jersey number, height, weight, etc.
            raw_data.update({
                'draft_year': p[1],
                'name': p[2],
                'pos': p[3],
                'school': p[4],
                'class': p[5],
                'height': p[7],
                'weight': p[8],
                'jersey': p[9],
                'race': p[10],
                'equip': p[12],
                'proj_round': p[13],
                'speed': p[17],
                'accel': p[18],
                'agi': p[19],
                'str': p[20],
                'stam': p[21],
                'awr': p[22],
                'inj': p[23],
                'archetype': p[28] if len(p) > 29 else 'Balanced',
            })

            # AUTO-CONVERT TRIGGER
            # If current OVR in DB matcches the raw College OVR in JSON,
            # it means we haven't run the Madden conversion.
            college_ovr = int(raw_data.get('ovr', 0))
            is_elite = college_ovr >= 96

            skills_in_db = json.loads(p[24]) if p[24] else {}

            if (current_ovr == college_ovr and college_ovr > 0) or len(skills_in_db) < 3:
                #print(f"Converting {p[2]} (OVR {college_ovr} -> Madden)...")
                try:
                    # Run the full engine
                    final = self.engine.convert_stats(raw_data, existing_dev=p[15])

                    #Save the new Madden OVR and Stats to DB
                    self.db.update_player(pid, final)
                    updates_count += 1
                except Exception as e:
                    print(f"Error converting {p[2]}: {e}")

        if updates_count > 0:
            print(f"Successfully converted {updates_count} players to Madden ratings.")
            audit_players = self.db.get_class(year)

            # --- UI SETUP ---
            cols = ("Status", "Rank", "Name", "Pos", "Round", "OVR")
            tree = ttk.Treeview(self.container, columns=cols, show="headings")

            def sort_col(c, rev):
                l = [(tree.set(k, c), k) for k in tree.get_children('')]

                def k(x):
                    try:
                        return (0, float(x[0]))
                    except:
                        return (1, x[0].lower())

                l.sort(key=k, reverse=rev)
                for i, (v, k) in enumerate(l): tree.move(k, '', i)
                tree.heading(c, command=lambda: sort_col(c, not rev))

            for c in cols:
                tree.heading(c, text=c, command=lambda _c=c: sort_col(_c, False))
                tree.column(c, width=50 if c != "Name" else 150)

            tree.pack(fill="both", expand=True)

            self.checklist_data = {}
            for i, r in enumerate(audit_players):
                is_done = r[25] == 1
                icon = "☑" if is_done else "☐"
                tag = "done" if is_done else ("top5" if i < 5 else "")

                iid = tree.insert("", "end", values=(icon, i + 1, r[2], r[3], r[13], r[16]), tags=(tag,))
                self.checklist_data[iid] = {"id": r[0], "created": r[25]}

                display_name = f"⭐ {r[2]}" if is_elite else r[2]
                iid = tree.insert("", "end", values=(icon, i + 1, display_name, r[3], r[13], r[16]), tags=(tag,))

            tree.tag_configure("top5", foreground="#b8860b", font=("Arial", 10, "bold"))
            tree.tag_configure("done", foreground="gray")

            def toggle(event):
                region = tree.identify("region", event.x, event.y)
                if region != "cell": return
                item = tree.selection()[0]
                d = self.checklist_data[item]
                ns = self.db.toggle_created_status(d['id'], d['created'])
                self.checklist_data[item]['created'] = ns
                tree.set(item, "Status", "☑" if ns else "☐")
                tree.item(item, tags=("done" if ns else ("top5" if int(tree.set(item, "Rank")) <= 5 else ""),))

            tree.bind("<ButtonRelease-1>", toggle)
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
        self.current_screen_name = "dashboard"
        self.clear_container()
        year = self.draft_year_var.get()

        # 1. Fetch Stats
        stats = self.db.get_dashboard_stats(year)

        # 2. Header
        h = tk.Frame(self.container, bg="#1e1e1e")
        h.pack(fill="x", pady=10)
        tk.Label(h, text=f"{year} Class Dashboard", font=("Impact", 24), bg="#1e1e1e", fg="#ffcc00").pack(side="left",
                                                                                                          padx=20)
        tk.Button(h, text="Back to Setup", command=self.show_setup_screen, bg="#333", fg="white").pack(side="right",
                                                                                                       padx=20)

        # 3. Top Summary Cards (Total & Avg OVR)
        summary_frame = tk.Frame(self.container, bg="#1e1e1e")
        summary_frame.pack(fill="x", pady=10, padx=20)

        # Helper to make a "Card"
        def draw_card(parent, title, value, color):
            f = tk.Frame(parent, bg=color, padx=2, pady=2)
            f.pack(side="left", expand=True, fill="both", padx=10)
            inner = tk.Frame(f, bg="#2d2d2d")
            inner.pack(fill="both", expand=True)
            tk.Label(inner, text=title, bg="#2d2d2d", fg="#ccc", font=("Arial", 10)).pack(pady=(10, 0))
            tk.Label(inner, text=str(value), bg="#2d2d2d", fg="white", font=("Arial", 28, "bold")).pack(pady=(0, 10))

        draw_card(summary_frame, "Total Prospects", stats['total'], "#007acc")
        draw_card(summary_frame, "Average OVR", stats['avg_ovr'], "#28a745")

        # 4. Detailed Breakdowns (Split Screen)
        details_frame = tk.Frame(self.container, bg="#1e1e1e")
        details_frame.pack(fill="both", expand=True, padx=20, pady=10)

        # --- LEFT: Position Counts ---
        pos_frame = tk.LabelFrame(details_frame, text=" Position Breakdown ", bg="#1e1e1e", fg="#00bfff",
                                  font=("Arial", 12, "bold"))
        pos_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        # Scrollable canvas for positions if list is long
        p_canvas = tk.Canvas(pos_frame, bg="#1e1e1e", highlightthickness=0)
        p_scroll = ttk.Scrollbar(pos_frame, orient="vertical", command=p_canvas.yview)
        p_inner = tk.Frame(p_canvas, bg="#1e1e1e")

        p_inner.bind("<Configure>", lambda e: p_canvas.configure(scrollregion=p_canvas.bbox("all")))
        p_canvas.create_window((0, 0), window=p_inner, anchor="nw")
        p_canvas.configure(yscrollcommand=p_scroll.set)

        p_canvas.pack(side="left", fill="both", expand=True)
        p_scroll.pack(side="right", fill="y")

        # Create table header
        tk.Label(p_inner, text="Pos", font=("Arial", 10, "bold"), bg="#1e1e1e", fg="#888", width=10, anchor="w").grid(
            row=0, column=0, padx=10)
        tk.Label(p_inner, text="Count", font=("Arial", 10, "bold"), bg="#1e1e1e", fg="#888", width=10, anchor="e").grid(
            row=0, column=1, padx=10)
        tk.Frame(p_inner, bg="#444", height=1).grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)

        # Sort positions alphabetically or by count? Let's do Count Descending.
        sorted_pos = sorted(stats['pos_counts'], key=lambda x: x[1], reverse=True)

        for i, (pos_name, count) in enumerate(sorted_pos):
            bg_col = "#252525" if i % 2 == 0 else "#1e1e1e"  # Striped rows
            row_f = tk.Frame(p_inner, bg=bg_col)
            row_f.grid(row=i + 2, column=0, columnspan=2, sticky="ew")
            tk.Label(row_f, text=pos_name, bg=bg_col, fg="white", width=10, anchor="w").pack(side="left", padx=10)
            tk.Label(row_f, text=str(count), bg=bg_col, fg="#00bfff", width=10, anchor="e").pack(side="right", padx=10)

        # --- RIGHT: Demographic Counts ---
        race_frame = tk.LabelFrame(details_frame, text=" Demographic Breakdown ", bg="#1e1e1e", fg="#f0ad4e",
                                   font=("Arial", 12, "bold"))
        race_frame.pack(side="right", fill="both", expand=True, padx=(10, 0))

        # We don't need a scrollbar here usually, lists are short
        r_inner = tk.Frame(race_frame, bg="#1e1e1e")
        r_inner.pack(fill="both", expand=True, padx=10, pady=10)

        tk.Label(r_inner, text="Group", font=("Arial", 10, "bold"), bg="#1e1e1e", fg="#888", anchor="w").grid(row=0,
                                                                                                              column=0,
                                                                                                              sticky="w")
        tk.Label(r_inner, text="Count", font=("Arial", 10, "bold"), bg="#1e1e1e", fg="#888", anchor="e").grid(row=0,
                                                                                                              column=1,
                                                                                                              sticky="e")
        tk.Frame(r_inner, bg="#444", height=1).grid(row=1, column=0, columnspan=2, sticky="ew", pady=5)

        # Sort Races by Count
        sorted_races = sorted(stats['race_counts'], key=lambda x: x[1], reverse=True)

        for i, (race_name, count) in enumerate(sorted_races):
            # Calculate Percentage
            pct = (count / stats['total']) * 100 if stats['total'] > 0 else 0

            tk.Label(r_inner, text=race_name, bg="#1e1e1e", fg="white", anchor="w").grid(row=i + 2, column=0,
                                                                                         sticky="w", pady=2)
            # Show Count (Percentage)
            val_text = f"{count} ({pct:.1f}%)"
            tk.Label(r_inner, text=val_text, bg="#1e1e1e", fg="#f0ad4e", anchor="e").grid(row=i + 2, column=1,
                                                                                          sticky="e", pady=2)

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
        win = tk.Toplevel(self)
        win.title(f"Edit {data[2]}")
        win.geometry("750x600")
        win.configure(bg="#2d2d2d")

        scroll_wrapper = ScrollableFrame(win, bg="#2d2d2d")
        scroll_wrapper.pack(fill="both", expand=True)
        content = scroll_wrapper.scrollable_window
        content.configure(bg="#2d2d2d")

        # --- Image Column ---
        img_col = tk.Frame(content, bg="#2d2d2d")
        img_col.grid(row=0, column=4, rowspan=10, padx=20, sticky="n")

        if data[26] and HAS_IMG_LIBS and os.path.exists(data[26]):
            try:
                img = Image.open(data[26]).resize((80, 80))
                ph = ImageTk.PhotoImage(img)
                lb = tk.Label(img_col, image=ph, bg="#2d2d2d");
                lb.image = ph
                lb.pack(pady=5)
            except:
                pass

        curr_port_path = data[27] if len(data) > 27 else ""
        port_lbl = tk.Label(img_col, text="No Photo", bg="#000", fg="#555", width=20, height=10)
        port_lbl.pack(pady=10)

        if curr_port_path and os.path.exists(curr_port_path):
            try:
                img = Image.open(curr_port_path).resize((150, 150))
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
                    ext = os.path.splitext(f)[1]
                    unique_name = f"{uuid.uuid4()}{ext}"
                    local_path = os.path.join(self.portrait_dir, unique_name)
                    shutil.copy(f, local_path)
                    new_portrait_var.set(local_path)
                    img = Image.open(local_path).resize((150, 150))
                    ph = ImageTk.PhotoImage(img)
                    port_lbl.config(image=ph, text="");
                    port_lbl.image = ph
                except:
                    pass

        tk.Button(img_col, text="Change Photo", command=change_pic).pack()

        # --- Input Fields ---
        inputs = {}

        def add(lbl, val, r, c=0):
            tk.Label(content, text=lbl, bg="#2d2d2d", fg="white").grid(row=r, column=c, sticky="e", padx=5)
            e = tk.Entry(content, width=12)
            e.insert(0, str(val))
            e.grid(row=r, column=c + 1, padx=5)
            inputs[lbl] = e

        tk.Label(content, text="-- Bio --", bg="#2d2d2d", fg="#00bfff").grid(row=0, columnspan=4)
        add("Name", data[2], 1, 0);
        add("School", data[4], 1, 2)
        add("Height", data[7], 2, 0);
        add("Weight", data[8], 2, 2)
        add("Jersey", data[9], 3, 0)

        tk.Label(content, text="Race:", bg="#2d2d2d", fg="white").grid(row=3, column=2, sticky="e", padx=5)
        race_cb = ttk.Combobox(content,
                               values=["Dark African American", "Light African American", "Medium African American",
                                       "White", "Pacific Asian Islander", "Asian", "Indian", "Spanish"], width=15)
        race_cb.set(data[10])
        race_cb.grid(row=3, column=3, padx=5)

        tk.Label(content, text="Dev Trait:", bg="#2d2d2d", fg="white").grid(row=3, column=6, sticky="e", padx=5)
        dev_cb = ttk.Combobox(content, values=["Normal", "Star", "Superstar", "X-Factor"])
        dev_cb.set(data[15])
        dev_cb.grid(row=3, column=7, sticky="w", padx=5)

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
        add("Accel", data[18], 7, 2)
        add("Agility", data[19], 8, 0);
        add("Strength", data[20], 8, 2)
        add("Stamina", data[21], 9, 0);
        add("Awareness", data[22], 9, 2)
        add("Injury", data[23], 10, 0)

        try:
            skills = json.loads(data[24])
        except:
            skills = {}
        s_inputs = {}
        r = 11
        for k, v in skills.items():
            tk.Label(content, text=k, bg="#2d2d2d", fg="#888").grid(row=r, column=0, sticky="e")
            e = tk.Entry(content, width=5);
            e.insert(0, str(v));
            e.grid(row=r, column=1, sticky="w")
            s_inputs[k] = e
            r += 1

        # --- SAVE FUNCTIONS ---

        def save():
            """Manual Save: Trusts your inputs, but calculates strict OVR based on them."""
            try:
                # 1. Gather stats
                upd_s = {k: int(v.get()) for k, v in s_inputs.items()}
                spd = int(inputs['Speed'].get())
                awr = int(inputs['Awareness'].get())
                trait = dev_cb.get()  # Get the NEW trait

                # 2. Calculate Strict OVR using the engine (keeps it consistent)
                ovr = self.engine.calculate_ovr_from_stats(spd, awr, upd_s, trait)

                # 3. Update DB
                upd = {
                    'name': inputs['Name'].get(), 'school': inputs['School'].get(),
                    'height': inputs['Height'].get(), 'weight': int(inputs['Weight'].get()),
                    'jersey_num': int(inputs['Jersey'].get()), 'race': race_cb.get(),
                    'app_notes': app_e.get(), 'equip_notes': eq_e.get(),
                    'ovr': ovr,
                    'speed': spd, 'accel': int(inputs['Accel'].get()), 'agi': int(inputs['Agility'].get()),
                    'str': int(inputs['Strength'].get()), 'stam': int(inputs['Stamina'].get()),
                    'awr': awr, 'inj': int(inputs['Injury'].get()),
                    'skills': upd_s, 'logo': data[26], 'portrait': new_portrait_var.get(),
                    'dev_trait': trait  # Save the selected trait
                }
                self.db.update_player(pid, upd)
                messagebox.showinfo("Success", "Updated!", parent=win)
                win.destroy()
                self.show_roster_screen()
            except Exception as e:
                messagebox.showerror("Error", f"Check stats: {e}", parent=win)

        def save_and_recalc():
            """Recalculate: Uses Raw data + New Dev Trait to regenerate stats."""
            try:
                # 1. Load Raw Data safely
                raw_input_str = data[28] if len(data) > 28 else "{}"
                try:
                    new_raw = json.loads(raw_input_str)
                except:
                    new_raw = {}

                # 2. DATA REPAIR: If raw data is empty (CSV Import), fill holes using DB values
                # This prevents the 'KeyError: proj_round' crash
                if not new_raw or 'proj_round' not in new_raw:
                    new_raw['draft_year'] = data[1]
                    new_raw['pos'] = data[3]
                    new_raw['class'] = data[5]
                    new_raw['height'] = data[7]
                    new_raw['weight'] = data[8]
                    new_raw['jersey'] = data[9]
                    new_raw['race'] = data[10]
                    new_raw['proj_round'] = data[13]
                    new_raw['equip'] = data[12]
                    new_raw['logo'] = data[26]
                    new_raw['portrait'] = data[27]
                    new_raw['speed'] = data[17]
                    new_raw['accel'] = data[18]
                    new_raw['agi'] = data[19]
                    new_raw['str'] = data[20]
                    new_raw['stam'] = data[21]
                    new_raw['awr'] = data[22]
                    new_raw['inj'] = data[23]
                    new_raw['skills'] = skills

                # 3. Apply User Edits (Name/School from text box)
                new_raw['name'] = inputs['Name'].get()
                new_raw['school'] = inputs['School'].get()

                # 4. Run Engine (With selected Dev Trait)
                final = self.engine.convert_stats(new_raw, existing_dev=dev_cb.get())

                self.db.update_player(pid, final)
                messagebox.showinfo("Success", f"Recalculated!\nOVR: {final['ovr']}\nTrait: {final['dev_trait']}",
                                    parent=win)
                win.destroy();
                self.show_roster_screen()
            except Exception as e:
                import traceback
                traceback.print_exc()
                messagebox.showerror("Error", f"Recalc failed: {e}", parent=win)

        tk.Button(content, text="Save Changes (Manual)", command=save, bg="#007acc", fg="white").grid(row=r + 1,
                                                                                                      columnspan=4,
                                                                                                      pady=10)
        tk.Button(content, text="Save & Recalculate (Apply Pro Logic)", command=save_and_recalc, bg="#28a745",
                  fg="white").grid(row=r + 2, columnspan=4, pady=5)

    def clear_container(self):
        for w in self.container.winfo_children(): w.destroy()


if __name__ == "__main__":
    app = MaddenScoutApp()
    app.mainloop()