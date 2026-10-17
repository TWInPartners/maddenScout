import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3
import random
import json
import csv
import copy
import os
import threading
import re
import shutil
import uuid
import traceback

try:
    import requests
    from PIL import Image, ImageTk, ImageDraw
    HAS_IMG_LIBS = True
except ImportError:
    HAS_IMG_LIBS = False
    print("WARNING: 'requests' or 'pillow' not found. Images disabled.")

# =============================================================================
# SECTION 1: CONSTANTS & MAPPINGS
# =============================================================================

DB_NAME = "madden_draft_v18.db"

# --- AWARDS LIST ---
NATIONAL_AWARDS = [
    "Heisman Memorial Trophy",
    "Maxwell Award",
    "Walter Camp Player of the Year",
    "Bronko Nagurski Trophy",
    "Chuck Bednarik Award",
    "Davey O'Brien Award",
    "Doak Walker Award",
    "Fred Biletnikoff Award",
    "John Mackey Award",
    "Outland Trophy",
    "Dave Rimington Trophy",
    "Lou Groza Award",
    "Ray Guy Award",
    "Jim Thorpe Award",
    "Butkus Award",
    "Jet Award",
    "1st Team All-American",
    "2nd Team All-American"
]

# --- CFB 26 KEY ATTRIBUTES PER POSITION (what the user inputs) ---
# These are the attributes shown on the player card in CFB 26
CFB_INPUT_ATTRIBUTES = {
    'QB': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Throw Power',
                    'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Break Sack', 'Play Action', 'Awareness'],
        'Pocket Passer': ['Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw Under Pressure', 'Throw on Run',
                          'Play Action', 'Awareness', 'Carrying', 'Break Sack', 'Agility', 'Change of Direction',
                          'Strength', 'Speed', 'Acceleration', 'Stamina', 'Injury'],
        'Dual Threat': ['Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Under Pressure', 'Throw Power',
                        'Jumping', 'Stiff Arm', 'Trucking', 'Strength', 'Awareness', 'Play Action', 'Carrying',
                        'BC Vision', 'Agility', 'Break Sack', 'Change of Direction', 'Juke Move', 'Break Tackle',
                        'Spin Move', 'Speed', 'Acceleration', 'Stamina', 'Injury'],
        'Pure Runner': ['Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Under Pressure', 'Trucking',
                        'Throw Power', 'Strength', 'Stiff Arm', 'Jumping', 'Awareness', 'Carrying', 'BC Vision',
                        'Agility', 'Change of Direction', 'Juke Move', 'Break Tackle', 'Break Sack', 'Spin Move',
                        'Speed', 'Acceleration', 'Stamina', 'Injury', 'Toughness'],
        'Backfield Creator': ['Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Under Pressure', 'Throw Power',
                              'Strength', 'Jumping', 'Awareness', 'Play Action', 'Carrying', 'BC Vision', 'Break Sack', 'Agility',
                              'Change of Direction', 'Juke Move', 'Spin Move', 'Speed', 'Acceleration', 'Stamina', 'Injury']
    },
    'HB': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Carrying',
                    'Trucking', 'Elusiveness', 'BC Vision', 'Break Tackle', 'Stiff Arm',
                    'Juke Move', 'Spin Move'],
        'East/West Playmaker': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Agility', 'Change of Direction',
                                'Juke Move', 'Spin Move', 'Break Tackle', 'Carrying', 'Catching', 'Catch in Traffic',
                                'Injury', 'Strength', 'Jumping', 'Stiff Arm', 'Trucking', 'Short Route', 'Med Route',
                                'Deep Route', 'Awareness', 'BC Vision', 'Pass Block'],
        'Contact Seeker': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Agility', 'Change of Direction',
                           'Spin Move', 'Juke Move', 'Break Tackle', 'Carrying', 'Catching', 'Trucking', 'Strength', 'Stiff Arm',
                           'Toughness', 'Jumping', 'Injury', 'Short Route', 'Med Route', 'BC Vision', 'Awareness', 'Pass Block'],
        'Backfield Threat': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Agility', 'Change of Direction',
                             'Juke Move', 'Spin Move', 'Break Tackle', 'Carrying', 'Catching', 'Catch in Traffic',
                             'Spec Catch', 'Strength', 'Injury', 'Jumping', 'Stiff Arm', 'Short Route', 'Med Route', 'Deep Route',
                             'BC Vision', 'Awareness', 'Pass Block'],
        'North/South Receiver': ['Speed', 'Acceleration', 'Catching', 'Short Route', 'Med Route',
                                'BC Vision', 'Carrying', 'Agility', 'Change of Direction', 'Awareness'],
        'North/South Blocker': ['Strength', 'Pass Block', 'Run Block', 'Lead Block', 'Carrying',
                               'Trucking', 'Break Tackle', 'Speed', 'Acceleration', 'Awareness'],
        'Elusive Bruiser': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Agility', 'Change of Direction',
                            'Spin Move', 'Juke Move', 'Break Tackle', 'Carrying', 'Catching', 'Strength', 'Injury',
                            'Trucking', 'Jumping', 'Stiff Arm', 'Toughness', 'Short Route', 'Med Route', 'BC Vision',
                            'Awareness', 'Pass Block']
    },
    'FB': {
        'Default': ['Speed', 'Acceleration', 'Strength', 'Carrying', 'Trucking',
                    'Lead Block', 'Pass Block', 'Catching', 'Awareness'],
        'Blocking FB': ['Strength', 'Lead Block', 'Run Block', 'Pass Block', 'Impact Block',
                        'Trucking', 'Carrying', 'Awareness', 'Speed', 'Acceleration'],
        'Utility': ['Catching', 'Short Route', 'Carrying', 'Speed', 'Acceleration',
                    'Lead Block', 'Pass Block', 'Strength', 'Awareness', 'Agility']
    },
    'WR': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Catching', 'Catch in Traffic',
                    'Spec Catch', 'Release', 'Short Route', 'Med Route', 'Deep Route',
                    'Jumping', 'Awareness'],
        'Route Artist': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Catching', 'Catch in Traffic',
                         'Carrying', 'Spec Catch', 'Release', 'Short Route', 'Med Route', 'Deep Route',
                         'Agility', 'Change of Direction', 'Juke Move', 'Spin Move', 'Break Tackle',
                         'Strength', 'Injury', 'Jumping', 'Awareness', 'BC Vision'],
        'Speedster': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Catching', 'Spec Catch', 'Catch in Traffic',
                      'Carrying', 'Short Route', 'Med Route', 'Deep Route', 'Release', 'Agility', 'Change of Direction',
                      'Jumping', 'Juke Move', 'Spin Move', 'Break Tackle', 'Strength', 'Injury', 'Trucking',
                      'Awareness', 'BC Vision'],
        'Physical Route Runner': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Catching', 'Catch in Traffic',
                                  'Spec Catch', 'Carrying', 'Short Route', 'Med Route', 'Deep Route', 'Release',
                                  'Agility', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                                  'Trucking', 'Strength', 'Stiff Arm', 'Toughness', 'Jumping', 'Injury', 'Awareness',
                                  'BC Vision'],
        'Elusive Route Runner': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Carrying', 'Catching',
                                 'Short Route', 'Med Route', 'Deep Route', 'Release', 'Agility', 'Break Tackle',
                                 'Juke Move', 'Spin Move', 'Change of Direction', 'Trucking', 'Strength',
                                 'Stiff Arm', 'Jumping', 'Injury', 'BC Vision', 'Awareness', 'Pass Block'],
        'Gritty Possession': ['Speed', 'Acceleration', 'Kick Return', 'Catching', 'Catch in Traffic',
                             'Spec Catch', 'Carrying', 'Run Block Finesse', 'Short Route', 'Med Route', 'Deep Route',
                             'Release', 'Agility', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move',
                             'Trucking', 'Strength', 'Stiff Arm', 'Toughness', 'Run Block', 'Jumping', 'Impact Block',
                             'Injury', 'BC Vision', 'Awareness', 'Pass Block'],
        'Contested Specialist': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Catching', 'Catch in Traffic',
                                 'Spec Catch', 'Carrying', 'Short Route', 'Med Route', 'Deep Route', 'Release',
                                 'Agility', 'Break Tackle', 'Juke Move', 'Spin Move', 'Change of Direction',
                                 'Toughness', 'Strength', 'Injury', 'Trucking', 'Stiff Arm', 'Run Block', 'Awareness', 'BC Vision'],
        'Gadget': ['Speed', 'Acceleration', 'Stamina', 'Kick Return', 'Carrying', 'Catching', 'Catch in Traffic',
                   'Spec Catch', 'Deep Acc', 'Short Route', 'Med Route', 'Deep Route', 'Release', 'Agility',
                   'Break Tackle', 'Break Sack', 'Change of Direction', 'Juke Move', 'Spin Move', 'Trucking',
                   'Strength', 'Stiff Arm', 'Jumping', 'Injury', 'BC Vision', 'Awareness', 'Pass Block']
    },
    'TE': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Catching', 'Catch in Traffic',
                    'Run Block', 'Pass Block', 'Short Route', 'Med Route', 'Jumping',
                    'Awareness'],
        'Vertical Threat': ['Short Route', 'Med Route', 'Deep Route', 'Release', 'Catching', 'Spec Catch', 'Carrying',
                            'Catch in Traffic', 'Run Block', 'Pass Block', 'Awareness', 'BC Vision',
                            'Injury', 'Strength', 'Toughness', 'Trucking', 'Stiff Arm', 'Break Tackle', 'Impact Block',
                            'Speed', 'Acceleration', 'Change of Direction', 'Agility', 'Stamina'],
        'Pure Blocker': ['Short Route', 'Med Route', 'Deep Route', 'Catching', 'Catch in Traffic', 'Spec Catch',
                         'Carrying', 'Run Block', 'Pass Block', 'Run Block Power', 'Run Block Finesse',
                         'Impact Block', 'Pass Block Power', 'Pass Block Finesse', 'Awareness', 'Lead Block', 'Toughness',
                         'Injury', 'Strength', 'Trucking', 'Stiff Arm', 'Break Tackle', 'Speed', 'Acceleration',
                         'Change of Direction', 'Agility', 'Stamina'],
        'Pure Possession': ['Short Route', 'Med Route', 'Deep Route', 'Release', 'Catching', 'Catch in Traffic',
                            'Spec Catch', 'Run Block', 'Pass Block', 'Run Block Power', 'Run Block Finesse',
                            'Pass Block Power', 'Pass Block Finesse', 'Awareness', 'BC Vision', 'Lead Block', 'Injury',
                            'Strength', 'Carrying', 'Trucking', 'Break Tackle', 'Stiff Arm', 'Impact Block',
                            'Speed', 'Acceleration', 'Change of Direction', 'Agility', 'Stamina'],
        'Physical Route Runner': ['Short Route', 'Med Route', 'Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying',
                                  'Agility', 'Break Tackle', 'Change of Direction', 'Juke Move', 'Spin Move', 'BC Vision',
                                  'Awareness', 'Pass Block', 'Trucking', 'Strength', 'Stiff Arm', 'Jumping', 'Injury',
                                  'Speed', 'Acceleration', 'Stamina']
    },
    'OT': {
        'Default': ['Speed', 'Strength', 'Agility', 'Change of Direction', 'Awareness', 'Pass Block',
                    'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse'],
        'Pass Protector': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
                           'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Lead Block',
                           'Agility', 'Stamina', 'Speed', 'Acceleration'],
        'Agile': ['Run Block', 'Run Block Finesse', 'Run Block Power', 'Pass Block', 'Pass Block Finesse', 'Pass Block Power',
                  'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility',
                  'Stamina', 'Acceleration', 'Speed'],
        'Raw Strength': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block Power', 'Pass Block', 'Pass Block Finesse',
                         'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility', 'Change of Direction',
                         'Acceleration', 'Stamina'],
        'Well Rounded': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power',
                         'Run Block Finesse', 'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Agility',
                         'Change of Direction', 'Lead Block', 'Stamina', 'Acceleration']
    },
    'G': {
        'Default': ['Speed', 'Strength', 'Agility', 'Change of Direction', 'Awareness', 'Pass Block',
                    'Pass Block Power', 'Pass Block Finesse', 'Run Block',
                    'Run Block Power', 'Run Block Finesse'],
        'Pass Protector': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
                           'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Lead Block',
                           'Agility', 'Stamina', 'Speed', 'Acceleration'],
        'Agile': ['Run Block', 'Run Block Finesse', 'Run Block Power', 'Pass Block', 'Pass Block Finesse', 'Pass Block Power',
                  'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility',
                  'Stamina', 'Acceleration', 'Speed'],
        'Raw Strength': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block Power', 'Pass Block', 'Pass Block Finesse',
                         'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility', 'Change of Direction',
                         'Acceleration', 'Stamina'],
        'Well Rounded': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power',
                         'Run Block Finesse', 'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Agility',
                         'Change of Direction', 'Lead Block', 'Stamina', 'Acceleration']
    },
    'C': {
        'Default': ['Speed', 'Strength', 'Agility', 'Change of Direction', 'Awareness', 'Pass Block',
                    'Pass Block Power', 'Pass Block Finesse', 'Run Block',
                    'Run Block Power', 'Run Block Finesse'],
        'Pass Protector': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
                           'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Lead Block',
                           'Agility', 'Stamina', 'Speed', 'Acceleration'],
        'Agile': ['Run Block', 'Run Block Finesse', 'Run Block Power', 'Pass Block', 'Pass Block Finesse', 'Pass Block Power',
                  'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility',
                  'Stamina', 'Acceleration', 'Speed'],
        'Raw Strength': ['Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block Power', 'Pass Block', 'Pass Block Finesse',
                         'Strength', 'Impact Block', 'Toughness', 'Injury', 'Awareness', 'Lead Block', 'Agility', 'Change of Direction',
                         'Acceleration', 'Stamina'],
        'Well Rounded': ['Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power',
                         'Run Block Finesse', 'Strength', 'Toughness', 'Impact Block', 'Injury', 'Awareness', 'Agility',
                         'Change of Direction', 'Lead Block', 'Stamina', 'Acceleration']
    },
    'DE': {
        'Default': ['Speed', 'Acceleration', 'Strength', 'Agility', 'Change of Direction', 'Block Shedding',
                    'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power'],
        'Speed Rusher': ['Power Move', 'Finesse Move', 'Strength', 'Hit Power', 'Toughness', 'Injury', 'Acceleration',
                         'Speed', 'Stamina', 'Block Shedding', 'Tackling', 'Pursuit', 'Agility', 'Awareness', 'Play Rec'],
        'Power Rusher': ['Power Move', 'Change of Direction', 'Strength', 'Hit Power', 'Jumping', 'Speed', 'Acceleration',
                         'Stamina', 'Agility', 'Block Shedding', 'Pursuit', 'Tackling',  'Awareness', 'Play Rec',
                         'Toughness', 'Injury', 'Toughness'],
        'Pure Power': ['Power Move', 'Change of Direction', 'Strength', 'Hit Power', 'Jumping', 'Speed', 'Acceleration',
                       'Stamina', 'Agility', 'Block Shedding', 'Pursuit', 'Tackling', 'Awareness', 'Play Rec', 'Injury'],
        'Edge Setter': ['Power Move', 'Finesse Move', 'Strength', 'Hit Power', 'Toughness', 'Injury', 'Acceleration',
                        'Stamina', 'Speed', 'Block Shedding', 'Tackling', 'Pursuit', 'Agility', 'Awareness', 'Play Rec' ]
    },
    'DT': {
        'Default': ['Speed', 'Acceleration', 'Strength', 'Block Shedding',
                    'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power',
                    'Awareness'],
        'Gap Specialist': ['Strength', 'Injury', 'Toughness', 'Hit Power', 'Block Shedding', 'Tackling', 'Pursuit',
                           'Agility', 'Power Move', 'Finesse Move', 'Acceleration', 'Stamina',  'Speed', 'Awareness', 'Play Rec'],
        'Pure Power': ['Power Move', 'Change of Direction', 'Strength', 'Hit Power', 'Jumping', 'Speed', 'Acceleration', 'Stamina', 'Agility',
                       'Block Shedding', 'Pursuit', 'Tackling', 'Awareness', 'Play Rec', 'Injury', 'Toughness'],
        'Power Rusher': ['Power Move', 'Finesse Move', 'Strength', 'Hit Power', 'Toughness', 'Injury', 'Acceleration', 'Speed', 'Stamina', 'Block Shedding', 'Tackling',
                         'Pursuit', 'Agility', 'Awareness', 'Play Rec'],
        'Speed Rusher': ['Strength', 'Toughness', 'Injury', 'Hit Power', 'Block Shedding', 'Tackling',
                         'Pursuit', 'Agility', 'Power Move', 'Finesse Move', 'Acceleration', 'Stamina',
                         'Speed', 'Play Rec', 'Awareness']
    },
    'OLB': {
        'Default': ['Speed', 'Acceleration', 'Strength', 'Agility', 'Change of Direction', 'Tackling',
                    'Hit Power', 'Block Shedding', 'Pursuit', 'Man Coverage',
                    'Zone Coverage', 'Play Rec', 'Awareness'],
        'Signal Caller': ['Acceleration', 'Speed', 'Stamina', 'Zone Coverage',
                          'Press', 'Man Coverage', 'Tackling', 'Pursuit', 'Block Shedding', 'Awareness', 'Play Rec',
                          'Strength', 'Hit Power', 'Toughness', 'Jumping', 'Injury', 'Power Move', 'Finesse Move'],
        'Thumper': ['Awareness', 'Play Rec', 'Acceleration', 'Speed', 'Change of Direction', 'Agility', 'Stamina',
                    'Strength', 'Hit Power', 'Toughness', 'Jumping', 'Injury', 'Tackling', 'Pursuit', 'Block Shedding',
                    'Zone Coverage', 'Man Coverage', 'Finesse Move', 'Power Move'],
        'Lurker': ['Speed', 'Acceleration', 'Change of Direction', 'Agility', 'Stamina', 'Zone Coverage',
                   'Man Coverage', 'Catching', 'Spec Catch', 'Press', 'Tackling', 'Pursuit', 'Block Shedding',
                   'Awareness', 'Play Rec', 'Hit Power', 'Injury', 'Jumping', 'Strength', 'Finesse Move', 'Power Move']
    },
    'MLB': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Awareness', 'Tackling',
                    'Hit Power', 'Block Shedding', 'Pursuit', 'Pursuit', 'Block Shedding', 'Play Rec'],
        'Signal Caller': ['Awareness', 'Play Rec', 'Speed', 'Acceleration', 'Change of Direction', 'Agility', 'Stamina',
                          'Strength', 'Hit Power', 'Toughness', 'Jumping', 'Injury', 'Tackling', 'Pursuit',
                          'Block Shedding', 'Zone Coverage', 'Man Coverage', 'Finesse Move', 'Power Move'],
        'Thumper': ['Awareness', 'Play Rec', 'Acceleration', 'Speed', 'Change of Direction', 'Agility', 'Stamina',
                    'Strength', 'Hit Power', 'Toughness', 'Jumping', 'Injury', 'Tackling', 'Pursuit', 'Block Shedding',
                    'Zone Coverage', 'Man Coverage', 'Finesse Move', 'Power Move'],
        'Lurker': ['Awareness', 'Play Rec', 'Speed', 'Acceleration', 'Change of Direction', 'Agility', 'Stamina', 'Strength',
                   'Hit Power', 'Jumping', 'Injury', 'Tackling', 'Pursuit', 'Block Shedding',
                   'Zone Coverage', 'Man Coverage', 'Catching', 'Finesse Move', 'Power Move']
    },
    'CB': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Awareness', 'Man Coverage',
                    'Zone Coverage', 'Press', 'Catching', 'Jumping', 'Tackling', 'Play Rec'],
        'Boundary': ['Man Coverage', 'Press', 'Change of Direction', 'Zone Coverage', 'Play Rec', 'Awareness', 'Speed',
                     'Acceleration', 'Agility', 'Stamina', 'Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying',
                     'Jumping', 'Hit Power', 'Strength', 'Injury', 'Pursuit', 'Tackling'],
        'Zone': ['Man Coverage', 'Press', 'Change of Direction', 'Zone Coverage', 'Play Rec', 'Awareness', 'Speed',
                 'Acceleration', 'Agility', 'Stamina', 'Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying',
                 'Jumping', 'Strength', 'Hit Power', 'Injury', 'Pursuit', 'Tackling'],
        'Bump and Run': ['Man Coverage', 'Press', 'Awareness', 'Change of Direction', 'Zone Coverage',
                         'Play Rec', 'Speed', 'Acceleration', 'Agility', 'Stamina',
                         'Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying', 'Jumping',
                         'Hit Power', 'Strength', 'Injury', 'Tackling', 'Pursuit'],
        'Field': ['Man Coverage', 'Press', 'Awareness', 'Change of Direction', 'Zone Coverage', 'Play Rec', 'Speed',
                  'Acceleration', 'Agility', 'Stamina', 'Catching', 'Catch in Traffic', 'Spec Catch', 'Carrying',
                  'Jumping', 'Hit Power', 'Strength', 'Injury', 'Tackling', 'Pursuit']
    },
    'FS': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Awareness', 'Zone Coverage',
                    'Man Coverage', 'Play Rec', 'Catching', 'Tackling', 'Hit Power', 'Jumping'],
        'Box Specialist': ['Awareness', 'Play Rec', 'Zone Coverage', 'Man Coverage', 'Press', 'Speed', 'Acceleration',
                           'Stamina', 'Pursuit', 'Tackling', 'Block Shedding', 'Strength', 'Hit Power', 'Toughness', 'Jumping', 'Catching',
                           'Catch in Traffic', 'Spec Catch', 'Carrying'],
        'Coverage Specialist': ['Zone Coverage', 'Awareness', 'Play Rec', 'Man Coverage', 'Press', 'Change of Direction',
                                'Speed', 'Acceleration', 'Agility', 'Stamina', 'Pursuit', 'Tackling', 'Hit Power', 'Strength', 'Jumping',
                               'Catching', 'Carrying', 'Catch in Traffic', 'Spec Catch'],
        'Hybrid': ['Zone Coverage', 'Tackling', 'Speed', 'Acceleration', 'Agility', 'Play Rec',
                   'Awareness', 'Man Coverage', 'Catching', 'Hit Power', 'Press', 'Stamina', 'Pursuit',
                   'Strength', 'Injury', 'Jumping', 'Carrying', 'Spec Catch']
    },
    'SS': {
        'Default': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Awareness', 'Tackling',
                    'Hit Power', 'Zone Coverage', 'Man Coverage', 'Play Rec', 'Block Shedding', 'Jumping', 'Press', 'Stamina'],
        'Box Specialist': ['Tackling', 'Hit Power', 'Block Shedding', 'Pursuit', 'Strength', 'Toughness', 'Jumping', 'Catching',
                           'Speed', 'Acceleration', 'Zone Coverage', 'Play Rec', 'Awareness', 'Man Coverage', 'Press', 'Stamina',  'Carrying', 'Spec Catch'],
        'Coverage Specialist': ['Zone Coverage', 'Man Coverage', 'Play Rec', 'Speed', 'Acceleration', 'Strength',
                                'Carrying', 'Spec Catch', 'Agility', 'Catching', 'Jumping', 'Awareness', 'Pursuit',
                                'Press', 'Change of Direction', 'Stamina', 'Tackling', 'Hit Power'],
        'Hybrid': ['Zone Coverage', 'Tackling', 'Speed', 'Acceleration', 'Agility', 'Play Rec',
                   'Awareness', 'Man Coverage', 'Catching', 'Hit Power', 'Press', 'Stamina', 'Pursuit',
                   'Strength', 'Injury', 'Jumping', 'Carrying', 'Spec Catch']
    },
    'K': {
        'Default': ['Kick Power', 'Kick Accuracy', 'Awareness'],
        'Power Kicker': ['Kick Power', 'Kick Accuracy', 'Awareness', 'Strength'],
        'Accuracy Kicker': ['Kick Accuracy', 'Kick Power', 'Awareness', 'Agility']
    },
    'P': {
        'Default': ['Kick Power', 'Kick Accuracy', 'Awareness'],
        'Power Punter': ['Kick Power', 'Kick Accuracy', 'Awareness', 'Strength'],
        'Accuracy Punter': ['Kick Accuracy', 'Kick Power', 'Awareness', 'Agility']
    },
}
CFB_INPUT_ATTRIBUTES['LE'] = CFB_INPUT_ATTRIBUTES['DE']
CFB_INPUT_ATTRIBUTES['RE'] = CFB_INPUT_ATTRIBUTES['DE']
CFB_INPUT_ATTRIBUTES['LOLB'] = CFB_INPUT_ATTRIBUTES['OLB']
CFB_INPUT_ATTRIBUTES['ROLB'] = CFB_INPUT_ATTRIBUTES['OLB']
CFB_INPUT_ATTRIBUTES['WILL'] = CFB_INPUT_ATTRIBUTES['OLB']
CFB_INPUT_ATTRIBUTES['SAM']  = CFB_INPUT_ATTRIBUTES['OLB']
CFB_INPUT_ATTRIBUTES['MIKE'] = CFB_INPUT_ATTRIBUTES['MLB']

# --- FULL MADDEN 26 ATTRIBUTE LIST PER POSITION (generated output) ---
MADDEN_ATTRIBUTES = {
    'QB':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Throw Power', 'Short Acc', 'Med Acc', 'Deep Acc', 'Throw on Run', 'Throw Under Pressure', 'Break Sack', 'Play Action',
            'Carrying', 'Juke Move', 'Spin Move', 'Trucking', 'Stiff Arm', 'BC Vision', 'Break Tackle'],
    'HB':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Carrying', 'Trucking', 'Elusiveness', 'BC Vision', 'Break Tackle', 'Stiff Arm', 'Juke Move', 'Spin Move', 'Catching',
            'Catch in Traffic', 'Short Route', 'Med Route', 'Pass Block', 'Kick Return'],
    'FB':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Carrying', 'Trucking', 'Break Tackle', 'Lead Block', 'Pass Block', 'Impact Block', 'Run Block', 'Catching', 'Catch in Traffic'],
    'WR':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Catching', 'Catch in Traffic', 'Spec Catch', 'Release', 'Short Route', 'Med Route', 'Deep Route', 'Juke Move',
            'Spin Move', 'Carrying', 'Break Tackle', 'Kick Return'],
    'TE':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Catching', 'Catch in Traffic', 'Spec Catch', 'Release', 'Short Route', 'Med Route', 'Deep Route', 'Lead Block',
            'Run Block', 'Run Block Power', 'Run Block Finesse', 'Pass Block', 'Pass Block Power', 'Pass Block Finesse',
            'Impact Block', 'Trucking', 'Stiff Arm', 'Break Tackle'],
    'OT':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
            'Impact Block', 'Lead Block'],
    'G':   ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
            'Impact Block', 'Lead Block'],
    'C':   ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Pass Block', 'Pass Block Power', 'Pass Block Finesse', 'Run Block', 'Run Block Power', 'Run Block Finesse',
            'Impact Block', 'Lead Block'],
    'DE':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec'],
    'DT':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Block Shedding', 'Power Move', 'Finesse Move', 'Tackling', 'Pursuit', 'Hit Power', 'Play Rec'],
    'OLB': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Tackling', 'Hit Power', 'Block Shedding', 'Power Move', 'Finesse Move', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Play Rec', 'Press',
            'Catching', 'Kick Return'],
    'MLB': ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Tackling', 'Hit Power', 'Block Shedding', 'Power Move', 'Finesse Move', 'Pursuit', 'Man Coverage', 'Zone Coverage', 'Play Rec'],
    'CB':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Man Coverage', 'Zone Coverage', 'Press', 'Play Rec', 'Catching', 'Spec Catch', 'Tackling', 'Hit Power', 'Kick Return'],
    'FS':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Zone Coverage', 'Man Coverage', 'Play Rec', 'Catching', 'Spec Catch', 'Tackling', 'Hit Power', 'Pursuit', 'Block Shedding'],
    'SS':  ['Speed', 'Acceleration', 'Agility', 'Change of Direction', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Jumping',
            'Tackling', 'Hit Power', 'Zone Coverage', 'Man Coverage', 'Play Rec', 'Catching', 'Pursuit', 'Block Shedding', 'Press'],
    'K':   ['Speed', 'Acceleration', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Kick Power', 'Kick Accuracy'],
    'P':   ['Speed', 'Acceleration', 'Strength', 'Stamina', 'Awareness', 'Injury', 'Kick Power', 'Kick Accuracy'],
}
MADDEN_ATTRIBUTES['LE']   = MADDEN_ATTRIBUTES['DE']
MADDEN_ATTRIBUTES['RE']   = MADDEN_ATTRIBUTES['DE']
MADDEN_ATTRIBUTES['LOLB'] = MADDEN_ATTRIBUTES['OLB']
MADDEN_ATTRIBUTES['ROLB'] = MADDEN_ATTRIBUTES['OLB']
MADDEN_ATTRIBUTES['WILL'] = MADDEN_ATTRIBUTES['OLB']
MADDEN_ATTRIBUTES['SAM']  = MADDEN_ATTRIBUTES['OLB']
MADDEN_ATTRIBUTES['MIKE'] = MADDEN_ATTRIBUTES['MLB']

# Add 'Change of Direction' and 'Toughness' as universal generated attributes
# (these exist in Madden 26 player creation but aren't always listed per-position above)
_UNIVERSAL_EXTRA = ['Change of Direction', 'Toughness']

# --- CFB 26 ARCHETYPES (user selects on input screen) ---
CFB_ARCHETYPES = {
    'QB':  ['Pocket Passer', 'Dual Threat', 'Pure Runner', 'Backfield Creator'],
    'HB':  ['East/West Playmaker', 'Contact Seeker', 'Backfield Threat', 'North/South Receiver', 'North/South Blocker', 'Elusive Bruiser'],
    'FB':  ['Blocking FB', 'Utility'],
    'WR':  ['Route Artist', 'Speedster', 'Physical Route Runner', 'Elusive Route Runner', 'Gritty Possession', 'Contested Specialist', 'Gadget'],
    'TE':  ['Vertical Threat', 'Pure Blocker', 'Pure Possession'],
    'OT':  ['Pass Protector', 'Agile', 'Raw Strength', 'Well Rounded'],
    'G':   ['Pass Protector', 'Agile', 'Raw Strength', 'Well Rounded'],
    'C':   ['Pass Protector', 'Agile', 'Raw Strength', 'Well Rounded'],
    'DE':  ['Speed Rusher', 'Power Rusher', 'Pure Power', 'Edge Setter'],
    'DT':  ['Gap Specialist', 'Speed Rusher', 'Power Rusher', 'Pure Power'],
    'OLB': ['Signal Caller', 'Thumper', 'Lurker'],
    'MLB': ['Signal Caller', 'Thumper', 'Lurker'],
    'CB':  ['Boundary', 'Zone', 'Bump and Run', 'Field'],
    'FS':  ['Box Specialist', 'Coverage Specialist', 'Hybrid'],
    'SS':  ['Box Specialist', 'Coverage Specialist', 'Hybrid'],
    'K':   ['Power Kicker', 'Accuracy Kicker'],
    'P':   ['Power Punter', 'Accuracy Punter'],
}
CFB_ARCHETYPES['LE']   = CFB_ARCHETYPES['DE']
CFB_ARCHETYPES['RE']   = CFB_ARCHETYPES['DE']
CFB_ARCHETYPES['LOLB'] = CFB_ARCHETYPES['OLB']
CFB_ARCHETYPES['ROLB'] = CFB_ARCHETYPES['OLB']
CFB_ARCHETYPES['WILL'] = CFB_ARCHETYPES['OLB']
CFB_ARCHETYPES['SAM']  = CFB_ARCHETYPES['OLB']
CFB_ARCHETYPES['MIKE'] = CFB_ARCHETYPES['MLB']

# --- CFB → MADDEN ARCHETYPE TRANSLATION ---
# Maps CFB 26 archetype to closest Madden 26 archetype label for creation mode
CFB_TO_MADDEN_ARCHETYPE = {
    # QB
    'Pocket Passer':      ['Strong Arm', 'Field General'],
    'Dual Threat':        'Scrambler',
    'Pure Runner':        'Scrambler',
    'Backfield Creator':  ['Improviser', 'Field General'],
    # HB
    'East/West Playmaker':       'Elusive Back',
    'Contact Seeker':         'Power Back',
    'Backfield Threat':     'Receiving Back',
    'North/South Receiver': 'Receiving Back',
    'North/South Blocker': 'Receiving Back',
    'Elusive Bruiser':           ['Power Back', 'Elusive Back'],
    # FB
    'Blocking FB':        'Blocking FB',
    'Utility':          'Utility',
    # WR
    'Route Artist':       ['Playmaker', 'Slot'],
    'Speedster':        'Deep Threat',
    'Physical Route Runner':        'Physical',
    'Elusive Route Runner':        'Slot',
    'Contested Specialist':       'Physical',
    'Gadget':               ['Slot', 'Playmaker'],
    'Gritty Possession':         'Physical',
    # TE
    'Vertical Threat':       'Vertical Threat',
    'Pure Blocker':        'Blocking TE',
    'Pure Possession':          'Possession',
    # OL
    'Pass Protector':     'Pass Protector',
    'Raw Strength':        'Power',
    'Well Rounded':        ['Agile', 'Power', 'Pass Protector'],
    'Agile':         'Agile',
    # DE
    'Speed Rusher':       'Speed Rusher',
    'Power Rusher':       'Power Rusher',
    'Edge Setter':        'Run Stopper',
    'Pure Power':          ['Power Rusher', 'Speed Rusher'],
    # DT
    'Gap Specialist':      ['Nose Tackle'],
    'Speed Rusher':        'Speed Rusher',
    'Power Rusher':        'Pass Rusher',
    'Pure Power':          'Power Rusher',
    # LB
    'Thumper':    'Run Stopper',
    'Lurker':       'Coverage',
    'Signal Caller':      'Field General',
    'Run Stopper MLB':    'Run Stopper',
    'Coverage MLB':       'Coverage',
    # CB
    'Boundary':       'Slot',
    'Zone':            'Zone Cover',
    'Bump and Run':           'Man Cover',
    'Field':            'Man Cover',
    # S
    'Coverage Specialist':        'Zone',
    'Hybrid':          'Hybrid',
    'Box Specialist':             'Run Support',
    # K/P
    'Power Kicker':       'Power',
    'Accuracy Kicker':    'Accuracy',
    'Power Punter':       'Power',
    'Accuracy Punter':    'Accuracy',
}

# --- CFB 26 QB THROWING MOTIONS → MADDEN 26 THROWING STYLES ---
# CFB 26 motion options as seen in game
# NOTE: Add/adjust CFB motion labels here if the game updates them
CFB_QB_MOTIONS = [
    'Default',
    'Over the Top',
    'Three Quarters',
    'Lower Three Quarters',
    'High Three Quarters',
    'Low Three Quarters',
]

# Madden 26 throwing style options (numbered animations)
# NOTE: Add new Madden style numbers here if EA updates the game
MADDEN_THROWING_STYLES = {
    'Over the Top':          [f'Over the Top {i}' for i in range(1, 18)],       # 1-17
    'Three Quarters':        [f'Three Quarters {i}' for i in range(1, 7)],      # 1-6
    'Lower Three Quarters':  [f'Lower Three Quarters {i}' for i in range(1, 3)],# 1-2
    'High Three Quarters':   [f'High Three Quarters {i}' for i in range(1, 15)],# 1-14
    'Low Three Quarters':    [f'Low Three Quarters {i}' for i in range(1, 6)],  # 1-5
    'Default':               ['Default'],
}

# CFB motion → Madden style category mapping (best-fit translation)
# NOTE: Adjust these mappings if needed to better match real player animations
CFB_TO_MADDEN_MOTION_MAP = {
    'Default':            'Three Quarters',
    'Over the Top':       'Over the Top',
    'Three Quarters':     'Three Quarters',
    'Lower Three Quarters': 'Lower Three Quarters',
    'High Three Quarters':  'High Three Quarters',
    'Low Three Quarters':   'Low Three Quarters',
}

# --- SCHOOL / CONFERENCE DATA ---
# NOTE: Add more schools here — currently contains top ~40 programs + Power 4 lists
# Format: 'School Name': draft_boost (positive = higher draft, negative = lower)
SCHOOL_DRAFT_BOOST = {
    # Elite blue-chip programs
    'Alabama':          2.5, 'Ohio State':       2.5, 'Georgia':          2.5,
    'Clemson':          2.0, 'LSU':              2.0, 'Michigan':         2.0,
    'Penn State':       1.8, 'Notre Dame':       1.8, 'Oklahoma':         1.8,
    'Texas':            1.8, 'Florida':          1.5, 'Oregon':           1.5,
    'USC':              1.5, 'Florida State':    1.5, 'Miami':            1.3,
    'Tennessee':        1.3, 'Texas A&M':        1.3, 'Auburn':           1.2,
    'North Carolina':   1.2, 'Washington':       1.2, 'Utah':             1.0,
    'Wisconsin':        1.0, 'Iowa':             1.0, 'Minnesota':        0.8,
    'Kentucky':         0.8, 'Ole Miss':         0.8, 'Mississippi State':0.8,
    'Arkansas':         0.7, 'Missouri':         0.7, 'Vanderbilt':       0.5,
    'Arizona State':    0.7, 'TCU':              0.7, 'Baylor':           0.7,
    'Oklahoma State':   0.7, 'Kansas State':     0.7, 'Iowa State':       0.7,
    'Pittsburgh':       0.7, 'Virginia Tech':    0.7, 'Wake Forest':      0.6,
    'NC State':         0.6, 'Louisville':       0.6, 'Syracuse':         0.5,
    # G5 / Mid-major (slight negative — hidden gem potential)
    # NOTE: Add more G5 schools here if desired
    'UCF':              -0.3, 'Boise State':     -0.3, 'Memphis':         -0.5,
    'Tulane':           -0.5, 'UTSA':            -0.8, 'FIU':             -1.0,
    'App State':        -0.5, 'Coastal Carolina':-0.5,
}

POWER4_CONFERENCES = ['SEC', 'Big Ten', 'Big 12', 'ACC', 'Big East']
# NOTE: Add conference field to player input if you want conference-based boosts active
# Currently school name is used as the proxy for conference tier

# --- POSITIONS LIST ---
ALL_POSITIONS = ['QB', 'HB', 'FB', 'WR', 'TE', 'OT', 'G', 'C',
                 'DE', 'LE', 'RE', 'DT', 'OLB', 'LOLB', 'ROLB',
                 'MLB', 'WILL', 'MIKE', 'SAM', 'CB', 'FS', 'SS',
                 'K', 'P']

CLASS_OPTIONS = [ 'SO (RS)', 'JR', 'JR (RS)', 'SR', 'SR (RS)']
ROUND_OPTIONS  = ['1st Round', '2nd Round', '3rd Round', '4th Round',
                  '5th Round', '6th Round', '7th Round', 'UDFA']
DEV_TRAIT_OPTIONS = ['Auto', 'Normal', 'Star', 'Superstar', 'X-Factor']

# --- MADDEN 26 ABBREVIATED ATTRIBUTE KEY ---
# Maps short Madden abbreviation → internal full attribute name used in MADDEN_ATTRIBUTES
MADDEN_ATTR_ABBREV = {
    'OVR': 'OVR',               # calculated separately
    'SPD': 'Speed',
    'ACC': 'Acceleration',
    'AGI': 'Agility',
    'COD': 'Change of Direction',  # generated from Agility
    'STR': 'Strength',
    'AWR': 'Awareness',
    'CAR': 'Carrying',
    'BCV': 'BC Vision',
    'BTK': 'Break Tackle',
    'TRK': 'Trucking',
    'SFA': 'Stiff Arm',
    'SPM': 'Spin Move',
    'JKM': 'Juke Move',
    'CTH': 'Catching',
    'CIT': 'Catch in Traffic',
    'SPC': 'Spec Catch',
    'SRR': 'Short Route',
    'MRR': 'Med Route',
    'DRR': 'Deep Route',
    'RLS': 'Release',
    'JMP': 'Jumping',
    'THP': 'Throw Power',
    'SAC': 'Short Acc',
    'MAC': 'Med Acc',
    'DAC': 'Deep Acc',
    'RUN': 'Throw on Run',
    'TUP': 'Throw Under Pressure',
    'BSK': 'Break Sack',
    'PAC': 'Play Action',
    'PBK': 'Pass Block',
    'PBP': 'Pass Block Power',
    'PBF': 'Pass Block Finesse',
    'RBK': 'Run Block',
    'RBP': 'Run Block Power',
    'RBF': 'Run Block Finesse',
    'LBK': 'Lead Block',
    'IBL': 'Impact Block',
    'PRC': 'Play Rec',
    'TAK': 'Tackling',
    'POW': 'Hit Power',
    'BSH': 'Block Shedding',
    'FMV': 'Finesse Move',
    'PMV': 'Power Move',
    'PUR': 'Pursuit',
    'MCV': 'Man Coverage',
    'ZCV': 'Zone Coverage',
    'PRS': 'Press',
    'RET': 'Kick Return',
    'KPW': 'Kick Power',
    'KAC': 'Kick Accuracy',
    'STA': 'Stamina',
    'TGH': 'Toughness',
    'INJ': 'Injury',
    'LS':  'Long Snapper',      # special — only for LS position
}

# Reverse map: full name → abbreviation
MADDEN_ABBREV_FROM_FULL = {v: k for k, v in MADDEN_ATTR_ABBREV.items() if k != 'OVR'}

RACE_OPTIONS = [
    'Dark African American', 'Medium African American', 'Light African American',
    'White', 'Hispanic', 'Asian', 'Pacific Islander'
]

# =============================================================================
# SECTION 2: EQUIPMENT GENERATION
# =============================================================================
# NOTE: All equipment names below are approximations of Madden 26 creation mode
# options. Update any category as needed to match exact in-game names.

# --- HELMETS (shell styles only) ---
# NOTE: Verify these shell names match Madden 26 exactly — update as needed
HELMET_SHELLS = [
    'Riddell SpeedFlex', 'Riddell Axiom', 'Riddell Speed',
    'Schutt F7', 'Schutt Air XP', 'Schutt Vengeance',
    'VICIS Zero2', 'VICIS Zero1',
    'Xenith Shadow XR', 'Xenith Orbit',
    'Adams F50',
]

# Facemask options per position group
# NOTE: Add or remove facemask styles per position group as needed
FACEMASKS_SKILL   = ['ROPO', 'ROPO-SW', 'ROPO-DW', 'OPO', 'RB-DW', 'FM-R']
FACEMASKS_OL      = ['DW', 'DW-ROP', 'SW', 'OPO-XL', 'WTX-SW', 'QUAD-S']
FACEMASKS_DL      = ['DW', 'DW-ROP', 'SW', 'ROPO-DW', 'WTX-SW', 'OPO-XL']
FACEMASKS_KICKER  = ['ROPO', 'FM-R', 'OPO']

POSITION_FACEMASK_MAP = {
    'QB': FACEMASKS_SKILL, 'HB': FACEMASKS_SKILL, 'FB': FACEMASKS_SKILL,
    'WR': FACEMASKS_SKILL, 'TE': FACEMASKS_SKILL,
    'OT': FACEMASKS_OL, 'G': FACEMASKS_OL, 'C': FACEMASKS_OL,
    'DE': FACEMASKS_DL, 'LE': FACEMASKS_DL, 'RE': FACEMASKS_DL,
    'DT': FACEMASKS_DL,
    'OLB': FACEMASKS_DL, 'LOLB': FACEMASKS_DL, 'ROLB': FACEMASKS_DL,
    'MLB': FACEMASKS_DL, 'WILL': FACEMASKS_DL, 'MIKE': FACEMASKS_DL, 'SAM': FACEMASKS_DL,
    'CB': FACEMASKS_SKILL, 'FS': FACEMASKS_SKILL, 'SS': FACEMASKS_SKILL,
    'K': FACEMASKS_KICKER, 'P': FACEMASKS_KICKER,
}

# --- VISORS ---
VISOR_OPTIONS = ['None', 'Dark', 'Oakley Clear', 'Smoke', 'Oakley Dark',
                 'Oakley Prizm', 'Clear', 'Oakley Smoke']

# Visor probability by position (chance of having a visor at all)
# NOTE: Adjust weights as desired
VISOR_CHANCE = {
    'QB': 0.4, 'HB': 0.5, 'FB': 0.3, 'WR': 0.6, 'TE': 0.5,
    'OT': 0.4, 'G': 0.35, 'C': 0.3,
    'DE': 0.55, 'LE': 0.55, 'RE': 0.55, 'DT': 0.4,
    'OLB': 0.5, 'LOLB': 0.5, 'ROLB': 0.5, 'MLB': 0.45,
    'WILL': 0.5, 'MIKE': 0.45, 'SAM': 0.5,
    'CB': 0.65, 'FS': 0.55, 'SS': 0.5,
    'K': 0.2, 'P': 0.2,
}

# --- GLOVES ---
# NOTE: Verify exact brand/model names in Madden 26 creation — update as needed
GLOVE_BRANDS = [
    'Nike Vapor Jet 7.0', 'Nike Vapor Jet 6.0',
    'Under Armour Spotlight', 'Under Armour F8',
    'Cutters Rev Pro 4.0', 'Cutters Force 3.0',
    'Adidas Freak Ultra', 'Adidas Freak Max 2.0',
    'Battle Ultra-Stick', 'Battle Double Threat',
    'Grip Boost Stealth Pro 4.0',
]

# Glove probability by position — QBs rarely wear gloves in reality
# NOTE: Probabilities are rough NFL averages — adjust as desired
GLOVE_CHANCE = {
    'QB': 0.05, 'HB': 0.80, 'FB': 0.60, 'WR': 0.90, 'TE': 0.75,
    'OT': 0.65, 'G': 0.65, 'C': 0.60,
    'DE': 0.70, 'LE': 0.70, 'RE': 0.70, 'DT': 0.65,
    'OLB': 0.70, 'LOLB': 0.70, 'ROLB': 0.70, 'MLB': 0.70,
    'WILL': 0.70, 'MIKE': 0.70, 'SAM': 0.70,
    'CB': 0.85, 'FS': 0.80, 'SS': 0.75,
    'K': 0.10, 'P': 0.10,
}

# Race-influenced glove preference adjustments (additive to base chance)
# Based on real NFL equipment trend observations
# NOTE: Adjust these offsets as desired
RACE_GLOVE_ADJUST = {
    'Dark African American':   0.05,
    'Medium African American': 0.05,
    'Light African American':  0.03,
    'White':                  -0.05,
    'Hispanic':                0.00,
    'Asian':                  -0.02,
    'Pacific Islander':        0.02,
}

# --- SHOES ---
# NOTE: Verify exact shoe names in Madden 26 — update as needed
SHOE_BRANDS = [
    'Nike Alpha Menace', 'Nike Vapor Edge Pro',
    'Adidas Adizero', 'Adidas Freak Carbon Low',
    'Under Armour Highlight MC', 'Under Armour Clone Magnetico',
    'New Balance Burn X3', 'New Balance 4040v5',
    'Jordan 1 Low', 'Jordan Franchise',
]
SHOE_CUTS = ['Low Top', 'Mid Top', 'High Top']

# Position-based shoe cut probability
# NOTE: Linemen historically prefer high tops for ankle support
SHOE_CUT_WEIGHTS = {
    'QB':  [0.7, 0.2, 0.1], 'HB':  [0.7, 0.2, 0.1], 'FB':  [0.5, 0.3, 0.2],
    'WR':  [0.8, 0.15, 0.05], 'TE': [0.5, 0.3, 0.2],
    'OT':  [0.2, 0.3, 0.5], 'G':   [0.2, 0.3, 0.5], 'C':   [0.2, 0.3, 0.5],
    'DE':  [0.4, 0.3, 0.3], 'LE':  [0.4, 0.3, 0.3], 'RE':  [0.4, 0.3, 0.3],
    'DT':  [0.3, 0.3, 0.4],
    'OLB': [0.5, 0.3, 0.2], 'LOLB':[0.5, 0.3, 0.2], 'ROLB':[0.5, 0.3, 0.2],
    'MLB': [0.5, 0.3, 0.2], 'WILL':[0.5, 0.3, 0.2], 'MIKE':[0.5, 0.3, 0.2], 'SAM':[0.5, 0.3, 0.2],
    'CB':  [0.75, 0.2, 0.05], 'FS': [0.6, 0.3, 0.1], 'SS':  [0.5, 0.3, 0.2],
    'K':   [0.8, 0.15, 0.05], 'P':  [0.8, 0.15, 0.05],
}

# --- TOWELS ---
TOWEL_POSITIONS  = ['Left Hip', 'Right Hip', 'Center', 'None']
# Towel probability: skill positions & LBs more likely
TOWEL_CHANCE = {
    'QB': 0.15, 'HB': 0.40, 'FB': 0.20, 'WR': 0.30, 'TE': 0.35,
    'OT': 0.10, 'G': 0.10, 'C': 0.10,
    'DE': 0.20, 'LE': 0.20, 'RE': 0.20, 'DT': 0.15,
    'OLB': 0.35, 'LOLB': 0.35, 'ROLB': 0.35, 'MLB': 0.35,
    'WILL': 0.35, 'MIKE': 0.35, 'SAM': 0.35,
    'CB': 0.20, 'FS': 0.20, 'SS': 0.25,
    'K': 0.05, 'P': 0.05,
}
# Race-influenced towel placement preference
# NOTE: Based on general NFL trend observations — adjust as needed
RACE_TOWEL_WEIGHTS = {
    'Dark African American':   [0.3, 0.3, 0.3, 0.1],
    'Medium African American': [0.3, 0.3, 0.25, 0.15],
    'Light African American':  [0.25, 0.3, 0.3, 0.15],
    'White':                   [0.2, 0.2, 0.2, 0.4],
    'Hispanic':                [0.25, 0.25, 0.25, 0.25],
    'Asian':                   [0.2, 0.2, 0.2, 0.4],
    'Pacific Islander':        [0.25, 0.25, 0.3, 0.2],
}

# --- SLEEVES (arm sleeves) ---
SLEEVE_OPTIONS  = ['None', 'Short Left', 'Short Right', 'Short Both',
                   'Long Left', 'Long Right', 'Long Both']
# Sleeve probability: skill players and DBs more likely
SLEEVE_CHANCE = {
    'QB': 0.25, 'HB': 0.35, 'FB': 0.20, 'WR': 0.40, 'TE': 0.35,
    'OT': 0.30, 'G': 0.30, 'C': 0.25,
    'DE': 0.30, 'LE': 0.30, 'RE': 0.30, 'DT': 0.25,
    'OLB': 0.35, 'LOLB': 0.35, 'ROLB': 0.35, 'MLB': 0.35,
    'WILL': 0.35, 'MIKE': 0.35, 'SAM': 0.35,
    'CB': 0.45, 'FS': 0.40, 'SS': 0.40,
    'K': 0.15, 'P': 0.15,
}

# --- TAPE / SPAT ---
# Spat = shoe-tape that wraps over cleats
# Applied per shoe (left, right, or both)
SPAT_OPTIONS = ['None', 'Left Only', 'Right Only', 'Both']
SPAT_CHANCE = {
    'QB': 0.05, 'HB': 0.25, 'FB': 0.20, 'WR': 0.20, 'TE': 0.25,
    'OT': 0.30, 'G': 0.30, 'C': 0.30,
    'DE': 0.30, 'LE': 0.30, 'RE': 0.30, 'DT': 0.30,
    'OLB': 0.25, 'LOLB': 0.25, 'ROLB': 0.25, 'MLB': 0.25,
    'WILL': 0.25, 'MIKE': 0.25, 'SAM': 0.25,
    'CB': 0.15, 'FS': 0.15, 'SS': 0.20,
    'K': 0.05, 'P': 0.05,
}

WRIST_BAND_OPTIONS = ['None', 'Left Wrist', 'Right Wrist', 'Both Wrists']
WRIST_BAND_CHANCE = {
    'QB': 0.5, 'HB': 0.4, 'FB': 0.3, 'WR': 0.3, 'TE': 0.3,
    'OT': 0.2, 'G': 0.2, 'C': 0.2,
    'DE': 0.25, 'LE': 0.25, 'RE': 0.25, 'DT': 0.2,
    'OLB': 0.3, 'LOLB': 0.3, 'ROLB': 0.3, 'MLB': 0.35,
    'WILL': 0.3, 'MIKE': 0.35, 'SAM': 0.3,
    'CB': 0.25, 'FS': 0.25, 'SS': 0.3,
    'K': 0.15, 'P': 0.15,
}


def generate_equipment(pos, race):
    """Generate randomised Madden 26 equipment for a player."""
    base_pos = pos  # normalise aliases below
    for alias, real in [('LE','DE'),('RE','DE'),('LOLB','OLB'),('ROLB','OLB'),
                        ('WILL','OLB'),('SAM','OLB'),('MIKE','MLB')]:
        if pos == alias:
            base_pos = real
            break

    equip = {}

    # Helmet & facemask
    equip['helmet']   = random.choice(HELMET_SHELLS)
    masks = POSITION_FACEMASK_MAP.get(base_pos, FACEMASKS_SKILL)
    equip['facemask'] = random.choice(masks)

    # Visor
    if random.random() < VISOR_CHANCE.get(base_pos, 0.3):
        # Skill players lean toward tinted/Oakley; linemen lean plain
        if base_pos in ('CB', 'WR', 'HB', 'SS', 'FS'):
            weights = [5, 15, 10, 15, 15, 15, 10, 15]
        else:
            weights = [15, 10, 20, 10, 10, 10, 20, 5]
        equip['visor'] = random.choices(VISOR_OPTIONS[1:], weights=weights[1:])[0]
    else:
        equip['visor'] = 'None'

    # Gloves
    base_glove_chance = GLOVE_CHANCE.get(base_pos, 0.5)
    race_adj = RACE_GLOVE_ADJUST.get(race, 0.0)
    if random.random() < min(1.0, base_glove_chance + race_adj):
        equip['gloves'] = random.choice(GLOVE_BRANDS)
    else:
        equip['gloves'] = 'None'

    # Shoes (brand + cut)
    equip['shoe_brand'] = random.choice(SHOE_BRANDS)
    cut_weights = SHOE_CUT_WEIGHTS.get(base_pos, [0.5, 0.3, 0.2])
    equip['shoe_cut']   = random.choices(SHOE_CUTS, weights=cut_weights)[0]

    # Towel
    if random.random() < TOWEL_CHANCE.get(base_pos, 0.15):
        tw = RACE_TOWEL_WEIGHTS.get(race, [0.25, 0.25, 0.25, 0.25])[:3]
        total = sum(tw)
        tw_norm = [x/total for x in tw]
        equip['towel'] = random.choices(TOWEL_POSITIONS[:3], weights=tw_norm)[0]
    else:
        equip['towel'] = 'None'

    # Sleeves
    if random.random() < SLEEVE_CHANCE.get(base_pos, 0.25):
        equip['sleeves'] = random.choice(SLEEVE_OPTIONS[1:])
    else:
        equip['sleeves'] = 'None'

    # Spat / tape
    if random.random() < SPAT_CHANCE.get(base_pos, 0.15):
        equip['spat'] = random.choice(SPAT_OPTIONS[1:])
    else:
        equip['spat'] = 'None'

    # Wristband
    if random.random() < WRIST_BAND_CHANCE.get(base_pos, 0.25):
        equip['wristband'] = random.choice(WRIST_BAND_OPTIONS[1:])
    else:
        equip['wristband'] = 'None'

    return equip


# =============================================================================
# SECTION 3: ROOKIE ENGINE
# =============================================================================

class RookieEngine:
    """Core logic for converting CFB 26 players to Madden 26 rookies."""

    # Attributes excluded from all OVR calculations (gameplay/franchise only)
    OVR_EXCLUDED = {'Injury', 'Toughness', 'Stamina'}

    # ----------------------------------------------------------------
    # ARCHETYPE FORMULA DEFINITIONS
    # Each entry is a dict of { attr_name: weight }.
    # Weights represent the relative multiplier (they are normalised).
    # AWR is injected into every formula as a mandatory heavy weight.
    # ----------------------------------------------------------------
    ARCHETYPE_FORMULAS = {

        'QB': {
            'Strong Arm': {
                'Awareness': 18, 'Throw Power': 15, 'Short Acc': 10,
                'Med Acc': 13, 'Deep Acc': 14, 'Throw Under Pressure': 10,
                'Play Action': 8, 'Break Sack': 6, 'Throw on Run': 4,
                'Speed': 2,
            },
            'Field General QB': {
                'Awareness': 14, 'Speed': 9, 'Throw on Run': 9,
                'Short Acc': 11, 'Med Acc': 10, 'Acceleration': 8,
                'Break Sack': 8, 'Agility': 7, 'Throw Power': 9,
                'Deep Acc': 9,
            },
            'Scrambler': {
                'Awareness': 12, 'Speed': 16, 'Acceleration': 13,
                'Agility': 12, 'Throw on Run': 11, 'Break Sack': 10,
                'Juke Move': 8, 'Short Acc': 8, 'Med Acc': 6,
                'Carrying': 4,
            },
            'Improviser': {
                'Awareness': 13, 'Throw on Run': 14, 'Speed': 11,
                'Break Sack': 12, 'Short Acc': 10, 'Med Acc': 9,
                'Agility': 9, 'Juke Move': 8, 'Throw Power': 8,
                'Spin Move': 6,
            },
        },

        'HB': {
            'Elusive Back': {
                'Awareness': 12, 'Speed': 16, 'Agility': 14,
                'Acceleration': 11, 'Elusiveness': 13, 'Juke Move': 10,
                'Spin Move': 8, 'BC Vision': 8, 'Carrying': 5,
                'Break Tackle': 3,
            },
            'Power Back': {
                'Awareness': 12, 'Strength': 15, 'Trucking': 15,
                'Break Tackle': 13, 'Stiff Arm': 12, 'Carrying': 10,
                'Speed': 8, 'BC Vision': 8, 'Acceleration': 7,
            },
            'Receiving Back': {
                'Awareness': 14, 'Speed': 12, 'Catching': 14,
                'Catch in Traffic': 12, 'Short Route': 12,
                'Med Route': 10, 'Agility': 9, 'Pass Block': 8,
                'Acceleration': 9,
            },
        },

        'FB': {
            'Blocking FB': {
                'Awareness': 14, 'Strength': 16, 'Lead Block': 18,
                'Impact Block': 14, 'Run Block': 14, 'Pass Block': 10,
                'Trucking': 7, 'Carrying': 7,
            },
            'Utility': {
                'Awareness': 14, 'Catching': 16, 'Catch in Traffic': 14,
                'Short Route': 12, 'Lead Block': 10, 'Speed': 10,
                'Pass Block': 9, 'Strength': 8, 'Run Block': 7,
            },
        },

        'WR': {
            'Playmaker': {
                'Awareness': 13, 'Speed': 15, 'Agility': 13,
                'Acceleration': 12, 'Catching': 14, 'Juke Move': 11,
                'Spin Move': 9, 'BC Vision': 8, 'Short Route': 5,
            },
            'Deep Threat': {
                'Awareness': 12, 'Speed': 17, 'Acceleration': 14,
                'Deep Acc': 16, 'Spec Catch': 14, 'Jumping': 12,
                'Release': 10, 'Catching': 5,
            },
            'Slot': {
                'Awareness': 15, 'Short Route': 17, 'Catch in Traffic': 15,
                'Catching': 14, 'Agility': 12, 'Speed': 10,
                'Med Route': 9, 'Release': 8,
            },
            'Route Runner': {
                'Awareness': 14, 'Short Route': 16, 'Med Route': 16,
                'Deep Route': 14, 'Catching': 12, 'Release': 10,
                'Speed': 9, 'Agility': 9,
            },
        },

        'TE': {
            'Vertical Threat': {
                'Awareness': 13, 'Speed': 15, 'Acceleration': 14,
                'Catching': 15, 'Deep Route': 13, 'Spec Catch': 12,
                'Jumping': 10, 'Med Route': 8,
            },
            'Blocking': {
                'Awareness': 14, 'Strength': 16, 'Run Block': 18,
                'Lead Block': 16, 'Impact Block': 14, 'Pass Block': 10,
                'Catching': 6, 'Trucking': 6,
            },
            'Possession': {
                'Awareness': 16, 'Catching': 18, 'Catch in Traffic': 16,
                'Short Route': 14, 'Med Route': 12, 'Strength': 10,
                'Speed': 8, 'Release': 6,
            },
        },

        'OT': {
            'Pass Protector': {
                'Awareness': 16, 'Strength': 13, 'Pass Block': 17,
                'Pass Block Power': 15, 'Pass Block Finesse': 14,
                'Agility': 9, 'Run Block': 8, 'Impact Block': 8,
            },
            'Power': {
                'Awareness': 15, 'Strength': 17, 'Run Block': 16,
                'Run Block Power': 15, 'Impact Block': 13,
                'Pass Block': 10, 'Run Block Finesse': 8, 'Agility': 6,
            },
            'Agile': {
                'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                'Run Block': 13, 'Pass Block Power': 8,
                'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                'Agility': 9, 'Pass Block Finesse': 14,
            },
        },

        'G': {
            'Pass Protector': {
                'Awareness': 16, 'Strength': 13, 'Pass Block': 17,
                'Pass Block Power': 15, 'Pass Block Finesse': 14,
                'Agility': 9, 'Run Block': 8, 'Impact Block': 8,
            },
            'Power': {
                'Awareness': 15, 'Strength': 17, 'Run Block': 16,
                'Run Block Power': 15, 'Impact Block': 13,
                'Pass Block': 10, 'Run Block Finesse': 8, 'Agility': 6,
            },
            'Agile': {
                'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                'Run Block': 13, 'Pass Block Power': 8,
                'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                'Agility': 9, 'Pass Block Finesse': 14,
            },
        },

        'C': {
            'Pass Protector': {
                'Awareness': 16, 'Strength': 13, 'Pass Block': 17,
                'Pass Block Power': 15, 'Pass Block Finesse': 14,
                'Agility': 9, 'Run Block': 8, 'Impact Block': 8,
            },
            'Power': {
                'Awareness': 15, 'Strength': 17, 'Run Block': 16,
                'Run Block Power': 15, 'Impact Block': 13,
                'Pass Block': 10, 'Run Block Finesse': 8, 'Agility': 6,
            },
            'Agile': {
                'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                'Run Block': 13, 'Pass Block Power': 8,
                'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                'Agility': 9, 'Pass Block Finesse': 14,
            },
        },

        'DE': {
            'Speed Rusher': {
                'Awareness': 12, 'Speed': 16, 'Acceleration': 14,
                'Finesse Move': 16, 'Block Shedding': 14,
                'Pursuit': 10, 'Agility': 9, 'Tackling': 5,
                'Hit Power': 4,
            },
            'Power Rusher': {
                'Awareness': 12, 'Strength': 16, 'Power Move': 18,
                'Block Shedding': 16, 'Tackling': 12, 'Hit Power': 10,
                'Pursuit': 9, 'Speed': 7,
            },
            'Run Stopper': {
                'Awareness': 13, 'Strength': 15, 'Tackling': 17,
                'Block Shedding': 15, 'Hit Power': 14, 'Pursuit': 12,
                'Power Move': 9, 'Speed': 5,
            },
        },

        'DT': {
            'Power Rusher': {
                'Awareness': 13, 'Strength': 18, 'Block Shedding': 17,
                'Tackling': 15, 'Hit Power': 13, 'Power Move': 12,
                'Pursuit': 8, 'Finesse Move': 4,
            },
            'Speed Rusher': {
                'Awareness': 12, 'Strength': 15, 'Power Move': 16,
                'Finesse Move': 15, 'Block Shedding': 14,
                'Pursuit': 10, 'Tackling': 9, 'Speed': 9,
            },
            'Nose Tackle': {
                'Awareness': 14, 'Strength': 19, 'Block Shedding': 17,
                'Tackling': 15, 'Hit Power': 13, 'Power Move': 10,
                'Pursuit': 8, 'Speed': 4,
            },
        },

        'OLB': {
            'Run Stopper': {
                'Awareness': 13, 'Strength': 15, 'Tackling': 17,
                'Hit Power': 14, 'Block Shedding': 14,
                'Pursuit': 12, 'Power Move': 9, 'Speed': 6,
            },
            'Coverage': {
                'Awareness': 15, 'Speed': 13, 'Man Coverage': 15,
                'Zone Coverage': 14, 'Play Rec': 13,
                'Catching': 9, 'Agility': 8, 'Tackling': 7,
                'Press': 6,
            },
        },

        'MLB': {
            'Field General': {
                'Awareness': 20, 'Play Rec': 16, 'Zone Coverage': 13,
                'Tackling': 13, 'Pursuit': 11, 'Man Coverage': 9,
                'Hit Power': 8, 'Block Shedding': 6, 'Speed': 4,
            },
            'Run Stopper': {
                'Awareness': 14, 'Tackling': 18, 'Strength': 14,
                'Hit Power': 14, 'Block Shedding': 13,
                'Pursuit': 12, 'Play Rec': 9, 'Speed': 6,
            },
            'Coverage': {
                'Awareness': 16, 'Man Coverage': 15, 'Zone Coverage': 15,
                'Play Rec': 14, 'Speed': 12, 'Catching': 9,
                'Agility': 8, 'Tackling': 7, 'Press': 4,
            },
        },

        'CB': {
            'Man To Man': {
                'Awareness': 14, 'Speed': 16, 'Man Coverage': 18,
                'Press': 13, 'Catching': 10, 'Agility': 10,
                'Play Rec': 9, 'Acceleration': 7, 'Zone Coverage': 3,
            },
            'Zone CB': {
                'Awareness': 15, 'Speed': 13, 'Zone Coverage': 18,
                'Play Rec': 15, 'Catching': 10, 'Man Coverage': 10,
                'Agility': 9, 'Press': 5, 'Acceleration': 5,
            },
            'Slot': {
                'Awareness': 15, 'Agility': 15, 'Speed': 13,
                'Man Coverage': 13, 'Zone Coverage': 12,
                'Play Rec': 11, 'Catching': 9, 'Press': 7,
                'Acceleration': 5,
            },
        },

        'FS': {
            'Run Support': {
                'Awareness': 13, 'Tackling': 18, 'Hit Power': 16,
                'Strength': 13, 'Pursuit': 12, 'Block Shedding': 10,
                'Zone Coverage': 8, 'Speed': 7, 'Play Rec': 3,
            },
            'Zone Safety': {
                'Awareness': 16, 'Zone Coverage': 16, 'Man Coverage': 14,
                'Play Rec': 14, 'Speed': 12, 'Catching': 10,
                'Agility': 8, 'Tackling': 6, 'Press': 4,
            },
            'Hybrid': {
                'Awareness': 14, 'Speed': 13, 'Zone Coverage': 13,
                'Tackling': 12, 'Hit Power': 12, 'Play Rec': 11,
                'Man Coverage': 10, 'Catching': 8, 'Pursuit': 7,
            },
        },

        'SS': {
            'Run Support': {
                'Awareness': 13, 'Tackling': 18, 'Hit Power': 16,
                'Strength': 13, 'Pursuit': 12, 'Block Shedding': 10,
                'Zone Coverage': 8, 'Speed': 7, 'Play Rec': 3,
            },
            'Zone Safety': {
                'Awareness': 15, 'Zone Coverage': 15, 'Man Coverage': 14,
                'Play Rec': 13, 'Speed': 13, 'Catching': 10,
                'Tackling': 8, 'Hit Power': 7, 'Press': 5,
            },
            'Hybrid': {
                'Awareness': 14, 'Tackling': 14, 'Hit Power': 13,
                'Zone Coverage': 12, 'Speed': 12, 'Man Coverage': 10,
                'Play Rec': 10, 'Pursuit': 8, 'Block Shedding': 7,
            },
        },

        'K': {
            'Power': {
                'Awareness': 12, 'Kick Power': 55, 'Kick Accuracy': 33,
            },
            'Accuracy': {
                'Awareness': 14, 'Kick Accuracy': 52, 'Kick Power': 34,
            },
        },

        'P': {
            'Power': {
                'Awareness': 12, 'Kick Power': 55, 'Kick Accuracy': 33,
            },
            'Accuracy': {
                'Awareness': 14, 'Kick Accuracy': 52, 'Kick Power': 34,
            },
        },
    }

    # ---- Draft outcome probabilities ----------------------------------------
    OUTCOME_PROBS = {
        '1st Round': {'GENERATIONAL': 0.10, 'Standard': 0.75, 'BUST': 0.15},
        '2nd Round': {'GENERATIONAL': 0.04, 'Standard': 0.76, 'BUST': 0.15, 'SLEEPER': 0.05},
        '3rd Round': {'Standard': 0.70, 'BUST': 0.12, 'SLEEPER': 0.18},
        '4th Round': {'Standard': 0.65, 'BUST': 0.12, 'SLEEPER': 0.18, 'GEM': 0.05},
        '5th Round': {'Standard': 0.60, 'BUST': 0.10, 'SLEEPER': 0.22, 'GEM': 0.08},
        '6th Round': {'Standard': 0.55, 'BUST': 0.10, 'SLEEPER': 0.25, 'GEM': 0.10},
        '7th Round': {'Standard': 0.50, 'BUST': 0.08, 'SLEEPER': 0.30, 'GEM': 0.12},
        'UDFA':      {'Standard': 0.55, 'BUST': 0.05, 'SLEEPER': 0.30, 'GEM': 0.10},
    }

    # Round ranges: (first_pick, last_pick)
    ROUND_RANGES = {
        '1st Round': (1, 32),   '2nd Round': (33, 64),
        '3rd Round': (65, 96),  '4th Round': (97, 128),
        '5th Round': (129, 160),'6th Round': (161, 192),
        '7th Round': (193, 224),'UDFA': (225, 257),
    }

    # Pro Tax: athletic vs positional attribute scaling
    # is_athletic=True means speed/acc/agi/str/jumping (retained more)
    # is_athletic=False means positional skills (taxed more heavily)
    ATHLETIC_RETENTION  = 0.98   # base for speed/agility/strength type stats
    SKILL_RETENTION     = 0.90   # base for positional skills (QB accuracy, coverage, etc.)
    ELITE_SPEED_FLOOR   = 0.98   # if college speed ≥ 95, use this as minimum retention
    SKILL_ELITE_BOOST   = 0.08   # extra retention for elite (96+) positional skills

    def __init__(self, db=None, madden_version='Madden 26', cfb_version='CFB 26'):
        self.db = db
        self.madden_version = madden_version
        self.cfb_version = cfb_version
        self.learned_offsets = {}
        # New configurable conversion settings
        self.conversion_settings = {
            'retention': {
                'athletic': 0.98,
                'skill': 0.90
            },
            'boosts': {
                'primary': 8,
                'secondary': 4,
                'penalty': -6
            },
            'draft': {
                'max_ovr': 89,
                'bust_count': 15,
                'sleepers_per_round': 2,
                'busts_per_round_1_3': 3,
                'pro_readiness': 3.5
            },
            'adjustments': {
                'global_nerf': 0.0,    # Flat points subtracted from ALL converted ratings
                'input_nerf': 1.0,     # Flat points subtracted from ratings entered by user
                'positional': {},      # e.g. {'QB': {'Throw Power': 2}}
                'archetype': {},       # e.g. {'Strong Arm': {'Deep Acc': 3}}
                'individual': {}       # e.g. {'Speed': -1}
            },
            'ovr_formulas': {}         # e.g. {'QB': {'Strong Arm': {'Awareness': 20, ...}}}
        }
        if self.db:
            self._load_learned_weights()
        
        # Ensure draft config exists for safe access elsewhere
        if 'draft' not in self.conversion_settings:
            self.conversion_settings['draft'] = {
                'max_ovr': 89, 
                'bust_count': 15,
                'sleepers_per_round': 2,
                'busts_per_round_1_3': 3,
                'pro_readiness': 3.5
            }
        else:
            if 'max_ovr' not in self.conversion_settings['draft'] or self.conversion_settings['draft']['max_ovr'] < 89:
                self.conversion_settings['draft']['max_ovr'] = 89
            if 'sleepers_per_round' not in self.conversion_settings['draft']:
                self.conversion_settings['draft']['sleepers_per_round'] = 2
            if 'busts_per_round_1_3' not in self.conversion_settings['draft']:
                self.conversion_settings['draft']['busts_per_round_1_3'] = 3
            if 'pro_readiness' not in self.conversion_settings['draft'] or self.conversion_settings['draft']['pro_readiness'] < 3.5:
                self.conversion_settings['draft']['pro_readiness'] = 3.5
        if 'adjustments' not in self.conversion_settings:
            self.conversion_settings['adjustments'] = {
                'global_nerf': 0.0, 'input_nerf': 1.0, 
                'positional': {}, 'archetype': {}, 'individual': {}
            }
        else:
            if 'input_nerf' not in self.conversion_settings['adjustments']:
                self.conversion_settings['adjustments']['input_nerf'] = 1.0
        if 'ovr_formulas' not in self.conversion_settings:
            self.conversion_settings['ovr_formulas'] = {}

    def _load_learned_weights(self):
        if self.db:
            # Note: Weights are currently stored in a shared table 'learned_weights'.
            # If they become version-specific, they should be queried with game_version too.
            # For now, we continue to load all global learned offsets.
            self.learned_offsets = self.db.get_learned_weights()

    def learn_from_feedback(self, pos, actual_attrs, player_data, actual_archetype_ovrs=None, version='Madden 26'):
        if pos not in self.learned_offsets:
            self.learned_offsets[pos] = {}
        
        predicted_attrs = json.loads(player_data.get('attrs_json', '{}'))
        player_id = player_data.get('id')
        dev_trait = player_data.get('dev_trait', 'Normal')
        
        # 1. Learn from individual attributes
        for attr, actual_val in actual_attrs.items():
            pred_val = predicted_attrs.get(attr, 60)
            
            # Save to raw history for long-term data collection
            if self.db:
                self.db.add_feedback_entry(player_id, pos, attr, pred_val, actual_val, version)
            
            # Update the living offset
            if self.db:
                history = self.db.get_feedback_history(pos, attr, version)
                if history:
                    diffs = [h['actual_val'] - h['predicted_val'] for h in history]
                    self.learned_offsets[pos][attr] = sum(diffs) / len(diffs)
                else:
                    diff = actual_val - pred_val
                    current_offset = self.learned_offsets[pos].get(attr, 0.0)
                    self.learned_offsets[pos][attr] = current_offset + (diff * 0.2)
            else:
                diff = actual_val - pred_val
                current_offset = self.learned_offsets[pos].get(attr, 0.0)
                self.learned_offsets[pos][attr] = current_offset + (diff * 0.2)

        # 2. Save archetype OVR feedback if provided
        if actual_archetype_ovrs and self.db:
            # We need to calculate what our engine predicts for each archetype
            # using the attributes we converted (predicted_attrs)
            norm = pos
            for alias, base in [
                ('LE', 'DE'), ('RE', 'DE'), ('LOLB', 'OLB'), ('ROLB', 'OLB'),
                ('WILL', 'OLB'), ('SAM', 'OLB'), ('MIKE', 'MLB'),
            ]:
                if pos == alias:
                    norm = base
                    break

            formulas = self.ARCHETYPE_FORMULAS.get(norm, {})
            
            for arch_name, actual_ovr in actual_archetype_ovrs.items():
                weights = formulas.get(arch_name)
                if not weights:
                    continue
                
                # Calculate predicted OVR for this specific archetype
                pred_ovr = self._calculate_single_archetype_ovr(predicted_attrs, weights, dev_trait)
                
                self.db.add_archetype_ovr_feedback(player_id, pos, arch_name, pred_ovr, actual_ovr, version)

    def _calculate_single_archetype_ovr(self, attrs, weights, dev_trait):
        """Helper to calculate OVR for a specific archetype without taking the max."""
        OVR_EXCLUDED = {'Injury', 'Toughness', 'Stamina'}
        
        total_w = sum(weights.values())
        raw_score = sum(
            attrs.get(attr, 50) * (w / total_w)
            for attr, w in weights.items()
            if attr not in OVR_EXCLUDED
        )

        awr_val = attrs.get('Awareness', 50)
        awr_multiplier = 0.25 + 0.75 * (awr_val / 99.0)
        gated = raw_score * awr_multiplier
        
        # Rookie adjustment
        gated -= 4
        
        # Dev trait cap
        caps = {'Normal': 76, 'Star': 80, 'Superstar': 84, 'X-Factor': 89}
        cap = caps.get(dev_trait, 75)
        
        return max(12, min(int(gated), cap))

    def determine_draft_outcome(self, proj_round, draft_rank=0):
        probs = copy.deepcopy(self.OUTCOME_PROBS.get(proj_round, self.OUTCOME_PROBS['UDFA']))
        
        # If we have a specific draft rank (e.g. 1-10), boost GENERATIONAL/Standard chances
        if proj_round == '1st Round' and 1 <= draft_rank <= 10:
            probs['GENERATIONAL'] = min(0.40, probs.get('GENERATIONAL', 0.10) + 0.15)
            # Rebalance
            others = [k for k in probs if k != 'GENERATIONAL']
            total_others = sum(probs[k] for k in others)
            diff = 0.15
            if total_others > 0:
                for k in others:
                    probs[k] = max(0.01, probs[k] - (diff * (probs[k] / total_others)))
        
        # Adjust bust probability based on user settings
        d_cfg = self.conversion_settings.get('draft', {})
        custom_bust_pct = d_cfg.get('bust_count', 15)
        sleepers_per_round = d_cfg.get('sleepers_per_round', 2)
        busts_per_round_1_3 = d_cfg.get('busts_per_round_1_3', 3)
        
        # 1. Handle Sleeper Adjustment (Rounds 2-7 + UDFA)
        if proj_round != '1st Round' and 'SLEEPER' in probs:
            # We assume ~32 players per round. 
            # If user wants 2 sleepers per round, that's 2/32 = 0.0625 prob.
            # Default in 2nd round is 0.05, 3rd is 0.18, etc.
            new_sleeper_prob = sleepers_per_round / 32.0
            old_sleeper = probs['SLEEPER']
            diff = new_sleeper_prob - old_sleeper
            probs['SLEEPER'] = new_sleeper_prob
            
            # Rebalance
            others = [k for k in probs if k != 'SLEEPER']
            total_others = sum(probs[k] for k in others)
            if total_others > 0:
                for k in others:
                    probs[k] = max(0.01, probs[k] - (diff * (probs[k] / total_others)))

        # 2. Handle Bust Adjustment for 1st 3 Rounds
        is_early_round = proj_round in ['1st Round', '2nd Round', '3rd Round']
        if is_early_round and 'BUST' in probs:
            new_bust_prob = busts_per_round_1_3 / 32.0
            old_bust = probs['BUST']
            diff = new_bust_prob - old_bust
            probs['BUST'] = new_bust_prob
            
            # Rebalance
            others = [k for k in probs if k != 'BUST']
            total_others = sum(probs[k] for k in others)
            if total_others > 0:
                for k in others:
                    probs[k] = max(0.01, probs[k] - (diff * (probs[k] / total_others)))
        
        # 3. Handle Global Bust Intensity (applied after specific round adjustments if not early round)
        elif 'BUST' in probs:
            scale = custom_bust_pct / 15.0 if 15.0 > 0 else 1.0
            old_bust = probs['BUST']
            new_bust = min(0.9, old_bust * scale)
            diff = new_bust - old_bust
            probs['BUST'] = new_bust
            
            # Reduce others proportionally
            others = [k for k in probs if k != 'BUST']
            total_others = sum(probs[k] for k in others)
            if total_others > 0:
                for k in others:
                    probs[k] = max(0.01, probs[k] - (diff * (probs[k] / total_others)))

        outcomes = list(probs.keys())
        weights  = list(probs.values())
        return random.choices(outcomes, weights=weights)[0]

    def generate_dev_trait(self, outcome):
        if outcome == 'GENERATIONAL': return 'X-Factor'
        if outcome == 'GEM':          return 'Superstar'
        if outcome == 'SLEEPER':      return random.choice(['Star', 'Superstar'])
        if outcome == 'BUST':         return 'Normal'
        # Standard — weighted normal distribution
        return random.choices(['Normal', 'Star', 'Superstar'], weights=[68, 26, 6])[0]

    def calculate_age(self, class_str):
        c = class_str.upper()
        base = 21
        if 'FR' in c: base = 19
        elif 'SO' in c: base = 20
        elif 'JR' in c: base = 21
        elif 'SR' in c: base = 22
        elif 'GRAD' in c: base = 23
        if 'RS' in c: base += 1
        return base

    def apply_pro_tax(self, val, outcome, is_athletic, age, college_ovr, attr_name=None, pos=None, cfb_arch=None):
        """Convert a single CFB attribute to its Madden equivalent."""
        try:
            v = float(val)
        except (ValueError, TypeError):
            v = 70.0

        is_elite_skill  = v >= 96
        is_elite_player = college_ovr >= 96

        retention_cfg = self.conversion_settings.get('retention', {})
        
        if is_athletic:
            retention = retention_cfg.get('athletic', self.ATHLETIC_RETENTION)
            # Elite athletes retain more speed — 99 spd in college → ~94-96 in NFL
            if is_elite_skill:
                retention = max(retention, self.ELITE_SPEED_FLOOR)
            if is_elite_player:
                retention += 0.01
        else:
            retention = retention_cfg.get('skill', self.SKILL_RETENTION)
            if is_elite_skill:
                retention += self.SKILL_ELITE_BOOST
            if is_elite_player:
                retention += 0.04
            # Age bonus: older players are more NFL-ready
            age_bonus = (age - 20) * 0.012
            retention += age_bonus

        # Outcome modifiers
        mods = {'BUST': -0.10, 'GENERATIONAL': 0.07, 'GEM': 0.05, 'SLEEPER': 0.03}
        retention += mods.get(outcome, 0.0)

        result = v * retention
        
        # Apply learned offset if available
        if pos and attr_name and pos in self.learned_offsets:
            result += self.learned_offsets[pos].get(attr_name, 0.0)

        # Apply User Custom Adjustments
        adj = self.conversion_settings.get('adjustments', {})
        
        # 1. Global Nerf
        result -= adj.get('global_nerf', 0.0)
        
        # 2. Pro Readiness Boost
        result += self.conversion_settings.get('draft', {}).get('pro_readiness', 0.0)
        
        # 3. Individual Rating Adjustment
        if attr_name:
            result += adj.get('individual', {}).get(attr_name, 0.0)
            
        # 3. Positional Adjustment
        if pos and attr_name:
            result += adj.get('positional', {}).get(pos, {}).get(attr_name, 0.0)
            
        # 4. Archetype Adjustment
        if cfb_arch and attr_name:
            result += adj.get('archetype', {}).get(cfb_arch, {}).get(attr_name, 0.0)

        result += random.randint(-2, 2)
        cap = 99 if outcome == 'GENERATIONAL' else 96
        return max(60, min(int(result), cap))

    def generate_full_attributes(self, pos, cfb_archetype, cfb_inputs,
                                 outcome, age, college_ovr):
        """
        Take the user-entered CFB key attributes and expand them into
        a full Madden 26 attribute dictionary for the position.
        Also generates Change of Direction and Toughness for all positions.
        """
        madden_attrs = MADDEN_ATTRIBUTES.get(pos, MADDEN_ATTRIBUTES.get('HB'))
        result = {}

        # User-input nerfing
        adj = self.conversion_settings.get('adjustments', {})
        input_nerf = adj.get('input_nerf', 0.0)
        
        nerfed_inputs = {}
        for k, v in cfb_inputs.items():
            if isinstance(v, (int, float)):
                nerfed_inputs[k] = v - input_nerf
            else:
                nerfed_inputs[k] = v

        # Athletic attrs — convert directly from input if supplied
        athletic_keys = {'Speed', 'Acceleration', 'Agility', 'Strength', 'Jumping'}

        for attr in madden_attrs:
            raw = nerfed_inputs.get(attr)

            if attr in athletic_keys:
                if raw is not None:
                    result[attr] = self.apply_pro_tax(raw, outcome, True, age, college_ovr, attr, pos, cfb_archetype)
                else:
                    # Estimate from nearby athletic attributes
                    base = nerfed_inputs.get('Speed', nerfed_inputs.get('Acceleration', 75))
                    result[attr] = self.apply_pro_tax(base * 0.95, outcome, True, age, college_ovr, attr, pos, cfb_archetype)

            elif attr == 'Stamina':
                result[attr] = random.randint(80, 95)

            elif attr == 'Injury':
                result[attr] = random.randint(75, 93)

            elif attr == 'Awareness':
                raw_awr = nerfed_inputs.get('Awareness', 60)
                converted = self.apply_pro_tax(raw_awr, outcome, False, age, college_ovr, attr, pos, cfb_archetype)
                # Rookies lose awareness adjusting to NFL system
                result[attr] = max(55, int(converted * 0.88))

            else:
                # Positional skill — convert from input or generate
                if raw is not None:
                    result[attr] = self.apply_pro_tax(raw, outcome, False, age, college_ovr, attr, pos, cfb_archetype)
                else:
                    # Infer from archetype: primary attrs get higher base
                    base = self._infer_base(attr, cfb_archetype, nerfed_inputs, pos)
                    # Add some randomness to inferred base before pro tax
                    base += random.randint(-4, 4)
                    result[attr] = self.apply_pro_tax(base, outcome, False, age, college_ovr, attr, pos, cfb_archetype)

        # --- Generate universal extra attributes ---

        # Change of Direction: derived from Agility (±2 random variance)
        agi = result.get('Agility')
        if agi is None:
            raw_agi = nerfed_inputs.get('Agility', nerfed_inputs.get('Speed', 75))
            agi = self.apply_pro_tax(raw_agi, outcome, True, age, college_ovr, 'Agility', pos, cfb_archetype)
        result['Change of Direction'] = max(60, min(99, agi + random.randint(-2, 2)))

        # Toughness: independent from positional skill, slightly age-boosted
        tgh_base = random.randint(72, 92)
        tgh_base += (age - 20) * 1  # older players slightly tougher
        outcome_mods = {'BUST': -4, 'GENERATIONAL': 3, 'GEM': 2}
        tgh_base += outcome_mods.get(outcome, 0)
        result['Toughness'] = max(60, min(99, tgh_base))

        # Kick Return: for relevant positions, infer from Speed/Agility
        if 'Kick Return' in result:
            spd = result.get('Speed', 75)
            agi_val = result.get('Agility', 75)
            kr_base = int((spd * 0.6 + agi_val * 0.4))
            result['Kick Return'] = self.apply_pro_tax(kr_base, outcome, True, age, college_ovr, 'Kick Return', pos, cfb_archetype)

        return result

    def build_abbreviated_attrs(self, pos, attrs, ovr):
        """
        Convert the full attribute dict + OVR into the abbreviated
        Madden stat block (SPD, ACC, AGI, COD, …, INJ, LS).
        Attributes not applicable to this position are set to a default of 50.
        """
        abbrev_out = {'OVR': ovr}
        for abbr, full_name in MADDEN_ATTR_ABBREV.items():
            if abbr == 'OVR':
                continue
            if full_name in attrs:
                abbrev_out[abbr] = attrs[full_name]
            elif full_name == 'Long Snapper':
                # Only real LS players get a meaningful rating; others get 50
                abbrev_out[abbr] = 50
            else:
                # Attribute not generated for this position — use 50 as placeholder
                abbrev_out[abbr] = 50
        return abbrev_out

    def _infer_base(self, attr, cfb_archetype, cfb_inputs, pos):
        """
        For attributes not directly entered by the user, infer a reasonable
        base value from the archetype and related inputs.
        """
        # Pull the average of all entered positional skills as a baseline
        positional_vals = [v for k, v in cfb_inputs.items()
                           if k not in {'Speed','Acceleration','Agility','Strength',
                                        'Jumping','Awareness','Stamina','Injury'}
                           and isinstance(v, (int, float))]
        avg_skill = sum(positional_vals) / len(positional_vals) if positional_vals else 72

        # Archetype-based attribute group boosts
        boost_cfg = self.conversion_settings.get('boosts', {})
        primary_boost  =  boost_cfg.get('primary', 8)
        secondary_boost = boost_cfg.get('secondary', 4)
        penalty        = boost_cfg.get('penalty', -6)

        archetype_primary = {
            'Strong Arm':       ['Throw Power', 'Med Acc', 'Deep Acc'],
            'Field General':    ['Short Acc', 'Med Acc', 'Deep Acc'],
            'Scrambler':        ['Break Sack', 'Throw on Run', 'Short Acc'],
            'Improviser':       ['Deep Acc', 'Throw on Run', 'Throw Under Pressure'],
            'Elusive Back':     ['Elusiveness', 'Juke Move', 'Spin Move'],
            'Power Back':       ['Trucking', 'Break Tackle', 'Stiff Arm'],
            'Receiving Back':   ['Catching', 'Release', 'Short Route'],
            'Utility':          ['Catching', 'Carrying', 'Short Route'],
            'Blocking FB':      ['Impact Block', 'Lead Block', 'Run Block'],
            'Playmaker':        ['Short Route', 'Med Route', 'Deep Route', 'Release'],
            'Deep Threat':      ['Deep Route', 'Spec Catch', 'Release'],
            'Physical':         ['Catch in Traffic', 'Spec Catch', 'Short Route'],
            'Slot':             ['Short Route', 'Med Route', 'Agility', 'Release'],
            'Receiving':        ['Catching', 'Short Route', 'Med Route', 'Release'],
            'Vertical Threat':  ['Catching', 'Short Route', 'Med Route', 'Release'],
            'Blocking TE':      ['Run Block', 'Run Block Power', 'Lead Block',
                                 'Pass Block', 'Impact Block'],
            'Blocking':         ['Run Block', 'Run Block Power', 'Lead Block',
                                 'Pass Block', 'Impact Block'],
            'Possession':       ['Catching', 'Run Block', 'Short Route', 'Lead Block'],
            'Pass Protector':   ['Pass Block', 'Pass Block Power', 'Pass Block Finesse'],
            'Power':            ['Run Block Power', 'Run Block', 'Pass Block Power'],
            'Agile':            ['Run Block Finesse', 'Pass Block Finesse', 'Impact Block'],
            'Nose Tackle':      ['Block Shedding', 'Play Rec', 'Tackling'],
            'Speed Rusher':     ['Finesse Move', 'Pursuit', 'Play Rec'],
            'Power Rusher':     ['Power Move', 'Play Rec', 'Tackling'],
            'Pass Rusher':      ['Power Move', 'Play Rec', 'Tackling'],
            'Run Stopper':      ['Tackling', 'Block Shedding', 'Pursuit'],
            'Run Stuffer':      ['Tackling', 'Block Shedding', 'Hit Power'],
            'Coverage':         ['Man Coverage', 'Zone Coverage', 'Play Rec', 'Catching'],
            'Field General MLB':    ['Play Rec', 'Awareness', 'Tackling', 'Zone Coverage'],
            'Man To Man':       ['Man Coverage', 'Press', 'Jumping'],
            'Zone CB':          ['Zone Coverage', 'Play Rec', 'Press'],
            'Man Cover':        ['Man Coverage', 'Press', 'Jumping'],
            'Zone Cover':       ['Zone Coverage', 'Play Rec', 'Press'],
            'Slot CB':          ['Play Rec', 'Man Coverage', 'Tackling'],
            'Zone Safety':      ['Zone Coverage', 'Play Rec', 'Pursuit'],
            'Zone':             ['Zone Coverage', 'Play Rec', 'Pursuit'],
            'Run Support':      ['Tackling', 'Hit Power', 'Pursuit'],
            'Hybrid':           ['Tackling', 'Zone Coverage', 'Man Coverage', 'Pursuit'],
            'Power Kicker':     ['Kick Power', 'Kick Accuracy'],
            'Accuracy Kicker':  ['Kick Accuracy', 'Kick Power'],
            'Power Punter':     ['Kick Power', 'Kick Accuracy'],
            'Accuracy Punter':  ['Kick Accuracy', 'Kick Power'],
            'Accuracy':         ['Kick Accuracy', 'Kick Power'],
        }

        # Get Madden archetype for lookup
        madden_arch = CFB_TO_MADDEN_ARCHETYPE.get(cfb_archetype, 'Balanced')
        
        if isinstance(madden_arch, list):
            primaries = []
            for arch in madden_arch:
                primaries.extend(archetype_primary.get(arch, []))
        else:
            primaries = archetype_primary.get(madden_arch, [])

        if attr in primaries:
            return min(99, avg_skill + primary_boost)
        elif attr in ['Tackling', 'Pursuit', 'Play Rec', 'Awareness']:
            return min(99, avg_skill + secondary_boost)
        else:
            return max(60, avg_skill + penalty)

    def calculate_ovr(self, pos, attrs, dev_trait):
        """
        Calculate Madden 26 OVR using archetype-based weighting formulas.

        Rules mirroring the real Madden 26 engine:
          - OVR is calculated for EVERY archetype available to the position.
          - The player's displayed OVR = the highest raw score across all archetypes.
          - AWR acts as a heavy gatekeeper multiplier (low AWR tanks OVR).
          - INJ, TGH, and STA are completely excluded from OVR math.
          - Internal raw score is wider than 1-99; visible result is clamped to 12-99.
          - Dev trait applies a post-calc rookie ceiling cap.
        """

        # Attributes excluded from all OVR calculations (gameplay/franchise only)
        OVR_EXCLUDED = {'Injury', 'Toughness', 'Stamina'}

        def _get(attr):
            """Return attribute value, excluding OVR-ineligible stats."""
            if attr in OVR_EXCLUDED:
                return None
            return attrs.get(attr, 50)

        awr = _get('Awareness') or 50

        # ----------------------------------------------------------------
        # ARCHETYPE FORMULA DEFINITIONS
        # Each entry is a dict of { attr_name: weight }.
        # Weights represent the relative multiplier (they are normalised).
        # AWR is injected into every formula as a mandatory heavy weight.
        # ----------------------------------------------------------------

        # Alias normalisation
        norm = pos
        for alias, base in [
            ('LE', 'DE'), ('RE', 'DE'),
            ('OT', 'OT'), ('G', 'G'), ('C', 'C'),
            ('FB', 'FB'),
            ('LOLB', 'OLB'), ('ROLB', 'OLB'),
            ('WILL', 'OLB'), ('SAM', 'OLB'),
            ('MIKE', 'MLB'),
        ]:
            if pos == alias:
                norm = base
                break

        # Per-position archetype formulas
        # Format: { 'Archetype Label': { 'Attribute': weight, ... } }
        ARCHETYPE_FORMULAS = {

            'QB': {
                'Strong Arm': {
                    'Awareness': 18, 'Throw Power': 15, 'Short Acc': 10,
                    'Med Acc': 13, 'Deep Acc': 14, 'Throw Under Pressure': 10,
                    'Play Action': 8, 'Break Sack': 6, 'Throw on Run': 4,
                    'Speed': 2,
                },
                'Field General QB': {
                    'Awareness': 14, 'Speed': 9, 'Throw on Run': 9,
                    'Short Acc': 11, 'Med Acc': 10, 'Acceleration': 8,
                    'Break Sack': 8, 'Agility': 7, 'Throw Power': 9,
                    'Deep Acc': 9,
                },
                'Scrambler': {
                    'Awareness': 12, 'Speed': 16, 'Acceleration': 13,
                    'Agility': 12, 'Throw on Run': 11, 'Break Sack': 10,
                    'Juke Move': 8, 'Short Acc': 8, 'Med Acc': 6,
                    'Carrying': 4,
                },
                'Improviser': {
                    'Awareness': 13, 'Throw on Run': 14, 'Speed': 11,
                    'Break Sack': 12, 'Short Acc': 10, 'Med Acc': 9,
                    'Agility': 9, 'Juke Move': 8, 'Throw Power': 8,
                    'Spin Move': 6,
                },
            },

            'HB': {
                'Elusive Back': {
                    'Awareness': 12, 'Speed': 16, 'Agility': 14,
                    'Acceleration': 11, 'Elusiveness': 13, 'Juke Move': 10,
                    'Spin Move': 8, 'BC Vision': 8, 'Carrying': 5,
                    'Break Tackle': 3,
                },
                'Power Back': {
                    'Awareness': 12, 'Strength': 15, 'Trucking': 15,
                    'Break Tackle': 13, 'Stiff Arm': 12, 'Carrying': 10,
                    'Speed': 8, 'BC Vision': 8, 'Acceleration': 7,
                },
                'Receiving Back': {
                    'Awareness': 14, 'Speed': 12, 'Catching': 14,
                    'Catch in Traffic': 12, 'Short Route': 12,
                    'Med Route': 10, 'Agility': 9, 'Pass Block': 8,
                    'Acceleration': 9,
                },
            },

            'FB': {
                'Blocking FB': {
                    'Awareness': 14, 'Strength': 16, 'Lead Block': 18,
                    'Impact Block': 14, 'Run Block': 14, 'Pass Block': 10,
                    'Trucking': 7, 'Carrying': 7,
                },
                'Utility': {
                    'Awareness': 14, 'Catching': 16, 'Catch in Traffic': 14,
                    'Short Route': 12, 'Lead Block': 10, 'Speed': 10,
                    'Pass Block': 9, 'Strength': 8, 'Run Block': 7,
                },
            },

            'WR': {
                'Playmaker': {
                    'Awareness': 14, 'Short Route': 16, 'Med Route': 14,
                    'Deep Route': 12, 'Release': 12, 'Catching': 12,
                    'Catch in Traffic': 8, 'Speed': 7, 'Agility': 5,
                },
                'Deep Threat': {
                    'Awareness': 12, 'Speed': 18, 'Acceleration': 14,
                    'Deep Route': 14, 'Spec Catch': 12, 'Release': 10,
                    'Catching': 10, 'Jumping': 6, 'Agility': 4,
                },
                'Physical': {
                    'Awareness': 12, 'Catching': 14, 'Catch in Traffic': 16,
                    'Spec Catch': 14, 'Strength': 12, 'Jumping': 10,
                    'Short Route': 9, 'Speed': 8, 'Med Route': 5,
                },
                'Slot': {
                    'Awareness': 14, 'Agility': 14, 'Short Route': 14,
                    'Med Route': 13, 'Release': 12, 'Catching': 10,
                    'Catch in Traffic': 9, 'Speed': 8, 'Acceleration': 6,
                },
            },

            'TE': {
                'Vertical Threat': {
                    'Awareness': 13, 'Catching': 16, 'Short Route': 14,
                    'Med Route': 12, 'Catch in Traffic': 12, 'Release': 10,
                    'Speed': 9, 'Spec Catch': 8, 'Deep Route': 6,
                },
                'Blocking TE': {
                    'Awareness': 13, 'Strength': 16, 'Run Block': 15,
                    'Lead Block': 14, 'Impact Block': 13, 'Pass Block': 12,
                    'Run Block Power': 9, 'Run Block Finesse': 8,
                },
                'Possession': {
                    'Awareness': 13, 'Catching': 13, 'Run Block': 12,
                    'Short Route': 12, 'Lead Block': 11, 'Strength': 10,
                    'Pass Block': 9, 'Med Route': 9, 'Speed': 8,
                    'Catch in Traffic': 8, 'Impact Block': 5,
                },
            },

            'OT': {
                'Pass Protector': {
                    'Awareness': 15, 'Strength': 14, 'Pass Block': 18,
                    'Pass Block Power': 16, 'Pass Block Finesse': 14,
                    'Agility': 8, 'Run Block': 8, 'Impact Block': 7,
                },
                'Power': {
                    'Awareness': 14, 'Strength': 18, 'Run Block': 17,
                    'Run Block Power': 16, 'Impact Block': 13,
                    'Pass Block': 9, 'Run Block Finesse': 8, 'Agility': 5,
                },
                'Agile': {
                    'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                    'Run Block': 13, 'Pass Block Power': 8,
                    'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                    'Agility': 9, 'Pass Block Finesse': 14,
                },
            },

            'G': {
                'Pass Protector': {
                    'Awareness': 15, 'Strength': 14, 'Pass Block': 18,
                    'Pass Block Power': 16, 'Pass Block Finesse': 14,
                    'Agility': 8, 'Run Block': 8, 'Impact Block': 7,
                },
                'Power': {
                    'Awareness': 14, 'Strength': 18, 'Run Block': 17,
                    'Run Block Power': 16, 'Impact Block': 13,
                    'Pass Block': 9, 'Run Block Finesse': 8, 'Agility': 5,
                },
                'Agile': {
                    'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                    'Run Block': 13, 'Pass Block Power': 8,
                    'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                    'Agility': 9, 'Pass Block Finesse': 14,
                },
            },

            'C': {
                'Pass Protector': {
                    'Awareness': 16, 'Strength': 13, 'Pass Block': 17,
                    'Pass Block Power': 15, 'Pass Block Finesse': 14,
                    'Agility': 9, 'Run Block': 8, 'Impact Block': 8,
                },
                'Power': {
                    'Awareness': 15, 'Strength': 17, 'Run Block': 16,
                    'Run Block Power': 15, 'Impact Block': 13,
                    'Pass Block': 10, 'Run Block Finesse': 8, 'Agility': 6,
                },
                'Agile': {
                    'Awareness': 15, 'Strength': 13, 'Pass Block': 13,
                    'Run Block': 13, 'Pass Block Power': 8,
                    'Run Block Power': 9, 'Run Block Finesse': 14, 'Impact Block': 10,
                    'Agility': 9, 'Pass Block Finesse': 14,
                },
            },

            'DE': {
                'Speed Rusher': {
                    'Awareness': 12, 'Speed': 16, 'Acceleration': 14,
                    'Finesse Move': 16, 'Block Shedding': 14,
                    'Pursuit': 10, 'Agility': 9, 'Tackling': 5,
                    'Hit Power': 4,
                },
                'Power Rusher': {
                    'Awareness': 12, 'Strength': 16, 'Power Move': 18,
                    'Block Shedding': 16, 'Tackling': 12, 'Hit Power': 10,
                    'Pursuit': 9, 'Speed': 7,
                },
                'Run Stopper': {
                    'Awareness': 13, 'Strength': 15, 'Tackling': 17,
                    'Block Shedding': 15, 'Hit Power': 14, 'Pursuit': 12,
                    'Power Move': 9, 'Speed': 5,
                },
            },

            'DT': {
                'Power Rusher': {
                    'Awareness': 13, 'Strength': 18, 'Block Shedding': 17,
                    'Tackling': 15, 'Hit Power': 13, 'Power Move': 12,
                    'Pursuit': 8, 'Finesse Move': 4,
                },
                'Speed Rusher': {
                    'Awareness': 12, 'Strength': 15, 'Power Move': 16,
                    'Finesse Move': 15, 'Block Shedding': 14,
                    'Pursuit': 10, 'Tackling': 9, 'Speed': 9,
                },
                'Nose Tackle': {
                    'Awareness': 14, 'Strength': 19, 'Block Shedding': 17,
                    'Tackling': 15, 'Hit Power': 13, 'Power Move': 10,
                    'Pursuit': 8, 'Speed': 4,
                },
            },

            'OLB': {
                'Run Stopper': {
                    'Awareness': 13, 'Strength': 15, 'Tackling': 17,
                    'Hit Power': 14, 'Block Shedding': 14,
                    'Pursuit': 12, 'Power Move': 9, 'Speed': 6,
                },
                'Coverage': {
                    'Awareness': 15, 'Speed': 13, 'Man Coverage': 15,
                    'Zone Coverage': 14, 'Play Rec': 13,
                    'Catching': 9, 'Agility': 8, 'Tackling': 7,
                    'Press': 6,
                },
            },

            'MLB': {
                'Field General': {
                    'Awareness': 20, 'Play Rec': 16, 'Zone Coverage': 13,
                    'Tackling': 13, 'Pursuit': 11, 'Man Coverage': 9,
                    'Hit Power': 8, 'Block Shedding': 6, 'Speed': 4,
                },
                'Run Stopper': {
                    'Awareness': 14, 'Tackling': 18, 'Strength': 14,
                    'Hit Power': 14, 'Block Shedding': 13,
                    'Pursuit': 12, 'Play Rec': 9, 'Speed': 6,
                },
                'Coverage': {
                    'Awareness': 16, 'Man Coverage': 15, 'Zone Coverage': 15,
                    'Play Rec': 14, 'Speed': 12, 'Catching': 9,
                    'Agility': 8, 'Tackling': 7, 'Press': 4,
                },
            },

            'CB': {
                'Man To Man': {
                    'Awareness': 14, 'Speed': 16, 'Man Coverage': 18,
                    'Press': 13, 'Catching': 10, 'Agility': 10,
                    'Play Rec': 9, 'Acceleration': 7, 'Zone Coverage': 3,
                },
                'Zone CB': {
                    'Awareness': 15, 'Speed': 13, 'Zone Coverage': 18,
                    'Play Rec': 15, 'Catching': 10, 'Man Coverage': 10,
                    'Agility': 9, 'Press': 5, 'Acceleration': 5,
                },
                'Slot': {
                    'Awareness': 15, 'Agility': 15, 'Speed': 13,
                    'Man Coverage': 13, 'Zone Coverage': 12,
                    'Play Rec': 11, 'Catching': 9, 'Press': 7,
                    'Acceleration': 5,
                },
            },

            'FS': {
                'Run Support': {
                    'Awareness': 13, 'Tackling': 18, 'Hit Power': 16,
                    'Strength': 13, 'Pursuit': 12, 'Block Shedding': 10,
                    'Zone Coverage': 8, 'Speed': 7, 'Play Rec': 3,
                },
                'Zone Safety': {
                    'Awareness': 16, 'Zone Coverage': 16, 'Man Coverage': 14,
                    'Play Rec': 14, 'Speed': 12, 'Catching': 10,
                    'Agility': 8, 'Tackling': 6, 'Press': 4,
                },
                'Hybrid': {
                    'Awareness': 14, 'Speed': 13, 'Zone Coverage': 13,
                    'Tackling': 12, 'Hit Power': 12, 'Play Rec': 11,
                    'Man Coverage': 10, 'Catching': 8, 'Pursuit': 7,
                },
            },

            'SS': {
                'Run Support': {
                    'Awareness': 13, 'Tackling': 18, 'Hit Power': 16,
                    'Strength': 13, 'Pursuit': 12, 'Block Shedding': 10,
                    'Zone Coverage': 8, 'Speed': 7, 'Play Rec': 3,
                },
                'Zone Safety': {
                    'Awareness': 15, 'Zone Coverage': 15, 'Man Coverage': 14,
                    'Play Rec': 13, 'Speed': 13, 'Catching': 10,
                    'Tackling': 8, 'Hit Power': 7, 'Press': 5,
                },
                'Hybrid': {
                    'Awareness': 14, 'Tackling': 14, 'Hit Power': 13,
                    'Zone Coverage': 12, 'Speed': 12, 'Man Coverage': 10,
                    'Play Rec': 10, 'Pursuit': 8, 'Block Shedding': 7,
                },
            },

            'K': {
                'Power': {
                    'Awareness': 12, 'Kick Power': 55, 'Kick Accuracy': 33,
                },
                'Accuracy': {
                    'Awareness': 14, 'Kick Accuracy': 52, 'Kick Power': 34,
                },
            },

            'P': {
                'Power': {
                    'Awareness': 12, 'Kick Power': 55, 'Kick Accuracy': 33,
                },
                'Accuracy': {
                    'Awareness': 14, 'Kick Accuracy': 52, 'Kick Power': 34,
                },
            },
        }

        # Resolve position to formula group
        formula_pos = norm
        # FB uses its own group; OL positions each have their own
        formulas = self.conversion_settings.get('ovr_formulas', {}).get(formula_pos)
        if not formulas:
            formulas = ARCHETYPE_FORMULAS.get(formula_pos)
            
        if not formulas:
            # Fallback: simple weighted average excluding OVR-excluded attrs
            eligible = {k: v for k, v in attrs.items() if k not in OVR_EXCLUDED}
            raw = (sum(eligible.values()) / len(eligible)) if eligible else 60
            raw -= 8
            caps = {'Normal': 73, 'Star': 76, 'Superstar': 79, 'X-Factor': 83}
            return max(12, min(int(raw), caps.get(dev_trait, 73)))

        def _score_archetype(weights: dict) -> float:
            """
            Calculate raw OVR score for one archetype formula.

            AWR gating: OVR is pulled toward 12 when AWR is low.
            The AWR contribution is already baked into the weight dict,
            but we additionally apply an AWR multiplier to simulate the
            'drop to 12 if AWR = 1' behaviour described by the engine.
            """
            total_w = sum(weights.values())
            raw_score = sum(
                attrs.get(attr, 50) * (w / total_w)
                for attr, w in weights.items()
                if attr not in OVR_EXCLUDED
            )

            # AWR gating multiplier: 1.0 at AWR=99, ~0.25 at AWR=1
            # This models the 'drop to floor' behaviour for low AWR
            awr_val = attrs.get('Awareness', 50)
            awr_multiplier = 0.25 + 0.75 * (awr_val / 99.0)
            gated = raw_score * awr_multiplier

            return gated

        # Score every archetype and take the highest (mirrors Madden's logic)
        best_raw = max(_score_archetype(w) for w in formulas.values())

        # Rookie adjustment: rookies haven't translated college skills yet
        best_raw -= 4

        # Dev trait caps the initial rookie OVR ceiling
        caps = {'Normal': 76, 'Star': 80, 'Superstar': 84, 'X-Factor': 89}
        cap = caps.get(dev_trait, 75)

        # Visible clamp: 12 floor (engine minimum), cap ceiling
        final_ovr = max(12, min(int(best_raw), cap))
        
        # User defined global max OVR
        max_ovr_limit = self.conversion_settings.get('draft', {}).get('max_ovr', 99)
        return min(final_ovr, max_ovr_limit)

    def get_school_boost(self, school, proj_round, conference=None):
        """
        Returns a draft position modifier based on school or conference prestige.
        Positive = pick number moved earlier (lower number).
        Also includes a random wild-card so G5 players can slip through as gems.
        """
        # 1. Try Conference boost from settings
        conf_prestige = self.conversion_settings.get('conferences', {})
        conf_boost = 0.0
        if conference and conference in conf_prestige:
            conf_boost = float(conf_prestige[conference])
        
        # 2. Try School boost
        school_boost = SCHOOL_DRAFT_BOOST.get(school, 0.0)
        
        # Use whichever is stronger, or combine?
        # Let's say conference is the baseline, school is a specific modifier.
        # But if conference is missing, we use school as proxy (current behavior).
        if conference and conference in conf_prestige:
            base_boost = conf_boost
            # Small school bonus/penalty within conference? 
            # For now, let's just use the max of them to avoid double-counting if school boost was already high
            base_boost = max(conf_boost, school_boost)
        else:
            base_boost = school_boost

        # Wild-card: any player has a small chance to defy school bias
        # (hidden gem from small school or bust from big school)
        if random.random() < 0.08:  # 8% wild-card chance
            base_boost = random.uniform(-1.0, 2.0)

        # Round context: school matters most in rounds 1-3
        round_scale = {
            '1st Round': 1.0, '2nd Round': 0.9, '3rd Round': 0.7,
            '4th Round': 0.5, '5th Round': 0.3, '6th Round': 0.2,
            '7th Round': 0.1, 'UDFA': 0.0,
        }
        scale = round_scale.get(proj_round, 0.3)
        return base_boost * scale

    def assign_pick_number(self, proj_round, outcome, school, pos, ovr, used_picks, manual_pick=0, awards=None, stats=None, conference=None):
        """
        Assign a pick number within the round based on:
          - OVR rating (higher OVR → earlier picks)
          - Position value (premium positions draft earlier)
          - Outcome tag (GENERATIONAL → top of round, BUST → bottom)
          - School & Conference prestige
          - Awards and Stats (National award, All-American, etc.)
          - Randomness within tier

        Returns a pick number that makes realistic NFL sense.
        """
        if manual_pick > 0:
            return manual_pick
        r_start, r_end = self.ROUND_RANGES.get(proj_round, (225, 257))
        available = [p for p in range(r_start, r_end + 1) if p not in used_picks]

        if not available:
            # Overflow to next round
            for rnd in ['2nd Round', '3rd Round', '4th Round', '5th Round',
                        '6th Round', '7th Round', 'UDFA']:
                s, e = self.ROUND_RANGES.get(rnd, (225, 257))
                overflow = [p for p in range(s, e + 1) if p not in used_picks]
                if overflow:
                    return random.choice(overflow)
            return max(used_picks, default=224) + 1

        # ---- POSITION VALUE TIER ----
        # Premium positions (higher demand) draft earlier in round
        POSITION_VALUE = {
            # Tier 1: QB, Edge, CB (highest priority)
            'QB': 0.95, 'DE': 0.90, 'LE': 0.90, 'RE': 0.90, 'CB': 0.88,
            # Tier 2: WR, LB, Safety
            'WR': 0.80, 'OLB': 0.78, 'LOLB': 0.78, 'ROLB': 0.78,
            'MLB': 0.77, 'WILL': 0.77, 'MIKE': 0.77, 'SAM': 0.77,
            'FS': 0.75, 'SS': 0.75,
            # Tier 3: OL, RB, TE
            'OT': 0.70, 'G': 0.68, 'C': 0.66,
            'HB': 0.65, 'FB': 0.60, 'TE': 0.72,
            # Tier 4: DL, Special
            'DT': 0.62, 'K': 0.50, 'P': 0.45,
        }
        pos_value = POSITION_VALUE.get(pos, 0.65)

        # ---- OVR-BASED TIER PLACEMENT ----
        # Within a round, OVR determines rough percentile
        # High OVR (~85+) → top 25%, Med OVR (70-84) → middle 50%, Low OVR (<70) → bottom 25%
        n = len(available)

        if ovr >= 85:
            # Top-tier prospect: top 25% of available picks
            percentile = 0.25
        elif ovr >= 78:
            # Above-average prospect: upper-middle 25-50%
            percentile = 0.50
        elif ovr >= 70:
            # Average prospect: middle 50-75%
            percentile = 0.75
        else:
            # Below-average prospect: bottom 75%+
            percentile = 0.95

        # ---- AWARDS & STATS MODIFIER ----
        if awards:
            if awards.get('national_award'): percentile -= 0.15
            if awards.get('all_american'): percentile -= 0.10
            if awards.get('conference_award'): percentile -= 0.05
            
            # Additional boost for specific award names
            nat_names_raw = awards.get('national_names', '')
            if isinstance(nat_names_raw, list):
                nat_names_list = [n.lower() for n in nat_names_raw]
            else:
                nat_names_list = [nat_names_raw.lower()] if nat_names_raw else []

            for nat_names in nat_names_list:
                if 'heisman' in nat_names: percentile -= 0.15
                elif 'maxwell' in nat_names: percentile -= 0.12
                elif 'walter camp' in nat_names: percentile -= 0.12
                elif any(x in nat_names for x in ['nagurski', 'bednarik', 'thorpe', 'butkus']): percentile -= 0.10
                elif any(x in nat_names for x in ['o\'brien', 'walker', 'biletnikoff', 'mackey', 'outland', 'rimington']): percentile -= 0.08
                elif any(x in nat_names for x in ['groza', 'guy', 'jet']): percentile -= 0.05
                elif '1st team' in nat_names: percentile -= 0.08
                elif '2nd team' in nat_names: percentile -= 0.04
                elif any(x in nat_names for x in ['award', 'trophy']): percentile -= 0.05
        
        if stats:
            # Calculate a generic "stat score" based on position
            stat_boost = 0
            def to_int(v):
                try: 
                    if isinstance(v, dict): return int(v.get('val') or 0)
                    return int(v or 0)
                except: return 0

            # Get stat value and whether it's career
            def get_stat_info(key):
                s = stats.get(key)
                if isinstance(s, dict):
                    return to_int(s.get('val')), s.get('is_career', False)
                return to_int(s), False

            if pos == 'QB':
                yds, y_career = get_stat_info('pass_yds')
                tds, t_career = get_stat_info('pass_tds')
                # Thresholds: Season (4000/40), Career (10000/80)
                if (not y_career and yds > 4000) or (y_career and yds > 10000): stat_boost += 0.05
                if (not t_career and tds > 40) or (t_career and tds > 80): stat_boost += 0.05
            elif pos in ['HB', 'FB']:
                yds, y_career = get_stat_info('rush_yds')
                tds, t_career = get_stat_info('rush_tds')
                if (not y_career and yds > 1500) or (y_career and yds > 4000): stat_boost += 0.08
            elif pos in ['WR', 'TE']:
                yds, y_career = get_stat_info('rec_yds')
                tds, t_career = get_stat_info('rec_tds')
                if (not y_career and yds > 1200) or (y_career and yds > 3000): stat_boost += 0.08
            else: # Defensive
                tkl, t_career = get_stat_info('tackles')
                sck, s_career = get_stat_info('sacks')
                intc, i_career = get_stat_info('def_int')
                if (not t_career and tkl > 100) or (t_career and tkl > 300): stat_boost += 0.04
                if (not s_career and sck > 10) or (s_career and sck > 25): stat_boost += 0.06
                if (not i_career and intc > 5) or (i_career and intc > 12): stat_boost += 0.06
            
            percentile -= stat_boost

        # ---- OUTCOME TAG MODIFIER ----
        # Adjust percentile based on outcome tag
        outcome_shift = {
            'GENERATIONAL': -0.15,  # Move toward top
            'GEM': -0.10,
            'SLEEPER': 0.05,  # Slight downward bias (found later)
            'BUST': 0.15,  # Move toward bottom
            'Standard': 0.0,
        }
        percentile += outcome_shift.get(outcome, 0.0)
        percentile = max(0.0, min(1.0, percentile))

        # ---- SCHOOL & CONFERENCE PRESTIGE BOOST ----
        # Elite schools or conferences can push prospects slightly earlier in round
        prestige_boost = self.get_school_boost(school, proj_round, conference)
        school_shift = prestige_boost * 0.12  # Each boost point = ~12% shift up
        percentile -= school_shift
        percentile = max(0.0, min(1.0, percentile))

        # ---- POSITION VALUE INFLUENCE ----
        # Premium positions draft earlier: shift percentile downward (lower pick #)
        pos_shift = (1.0 - pos_value) * 0.10  # Higher value = more downward shift
        percentile -= pos_shift
        percentile = max(0.0, min(1.0, percentile))

        # ---- SELECT PICK WITHIN TIER ----
        # Calculate which pick number in the round corresponds to this percentile
        target_index = int(n * percentile)
        target_index = max(0, min(n - 1, target_index))

        # Add random jitter (±2 picks) to avoid perfect ordering
        jitter = random.randint(-2, 2)
        final_index = max(0, min(n - 1, target_index + jitter))

        return available[final_index]

    def sync_external_data(self, collect_draft=True, collect_ratings=True, collect_combine=True):
        """
        Synchronizes external NFL data to improve conversion accuracy.
        In a production environment, this would call real NFL/Madden data APIs or scrapers.
        For this implementation, we provide a robust framework and simulated data gathering.
        """
        import time
        from datetime import datetime
        
        # Simulated data processing delay
        time.sleep(1.5)
        
        results = {
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'draft_count': 0,
            'rating_count': 0,
            'combine_count': 0
        }
        
        if collect_draft:
            # Logic to fetch current NFL standings/draft order
            # This would update self.conversion_settings['draft']['order']
            results['draft_count'] = 32
            
        if collect_ratings:
            # Logic to fetch Madden rookie OVRs for the current year
            # Refines learned_offsets by comparing college stats to pro ratings
            results['rating_count'] = 250
            
        if collect_combine:
            # Logic to fetch combine metrics (40-time, bench, etc.)
            # Refines athletic retention floors and scaling
            results['combine_count'] = 300
            
        # Example of how we might use requests if we had a real endpoint:
        # try:
        #     if HAS_IMG_LIBS:
        #         resp = requests.get("https://api.example.com/nfl/draft/2026", timeout=5)
        #         if resp.status_code == 200:
        #             data = resp.json()
        #             # Process data...
        # except: pass

        return results

    def translate_throwing_style(self, college_motion):
        """
        Translate a CFB 26 QB motion label to a Madden 26 throwing style.
        Returns a specific numbered style string.
        """
        madden_category = CFB_TO_MADDEN_MOTION_MAP.get(
            college_motion, 'Three Quarters'
        )
        options = MADDEN_THROWING_STYLES.get(madden_category, ['Three Quarters 1'])
        return random.choice(options)

    def convert_player(self, raw, used_picks=None):
        """
        Master conversion pipeline.
        raw dict keys:
            draft_year, name, pos, school, class, college_ovr,
            height, weight, jersey, college_jersey, race, handedness (QB only),
            college_motion (QB only), cfb_archetype,
            proj_round, cfb_attrs (dict of entered CFB values)
        Returns a fully populated madden dict.
        """
        if used_picks is None:
            used_picks = set()

        pos = raw['pos']
        proj_round = raw.get('proj_round', 'UDFA')
        college_ovr = int(raw.get('college_ovr', 70))
        school = raw.get('school', '')
        conference = raw.get('conference', '')
        cfb_arch = raw.get('cfb_archetype', 'Balanced')
        madden_arch_raw = CFB_TO_MADDEN_ARCHETYPE.get(cfb_arch, 'Balanced')
        if isinstance(madden_arch_raw, list):
            madden_arch = "/".join(madden_arch_raw)
        else:
            madden_arch = madden_arch_raw

        age = self.calculate_age(raw.get('class', 'JR'))
        draft_rank = raw.get('draft_rank', 0)
        outcome = self.determine_draft_outcome(proj_round, draft_rank)
        
        dev_choice = raw.get('dev_trait_choice', 'Auto')
        if dev_choice == 'Auto':
            dev = raw.get('existing_dev') or self.generate_dev_trait(outcome)
        else:
            dev = dev_choice

        # Weight adjustment
        try:
            weight = int(raw.get('weight', 220))
        except (ValueError, TypeError):
            weight = 220
        
        # Validation for common error cases
        if not raw.get('name'):
            raise ValueError("Player name cannot be empty")
        if not raw.get('pos'):
            raise ValueError("Player position cannot be empty")
        
        if pos not in ('K', 'P', 'QB', 'WR', 'CB', 'FS'):
            weight += random.randint(3, 12)

        # Generate full Madden attributes
        cfb_attrs = raw.get('cfb_attrs', {})
        madden_attrs = self.generate_full_attributes(
            pos, cfb_arch, cfb_attrs, outcome, age, college_ovr
        )

        ovr = self.calculate_ovr(pos, madden_attrs, dev)
        manual_pick = raw.get('pick_number', 0)
        pick = self.assign_pick_number(proj_round, outcome, school, pos, ovr, used_picks, manual_pick, raw.get('awards'), raw.get('stats'), conference)

        # Build abbreviated attribute block (SPD, ACC, AGI, COD, ...)
        abbrev_attrs = self.build_abbreviated_attrs(pos, madden_attrs, ovr)

        # QB-specific
        throwing_style = None
        handedness = raw.get('handedness', 'Right')
        if pos == 'QB':
            col_motion = raw.get('college_motion', 'Default')
            throwing_style = self.translate_throwing_style(col_motion)

        # Equipment
        equip = generate_equipment(pos, raw.get('race', 'Dark African American'))

        return {
            'draft_year': raw['draft_year'],
            'name': raw['name'],
            'pos': pos,
            'madden_archetype': madden_arch,
            'cfb_archetype': cfb_arch,
            'school': school,
            'class': raw.get('class', 'JR'),
            'age': age,
            'height': raw.get('height', "6'0"),
            'weight': weight,
            'jersey':         int(raw.get('jersey') or 0),
            'college_jersey': int(raw.get('college_jersey') or raw.get('jersey') or 0),
            'race': raw.get('race', 'Dark African American'),
            'handedness': handedness,
            'throwing_style': throwing_style,
            'proj_round': proj_round,
            'outcome_tag': outcome,
            'dev_trait': dev,
            'ovr': ovr,
            'attrs': madden_attrs,
            'abbrev_attrs': abbrev_attrs,
            'equipment': equip,
            'college_ovr': college_ovr,
            'pick_number': pick,
            'logo_path': raw.get('logo_path', ''),
            'portrait_path': raw.get('portrait_path', ''),
            'awards': raw.get('awards', {}),
            'stats': raw.get('stats', {}),
            'conference': raw.get('conference', ''),
            'raw_cfb': raw,
        }


# =============================================================================
# SECTION 4: DATABASE MANAGER
# =============================================================================

class DraftDB:
    """SQLite database manager for the draft class."""

    def __init__(self, path=DB_NAME):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        self.conn.executescript("""
                                CREATE TABLE IF NOT EXISTS players
                                (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    draft_year INTEGER NOT NULL,
                                    name TEXT NOT NULL,
                                    pos TEXT NOT NULL,
                                    cfb_archetype TEXT,
                                    madden_archetype TEXT,
                                    school TEXT,
                                    class_year TEXT,
                                    age INTEGER,
                                    height TEXT,
                                    weight INTEGER,
                                    jersey INTEGER,
                                    college_jersey INTEGER DEFAULT 0,
                                    race TEXT,
                                    handedness TEXT DEFAULT 'Right',
                                    throwing_style TEXT,
                                    proj_round TEXT,
                                    pick_number INTEGER DEFAULT 0,
                                    outcome_tag TEXT,
                                    dev_trait TEXT,
                                    ovr INTEGER,
                                    college_ovr INTEGER,
                                    attrs_json TEXT,
                                    abbrev_attrs_json TEXT,
                                    equipment_json TEXT,
                                    logo_path TEXT,
                                    portrait_path TEXT,
                                    raw_cfb_json TEXT,
                                    awards_json TEXT,
                                    stats_json TEXT,
                                    conference TEXT,
                                    is_created INTEGER DEFAULT 0,
                                    game_version TEXT DEFAULT 'CFB 26'
                                );

                                CREATE TABLE IF NOT EXISTS learned_weights
                                (
                                    pos TEXT NOT NULL,
                                    attr_name TEXT NOT NULL,
                                    offset REAL DEFAULT 0.0,
                                    PRIMARY KEY (pos, attr_name)
                                );

                                CREATE TABLE IF NOT EXISTS feedback_history
                                (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    player_id INTEGER,
                                    pos TEXT NOT NULL,
                                    attr_name TEXT NOT NULL,
                                    predicted_val INTEGER,
                                    actual_val INTEGER,
                                    game_version TEXT DEFAULT 'Madden 26',
                                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                                );

                                CREATE TABLE IF NOT EXISTS archetype_ovr_feedback
                                (
                                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                                    player_id INTEGER,
                                    pos TEXT NOT NULL,
                                    archetype TEXT NOT NULL,
                                    predicted_ovr INTEGER,
                                    actual_ovr INTEGER,
                                    game_version TEXT DEFAULT 'Madden 26',
                                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                                );
                                """)
        # Migrate existing databases by adding missing columns
        for col, definition in [
            ('college_jersey', 'INTEGER DEFAULT 0'),
            ('abbrev_attrs_json', 'TEXT'),
            ('game_version', "TEXT DEFAULT 'CFB 26'"),
            ('awards_json', 'TEXT'),
            ('stats_json', 'TEXT'),
            ('conference', 'TEXT'),
        ]:
            try:
                self.conn.execute(f"ALTER TABLE players ADD COLUMN {col} {definition}")
            except Exception:
                pass  # Column already exists

        # Migrate feedback tables
        for table in ['feedback_history', 'archetype_ovr_feedback']:
            try:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN game_version TEXT DEFAULT 'Madden 26'")
            except Exception:
                pass

        # Migrate learned_weights table if it exists with old schema
        try:
            cur = self.conn.execute("PRAGMA table_info(learned_weights)")
            cols = [row[1] for row in cur.fetchall()]
            if cols and 'attr_name' not in cols:
                # Old schema found, recreate it
                self.conn.executescript("""
                    DROP TABLE IF EXISTS learned_weights_old;
                    ALTER TABLE learned_weights RENAME TO learned_weights_old;
                    CREATE TABLE learned_weights
                    (
                        pos TEXT NOT NULL,
                        attr_name TEXT NOT NULL,
                        offset REAL DEFAULT 0.0,
                        PRIMARY KEY (pos, attr_name)
                    );
                """)
                # Note: We don't migrate data because the old schema used weights_json
                # and the new one is normalized. It's better to start fresh or just drop.
        except Exception:
            pass

        self.conn.commit()

    def save_learned_weights(self, pos, offsets):
        for attr, val in offsets.items():
            self.conn.execute("""
                INSERT INTO learned_weights (pos, attr_name, offset)
                VALUES (?, ?, ?)
                ON CONFLICT(pos, attr_name) DO UPDATE SET offset=excluded.offset
            """, (pos, attr, val))
        self.conn.commit()

    def add_feedback_entry(self, player_id, pos, attr_name, pred, actual, version='Madden 26'):
        self.conn.execute("""
            INSERT INTO feedback_history (player_id, pos, attr_name, predicted_val, actual_val, game_version)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (player_id, pos, attr_name, pred, actual, version))
        self.conn.commit()

    def add_archetype_ovr_feedback(self, player_id, pos, archetype, pred, actual, version='Madden 26'):
        self.conn.execute("""
            INSERT INTO archetype_ovr_feedback (player_id, pos, archetype, predicted_ovr, actual_ovr, game_version)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (player_id, pos, archetype, pred, actual, version))
        self.conn.commit()

    def get_feedback_history(self, pos=None, attr_name=None, version='Madden 26'):
        query = "SELECT * FROM feedback_history WHERE game_version = ?"
        params = [version]
        if pos and attr_name:
            query += " AND pos = ? AND attr_name = ?"
            params.extend([pos, attr_name])
        elif pos:
            query += " AND pos = ?"
            params.append(pos)
        
        cur = self.conn.execute(query, params)
        return cur.fetchall()

    def get_learned_weights(self):
        cur = self.conn.execute("SELECT pos, attr_name, offset FROM learned_weights")
        rows = cur.fetchall()
        result = {}
        for r in rows:
            p, attr, off = r['pos'], r['attr_name'], r['offset']
            if p not in result:
                result[p] = {}
            result[p][attr] = off
        return result

    def save_player(self, d, game_version='CFB 26'):
        self.conn.execute("""
                          INSERT INTO players
                          (draft_year, name, pos, cfb_archetype, madden_archetype, school,
                           class_year, age, height, weight, jersey, college_jersey, race, handedness,
                           throwing_style, proj_round, pick_number, outcome_tag, dev_trait,
                           ovr, college_ovr, attrs_json, abbrev_attrs_json, equipment_json,
                           logo_path, portrait_path, raw_cfb_json, awards_json, stats_json, conference, is_created, game_version)
                          VALUES (:draft_year, :name, :pos, :cfb_archetype, :madden_archetype, :school,
                                  :class, :age, :height, :weight, :jersey, :college_jersey, :race, :handedness,
                                  :throwing_style, :proj_round, :pick_number, :outcome_tag, :dev_trait,
                                  :ovr, :college_ovr, :attrs_json, :abbrev_attrs_json, :equipment_json,
                                  :logo_path, :portrait_path, :raw_cfb_json, :awards_json, :stats_json, :conference, 0, :game_version)
                          """, {
                              **d,
                              'attrs_json': json.dumps(d.get('attrs', {})),
                              'abbrev_attrs_json': json.dumps(d.get('abbrev_attrs', {})),
                              'equipment_json': json.dumps(d.get('equipment', {})),
                              'raw_cfb_json': json.dumps(d.get('raw_cfb', {})),
                              'awards_json': json.dumps(d.get('awards', {})),
                              'stats_json': json.dumps(d.get('stats', {})),
                              'game_version': game_version
                          })
        self.conn.commit()

    def update_player(self, pid, d, game_version='CFB 26'):
        self.conn.execute("""
                          UPDATE players
                          SET draft_year=:draft_year,
                              name=:name,
                              pos=:pos,
                              cfb_archetype=:cfb_archetype,
                              madden_archetype=:madden_archetype,
                              school=:school,
                              class_year=:class,
                              age=:age,
                              height=:height,
                              weight=:weight,
                              jersey=:jersey,
                              college_jersey=:college_jersey,
                              race=:race,
                              handedness=:handedness,
                              throwing_style=:throwing_style,
                              proj_round=:proj_round,
                              pick_number=:pick_number,
                              outcome_tag=:outcome_tag,
                              dev_trait=:dev_trait,
                              ovr=:ovr,
                              college_ovr=:college_ovr,
                              attrs_json=:attrs_json,
                              abbrev_attrs_json=:abbrev_attrs_json,
                              equipment_json=:equipment_json,
                              logo_path=:logo_path,
                              portrait_path=:portrait_path,
                              raw_cfb_json=:raw_cfb_json,
                              awards_json=:awards_json,
                              stats_json=:stats_json,
                              conference=:conference,
                              game_version=:game_version
                          WHERE id = :id
                          """, {
                              **d,
                              'id': pid,
                              'attrs_json': json.dumps(d.get('attrs', {})),
                              'abbrev_attrs_json': json.dumps(d.get('abbrev_attrs', {})),
                              'equipment_json': json.dumps(d.get('equipment', {})),
                              'raw_cfb_json': json.dumps(d.get('raw_cfb', {})),
                              'awards_json': json.dumps(d.get('awards', {})),
                              'stats_json': json.dumps(d.get('stats', {})),
                              'game_version': game_version
                          })
        self.conn.commit()

    def toggle_created(self, pid, current):
        new_val = 0 if current else 1
        self.conn.execute("UPDATE players SET is_created=? WHERE id=?", (new_val, pid))
        self.conn.commit()
        return new_val

    def get_class(self, year, game_version='CFB 26'):
        cur = self.conn.execute(
            "SELECT *, raw_cfb_json as raw_json FROM players WHERE draft_year=? AND game_version=? ORDER BY pick_number ASC",
            (int(year), game_version)
        )
        return [dict(r) for r in cur.fetchall()]

    def get_player(self, pid):
        cur = self.conn.execute("SELECT * FROM players WHERE id=?", (pid,))
        row = cur.fetchone()
        return dict(row) if row else None

    def delete_player(self, pid):
        self.conn.execute("DELETE FROM players WHERE id=?", (pid,))
        self.conn.commit()

    def get_used_picks(self, year, game_version='CFB 26'):
        cur = self.conn.execute(
            "SELECT pick_number FROM players WHERE draft_year=? AND game_version=? AND pick_number > 0",
            (int(year), game_version)
        )
        return {r[0] for r in cur.fetchall()}

    def get_stats(self, year, game_version='CFB 26'):
        cur = self.conn.execute(
            "SELECT COUNT(*), AVG(ovr) FROM players WHERE draft_year=? AND game_version=?", (int(year), game_version)
        )
        row = cur.fetchone()
        total = row[0] or 0
        avg   = round(row[1] or 0, 1)
        pos_cur = self.conn.execute(
            "SELECT pos, COUNT(*) FROM players WHERE draft_year=? AND game_version=? GROUP BY pos", (int(year), game_version)
        )
        dev_cur = self.conn.execute(
            "SELECT dev_trait, COUNT(*) FROM players WHERE draft_year=? AND game_version=? GROUP BY dev_trait",
            (int(year), game_version)
        )
        return {
            'total': total, 'avg_ovr': avg,
            'pos_counts': pos_cur.fetchall(),
            'dev_counts': dev_cur.fetchall(),
        }

    def import_csv(self, filepath, year, engine, ask_motion_cb=None, game_version='CFB 26'):
        """
        Import players from a CFB CSV export.
        ask_motion_cb: callable(name) → college_motion string or None
                       Used to prompt the user for missing QB motion data.
                       If None or returns None, a random motion is assigned.
        """
        rows = []
        for enc in ('utf-8-sig', 'utf-8', 'cp1252', 'latin1'):
            try:
                with open(filepath, encoding=enc) as f:
                    rows = list(csv.DictReader(f))
                break
            except UnicodeDecodeError:
                continue

        if not rows:
            return 0, 0, ['Could not read file']

        # Normalise header names
        def find(row, *keys):
            for k in keys:
                for hdr, val in row.items():
                    if re.sub(r'[^a-z0-9]', '', hdr.lower()) == re.sub(r'[^a-z0-9]', '', k.lower()):
                        return str(val).strip()
            return ''

        used_picks = self.get_used_picks(year, game_version)
        imported = skipped = 0
        errors = []

        for i, row in enumerate(rows):
            try:
                name = find(row, 'name', 'player name', 'fullname')
                if not name or len(name) < 2:
                    continue

                pos = find(row, 'pos', 'position').upper().split()[0]
                if not pos:
                    errors.append(f'Row {i}: missing position')
                    continue

                cfb_arch = find(row, 'archetype', 'style', 'cfb archetype') or \
                           (CFB_ARCHETYPES.get(pos, ['Balanced'])[0])

                school = find(row, 'school', 'college', 'team') or 'Unknown'
                conference = find(row, 'conference', 'conf') or ''
                proj_round = find(row, 'round', 'proj round', 'projected round') or 'UDFA'
                race = find(row, 'race', 'skin') or 'Dark African American'
                handedness = find(row, 'handedness', 'hand', 'throws') or 'Right'
                
                # Awards (could be CSV with names or Yes/No)
                raw_nat = find(row, 'national award', 'nat award')
                raw_conf = find(row, 'conference award', 'conf award')
                
                # Support multiple national awards if separated by comma or semicolon
                nat_names = []
                if len(raw_nat) > 3 and raw_nat.lower() not in ('no', 'yes', 'none'):
                    # Try splitting by common separators
                    if ';' in raw_nat:
                        nat_names = [s.strip() for s in raw_nat.split(';')]
                    elif ',' in raw_nat:
                        nat_names = [s.strip() for s in raw_nat.split(',')]
                    else:
                        nat_names = [raw_nat]

                awards = {
                    'national_award': raw_nat.lower() == 'yes' or len(nat_names) > 0,
                    'national_names': nat_names if len(nat_names) > 0 else (raw_nat if (len(raw_nat) > 3 and raw_nat.lower() not in ('no', 'yes', 'none')) else ''),
                    'all_american': find(row, 'all american', 'all american').lower() == 'yes',
                    'conference_award': raw_conf.lower() == 'yes' or (len(raw_conf) > 3 and raw_conf.lower() != 'no'),
                    'conference_names': raw_conf if (len(raw_conf) > 3 and raw_conf.lower() != 'no' and raw_conf.lower() != 'yes') else ''
                }
                
                # Stats
                stats = {}
                for hdr, val in row.items():
                    if hdr.lower().startswith('stat_'):
                        key = hdr.lower().replace('stat_', '')
                        # Check for type suffix if any
                        is_career = False
                        if key.endswith('_career'):
                            key = key.replace('_career', '')
                            is_career = True
                        stats[key] = {'val': val, 'is_career': is_career}

                # QB throwing motion
                col_motion = find(row, 'motion', 'throwing motion', 'college motion',
                                  'throw motion')
                if pos == 'QB' and not col_motion:
                    if ask_motion_cb:
                        col_motion = ask_motion_cb(name)
                    if not col_motion:
                        col_motion = random.choice(CFB_QB_MOTIONS)

                # Collect CFB key attribute values
                cfb_attrs = {}
                pos_dict = CFB_INPUT_ATTRIBUTES.get(pos, {})
                keys = pos_dict.get(cfb_arch, pos_dict.get('Default', []))
                for attr in keys:
                    raw_key = re.sub(r'[^a-z0-9]', '', attr.lower())
                    v = find(row, attr, raw_key)
                    if v:
                        try:
                            cfb_attrs[attr] = int(float(re.sub(r'[^0-9.]', '', v)))
                        except (ValueError, TypeError):
                            pass

                college_ovr = 0
                for k in ('ovr', 'overall', 'rating', 'college ovr'):
                    v = find(row, k)
                    if v:
                        try:
                            college_ovr = int(float(v))
                            break
                        except (ValueError, TypeError):
                            pass

                draft_rank = 0
                for k in ('rank', 'draft rank', 'big board'):
                    v = find(row, k)
                    if v:
                        try:
                            draft_rank = int(float(v))
                            break
                        except (ValueError, TypeError):
                            pass

                raw = {
                    'draft_year':     int(year),
                    'name':           name,
                    'pos':            pos,
                    'cfb_archetype':  cfb_arch,
                    'school':         school,
                    'conference':     conference,
                    'class':          find(row, 'class', 'year', 'class year') or 'JR',
                    'college_ovr':    college_ovr,
                    'draft_rank':     draft_rank,
                    'height':         find(row, 'height', 'ht') or "6'0",
                    'weight':         find(row, 'weight', 'wt') or '210',
                    'jersey':         find(row, 'jersey', 'jsy', 'number') or '0',
                    'race':           race,
                    'handedness':     handedness,
                    'college_motion': col_motion,
                    'proj_round':     proj_round,
                    'cfb_attrs':      cfb_attrs,
                    'awards':         awards,
                    'stats':          stats
                }

                result = engine.convert_player(raw, used_picks)
                self.save_player(result, game_version=game_version)
                used_picks.add(result['pick_number'])
                imported += 1

            except Exception as e:
                errors.append(f'Row {i} ({row.get("name","?")}): {e}')

        return imported, skipped, errors

    def export_csv(self, year, filepath, game_version='CFB 26'):
        players = self.get_class(year, game_version)
        if not players:
            return
        # Filter out JSON columns for a cleaner CSV
        clean_rows = []
        for p in players:
            d = dict(p)
            # Flatten awards
            try:
                awards = json.loads(d.get('awards_json', '{}'))
                nat_names = awards.get('national_names')
                if isinstance(nat_names, list):
                    d['National Award'] = "; ".join(nat_names)
                else:
                    d['National Award'] = nat_names or ('Yes' if awards.get('national_award') else 'No')
                
                d['All-American'] = 'Yes' if awards.get('all_american') else 'No'
                d['Conference Award'] = awards.get('conference_names') or ('Yes' if awards.get('conference_award') else 'No')
            except:
                pass

            # Flatten stats (top ones)
            try:
                stats = json.loads(d.get('stats_json', '{}'))
                for k, v in stats.items():
                    if isinstance(v, dict):
                        val = v.get('val', '0')
                        is_career = v.get('is_career', False)
                        if val and val != '0':
                            suffix = '_career' if is_career else ''
                            d[f'Stat_{k}{suffix}'] = val
                    elif v and v != '0':
                        d[f'Stat_{k}'] = v
            except:
                pass

            for k in list(d.keys()):
                if k.endswith('_json'):
                    d.pop(k)
            clean_rows.append(d)

        # Get all possible keys for the header
        all_keys = []
        for r in clean_rows:
            for k in r.keys():
                if k not in all_keys:
                    all_keys.append(k)

        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=all_keys)
            w.writeheader()
            w.writerows(clean_rows)

    def close(self):
        self.conn.close()


# =============================================================================
# SECTION 5: LOGO MANAGER
# =============================================================================

class LogoManager:
    def __init__(self, cache_dir='logos'):
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)

    def _local_path(self, school):
        safe = re.sub(r'[^a-zA-Z0-9]', '', school)
        return os.path.join(self.cache_dir, f'{safe}.png')

    def fetch_logo(self, school, callback=None):
        if not HAS_IMG_LIBS:
            return

        def run():
            path = self._local_path(school)
            if os.path.exists(path):
                if callback:
                    callback(path)
                return
            try:
                domain = school.lower().replace(' ', '') + '.edu'
                url = f'https://www.google.com/s2/favicons?domain={domain}&sz=128'
                r = requests.get(url, timeout=3)
                if r.status_code == 200:
                    with open(path, 'wb') as f:
                        f.write(r.content)
                    if callback:
                        callback(path)
            except Exception:
                pass

        threading.Thread(target=run, daemon=True).start()


# =============================================================================
# SECTION 6: SCROLLABLE FRAME WIDGET
# =============================================================================

class ScrollableFrame(tk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        bg = kwargs.get('bg', '#1e1e1e')
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        self.vbar   = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.inner  = tk.Frame(self.canvas, bg=bg)
        self._win   = self.canvas.create_window((0, 0), window=self.inner, anchor='nw')
        self.canvas.configure(yscrollcommand=self.vbar.set)
        
        self.inner.bind('<Configure>',
                        lambda e: self.canvas.configure(
                            scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',
                         lambda e: self.canvas.itemconfig(self._win, width=e.width))
        
        self.canvas.pack(side='left', fill='both', expand=True)
        self.vbar.pack(side='right', fill='y')

        # Bindings for mouse wheel and arrow keys
        self.canvas.bind('<Enter>', self._bind_scrolling)
        self.canvas.bind('<Leave>', self._unbind_scrolling)

    def _bind_scrolling(self, event):
        self.canvas.bind_all('<MouseWheel>', self._on_mousewheel)
        self.canvas.bind_all('<Up>',   lambda e: self.canvas.yview_scroll(-1, 'units'))
        self.canvas.bind_all('<Down>', lambda e: self.canvas.yview_scroll( 1, 'units'))
        self.canvas.bind_all('<Prior>', lambda e: self.canvas.yview_scroll(-1, 'pages'))
        self.canvas.bind_all('<Next>',  lambda e: self.canvas.yview_scroll( 1, 'pages'))

    def _unbind_scrolling(self, event):
        self.canvas.unbind_all('<MouseWheel>')
        self.canvas.unbind_all('<Up>')
        self.canvas.unbind_all('<Down>')
        self.canvas.unbind_all('<Prior>')
        self.canvas.unbind_all('<Next>')

    def _on_mousewheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * event.delta / 120), 'units')


# =============================================================================
# SECTION 7: MAIN APPLICATION
# =============================================================================

DARK   = '#1e1e1e'
DARK2  = '#2d2d2d'
ACCENT = '#00bfff'
BLUE   = '#3498db'
GREEN  = '#4cd137'
AMBER  = '#f0ad4e'
RED    = '#e84118'
WHITE  = '#ffffff'
GREY   = '#888888'

FONT_TITLE  = ('Impact', 22)
FONT_HEAD   = ('Arial', 12, 'bold')
FONT_BODY   = ('Arial', 11)
FONT_SMALL  = ('Arial', 9)
FONT_TINY   = ('Arial', 8)


def lbl(parent, text=None, fg=WHITE, bg=DARK, font=FONT_BODY, **kw):
    return tk.Label(parent, text=text, fg=fg, bg=bg, font=font, **kw)


def btn(parent, text, cmd, bg='#333', fg=WHITE, **kw):
    return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                     relief='flat', padx=8, pady=4, cursor='hand2', **kw)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Madden Draft Class Converter')
        self.geometry('1440x860')
        self.configure(bg=DARK)
        self.minsize(1100, 700)

        self.year_var = tk.StringVar(value='2026')
        self.madden_version_var = tk.StringVar(value='Madden 26')
        self.cfb_version_var = tk.StringVar(value='CFB 26')
        self.internet_enabled_var = tk.BooleanVar(value=False)
        self.data_collection_vars = {
            'nfl_draft': tk.BooleanVar(value=False),
            'rookie_ratings': tk.BooleanVar(value=False),
            'combine_stats': tk.BooleanVar(value=False)
        }
        self.db_path  = DB_NAME

        self._load_config()

        # Initialize DB (either default or from config)
        self.db = DraftDB(self.db_path)
        self.engine = RookieEngine(self.db, 
                                   madden_version=self.madden_version_var.get(),
                                   cfb_version=self.cfb_version_var.get())
        self.logo_mgr = LogoManager()
        self.portrait_dir = 'player_portraits'
        os.makedirs(self.portrait_dir, exist_ok=True)
        self.title(f'Madden Draft Class Converter — {os.path.basename(self.db_path)}')

        self._build_toolbar()

        # Main scrollable area
        self._scroll = ScrollableFrame(self, bg=DARK)
        self._scroll.pack(fill='both', expand=True, padx=4, pady=4)
        self.page = self._scroll.inner

        self.protocol('WM_DELETE_WINDOW', self._on_close)
        self.show_roster()

    # ---- Config persistence -------------------------------------------------

    def _load_config(self):
        try:
            if os.path.exists('scout_config.json'):
                with open('scout_config.json') as f:
                    cfg = json.load(f)
                last = cfg.get('last_db', DB_NAME)
                if last:
                    self.db_path = last
                self.year_var.set(cfg.get('last_year', '2026'))
                self.madden_version_var.set(cfg.get('madden_version', 'Madden 26'))
                self.cfb_version_var.set(cfg.get('cfb_version', 'CFB 26'))
                
                self.internet_enabled_var.set(cfg.get('internet_enabled', False))
                dc_cfg = cfg.get('data_collection', {})
                for k, v in self.data_collection_vars.items():
                    v.set(dc_cfg.get(k, False))
                
                # Load conversion settings
                if 'conversion_settings' in cfg:
                    self.engine.conversion_settings = cfg['conversion_settings']
        except Exception:
            pass

    def _save_config(self):
        try:
            with open('scout_config.json', 'w') as f:
                json.dump({
                    'last_db': self.db_path,
                    'last_year': self.year_var.get(),
                    'madden_version': self.madden_version_var.get(),
                    'cfb_version': self.cfb_version_var.get(),
                    'internet_enabled': self.internet_enabled_var.get(),
                    'data_collection': {k: v.get() for k, v in self.data_collection_vars.items()},
                    'conversion_settings': self.engine.conversion_settings
                }, f, indent=4)
        except Exception:
            pass

    def _on_close(self):
        self._save_config()
        self.destroy()

    # ---- Toolbar / Menu -----------------------------------------------------

    def _build_toolbar(self):
        mb = tk.Menu(self)
        # File
        fm = tk.Menu(mb, tearoff=0)
        fm.add_command(label='New Database…', command=self._new_db)
        fm.add_command(label='Open Database…', command=self._open_db)
        fm.add_command(label='Save Database As…', command=self._save_as_db)
        fm.add_separator()
        fm.add_command(label='Export Class to CSV', command=self._export_csv)
        
        cfb_v = self.cfb_version_var.get()
        madden_v = self.madden_version_var.get()
        fm.add_command(label=f'Import CSV from {cfb_v}', command=self._import_csv)
        fm.add_separator()
        fm.add_command(label='Exit', command=self._on_close)
        mb.add_cascade(label='File', menu=fm)
        # View
        vm = tk.Menu(mb, tearoff=0)
        vm.add_command(label='Add Player',    command=self.show_add_player)
        vm.add_command(label='Roster Board',  command=self.show_roster)
        vm.add_command(label='Creation Mode', command=self.show_creation_mode)
        vm.add_command(label='Dashboard',     command=self.show_dashboard)
        vm.add_separator()
        vm.add_command(label='Internet & Data Settings', command=self.show_internet_settings)
        vm.add_command(label='Conversion Settings', command=self.show_conversion_settings)
        mb.add_cascade(label='View', menu=vm)
        
        # Version
        ver_m = tk.Menu(mb, tearoff=0)
        
        cfb_sub = tk.Menu(ver_m, tearoff=0)
        for v in ['CFB 25', 'CFB 26', 'CFB 27']:
            cfb_sub.add_radiobutton(label=v, variable=self.cfb_version_var, 
                                   command=self._on_version_change)
        ver_m.add_cascade(label=f'CFB ({cfb_v})', menu=cfb_sub)
        
        madden_sub = tk.Menu(ver_m, tearoff=0)
        for v in ['Madden 25', 'Madden 26', 'Madden 27']:
            madden_sub.add_radiobutton(label=v, variable=self.madden_version_var, 
                                      command=self._on_version_change)
        ver_m.add_cascade(label=f'Madden ({madden_v})', menu=madden_sub)
        
        mb.add_cascade(label='Game Versions', menu=ver_m)
        
        self.config(menu=mb)

    def _on_version_change(self):
        self.engine.madden_version = self.madden_version_var.get()
        self.engine.cfb_version = self.cfb_version_var.get()
        self._save_config()
        self._build_toolbar() # Refresh menu labels if they use version strings
        # Refresh current page to reflect new version data
        if hasattr(self, 'page') and self.page.winfo_exists():
            # Identify current page type and refresh
            title = getattr(self, '_current_page_title', '')
            if 'Draft Board' in title:
                self.show_roster()
            elif 'Creation Mode' in title:
                self.show_creation_mode()
            elif 'Dashboard' in title:
                self.show_dashboard()
        
        messagebox.showinfo("Version Updated", 
                           f"Working Version Set To:\n"
                           f"CFB: {self.cfb_version_var.get()}\n"
                           f"Madden: {self.madden_version_var.get()}")

    # ---- Page helpers -------------------------------------------------------

    def _clear(self):
        for w in self.page.winfo_children():
            w.destroy()

    def _page_header(self, title, subtitle=None):
        self._current_page_title = title
        f = tk.Frame(self.page, bg=DARK)
        f.pack(fill='x', padx=20, pady=(12, 4))
        lbl(f, title, font=FONT_TITLE, fg=ACCENT, bg=DARK).pack(side='left')
        if subtitle:
            lbl(f, f'  {subtitle}', font=FONT_SMALL, fg=GREY, bg=DARK).pack(
                side='left', padx=8, anchor='s')
        return f

    # ---- Database open/export/import ----------------------------------------

    def _open_db(self):
        path = filedialog.askopenfilename(filetypes=[('SQLite DB', '*.db')])
        if path:
            self.db.close()
            self.db_path = path
            self.db = DraftDB(path)
            self.engine = RookieEngine(self.db,
                                       madden_version=self.madden_version_var.get(),
                                       cfb_version=self.cfb_version_var.get())
            self._save_config()
            self.title(f'Madden Draft Class Converter — {os.path.basename(path)}')
            self.show_roster()

    def _new_db(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.db',
            filetypes=[('SQLite DB', '*.db')])
        if path:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception as e:
                    messagebox.showerror('Error', f'Could not overwrite file: {e}')
                    return
            self.db.close()
            self.db_path = path
            self.db = DraftDB(path)
            self.engine = RookieEngine(self.db,
                                       madden_version=self.madden_version_var.get(),
                                       cfb_version=self.cfb_version_var.get())
            self._save_config()
            self.title(f'Madden Draft Class Converter — {os.path.basename(path)}')
            self.show_roster()
            messagebox.showinfo('New Database', f'Created new database:\n{path}')

    def _save_as_db(self):
        path = filedialog.asksaveasfilename(
            defaultextension='.db',
            filetypes=[('SQLite DB', '*.db')])
        if path:
            if path == self.db_path:
                messagebox.showwarning('Warning', 'Cannot save as the same file.')
                return
            try:
                self.db.close()
                shutil.copy2(self.db_path, path)
                self.db_path = path
                self.db = DraftDB(path)
                self._save_config()
                self.title(f'Madden Draft Class Converter — {os.path.basename(path)}')
                messagebox.showinfo('Save As', f'Database saved as:\n{path}')
            except Exception as e:
                messagebox.showerror('Error', f'Failed to save database: {e}')
                # Attempt to reopen original
                self.db = DraftDB(self.db_path)

    def _export_csv(self):
        yr = self.year_var.get()
        path = filedialog.asksaveasfilename(
            defaultextension='.csv',
            initialfile=f'DraftClass_{yr}.csv',
            filetypes=[('CSV', '*.csv')])
        if path:
            self.db.export_csv(yr, path, game_version=self.cfb_version_var.get())
            messagebox.showinfo('Export', f'Exported {yr} class to:\n{path}')

    def _import_csv(self):
        yr = simpledialog.askstring('Import Year',
                                    'Which draft year is this class for?',
                                    initialvalue=self.year_var.get(),
                                    parent=self)
        if not yr:
            return
        path = filedialog.askopenfilename(filetypes=[('CSV', '*.csv')])
        if not path:
            return

        # Callback for missing QB motion
        def ask_motion(player_name):
            ans = simpledialog.askstring(
                'QB Throwing Motion',
                f'{player_name} is a QB.\n'
                f'Enter CFB 26 throwing motion or leave blank to randomise.\n'
                f'Options: {", ".join(CFB_QB_MOTIONS)}',
                parent=self)
            if ans and ans.strip() in CFB_QB_MOTIONS:
                return ans.strip()
            return None  # will be randomised by importer

        c, s, errs = self.db.import_csv(
            path, int(yr), self.engine, ask_motion_cb=ask_motion,
            game_version=self.cfb_version_var.get())
        self.year_var.set(yr)
        msg = f'Imported {c} players into {yr}.'
        if errs:
            msg += f'\n\nFirst error:\n{errs[0]}'
        messagebox.showinfo('Import Results', msg, parent=self)
        self.show_roster()

    # =========================================================================
    # SCREEN: ADD / EDIT PLAYER
    # =========================================================================

    def show_add_player(self, edit_id=None):
        self._clear()
        is_edit   = edit_id is not None
        edit_data = self.db.get_player(edit_id) if is_edit else {}

        self._page_header('Edit Player' if is_edit else 'New Prospect',
                          edit_data.get('name') if is_edit else None)

        # ---- Year row -------------------------------------------------------
        yr_row = tk.Frame(self.page, bg=DARK)
        yr_row.pack(fill='x', padx=20, pady=4)
        lbl(yr_row, 'Draft Year:', bg=DARK).pack(side='left')
        yr_e = tk.Entry(yr_row, textvariable=self.year_var, width=8)
        yr_e.pack(side='left', padx=6)

        # ---- Bio frame ------------------------------------------------------
        bio_outer = tk.LabelFrame(self.page, text=' Player Bio ',
                                  bg=DARK2, fg=ACCENT, font=FONT_HEAD)
        bio_outer.pack(fill='x', padx=20, pady=6)

        bio = tk.Frame(bio_outer, bg=DARK2)
        bio.pack(fill='x', padx=10, pady=8)

        inputs = {}

        def _trigger_preview(*_):
            self.after(50, _update_preview)

        def row_entry(parent, label, key, default='', width=18, r=0, c=0):
            lbl(parent, label+':', bg=DARK2, fg=WHITE,
                font=FONT_SMALL).grid(row=r, column=c, sticky='e', padx=4, pady=3)
            e = tk.Entry(parent, width=width)
            e.insert(0, str(edit_data.get(key, default)))
            e.grid(row=r, column=c+1, sticky='w', padx=4, pady=3)
            e.bind('<KeyRelease>', _trigger_preview)
            inputs[key] = e

        row_entry(bio, 'Name', 'name', '', 22, 0, 0)
        row_entry(bio, 'School', 'school', '', 22, 0, 2)
        # Position dropdown
        pos_var = tk.StringVar(value=edit_data.get('pos', 'QB'))
        pos_var.trace_add('write', lambda *_: _trigger_preview())
        lbl(bio, 'Position:', bg=DARK2, font=FONT_SMALL).grid(row=0, column=4, sticky='e', padx=4)
        pos_cb = ttk.Combobox(bio, textvariable=pos_var, values=ALL_POSITIONS,
                              width=22, state='readonly')
        pos_cb.grid(row=0, column=5, sticky='w', padx=4)

        row_entry(bio, 'Conference', 'conference', '', 22, 1, 0)
        row_entry(bio, 'Height', 'height', "6'0", 22, 1, 2)
        # Class dropdown
        cls_var = tk.StringVar(value=edit_data.get('class_year', 'JR'))
        cls_var.trace_add('write', lambda *_: _trigger_preview())
        lbl(bio, 'Class:', bg=DARK2, font=FONT_SMALL).grid(row=1, column=4, sticky='e', padx=4)
        ttk.Combobox(bio, textvariable=cls_var, values=CLASS_OPTIONS,
                     width=22, state='readonly').grid(row=1, column=5, sticky='w', padx=4)

        row_entry(bio, 'Weight', 'weight', '210', 8, 2, 0)
        row_entry(bio, 'Jersey', 'jersey', '', 6, 2, 2)
        # Race dropdown
        race_var = tk.StringVar(value=edit_data.get('race', 'Dark African American'))
        lbl(bio, 'Race:', bg=DARK2, font=FONT_SMALL).grid(row=2, column=4, sticky='e', padx=4)
        ttk.Combobox(bio, textvariable=race_var, values=RACE_OPTIONS,
                     width=22, state='readonly').grid(row=2, column=5, sticky='w', padx=4)

        row_entry(bio, 'College OVR', 'college_ovr', '75', 22, 3, 0)
        # College jersey number (separate from Madden jersey)
        lbl(bio, 'College Jersey #:', bg=DARK2, fg=WHITE,
            font=FONT_SMALL).grid(row=3, column=2, sticky='e', padx=4, pady=3)
        college_jersey_e = tk.Entry(bio, width=22)
        college_jersey_e.insert(0, str(edit_data.get('college_jersey',
                                                     edit_data.get('jersey'))))
        college_jersey_e.grid(row=3, column=3, sticky='w', padx=4, pady=3)
        inputs['college_jersey'] = college_jersey_e

        # Round dropdown
        rnd_var = tk.StringVar(value=edit_data.get('proj_round', '1st Round'))
        rnd_var.trace_add('write', lambda *_: _trigger_preview())
        lbl(bio, 'Proj. Round:', bg=DARK2, font=FONT_SMALL).grid(row=3, column=4, sticky='e', padx=4)
        ttk.Combobox(bio, textvariable=rnd_var, values=ROUND_OPTIONS,
                     width=22, state='readonly').grid(row=3, column=5, sticky='w', padx=4)

        # CFB Archetype
        arch_var = tk.StringVar()
        arch_var.trace_add('write', lambda *_: _trigger_preview())
        lbl(bio, 'CFB Archetype:', bg=DARK2, font=FONT_SMALL).grid(row=4, column=0, sticky='e', padx=4)
        arch_cb = ttk.Combobox(bio, textvariable=arch_var, width=22, state='readonly')
        arch_cb.grid(row=4, column=1, sticky='w', padx=4)

        # Dev Trait dropdown
        dev_var = tk.StringVar(value=edit_data.get('dev_trait', 'Auto'))
        dev_var.trace_add('write', lambda *_: _trigger_preview())
        lbl(bio, 'Dev Trait:', bg=DARK2, font=FONT_SMALL).grid(row=4, column=4, sticky='e', padx=4)
        ttk.Combobox(bio, textvariable=dev_var, values=DEV_TRAIT_OPTIONS,
                     width=22, state='readonly').grid(row=4, column=5, sticky='w', padx=4)

        # ---- Manual Pick Assignment ----
        lbl(bio, 'Pick # (auto):', bg=DARK2, font=FONT_SMALL).grid(row=5, column=0, sticky='e', padx=4)
        pick_e = tk.Entry(bio, width=22)
        pick_e.insert(0, str(edit_data.get('pick_number', '0')))
        pick_e.grid(row=5, column=1, sticky='w', padx=4, pady=3)
        inputs['pick_number'] = pick_e

        lbl(bio, '(Leave 0 to auto-assign)',
            bg=DARK2, fg=GREY, font=FONT_TINY).grid(row=5, column=2, sticky='w', padx=4)

        # ---- Awards & Stats frame --------------------------------------------
        awards_stats_frame = tk.LabelFrame(self.page, text=' Awards & Optional Stats ',
                                          bg=DARK2, fg=ACCENT, font=FONT_HEAD)
        awards_stats_frame.pack(fill='x', padx=20, pady=10)

        as_inner = tk.Frame(awards_stats_frame, bg=DARK2)
        as_inner.pack(fill='x', padx=10, pady=12)

        # Awards
        awards_data = json.loads(edit_data.get('awards_json', '{}'))
        nat_award_var = tk.BooleanVar(value=awards_data.get('national_award', False))
        conf_award_var = tk.BooleanVar(value=awards_data.get('conference_award', False))
        all_amer_var = tk.BooleanVar(value=awards_data.get('all_american', False))

        # Support multiple national awards (list)
        init_nat = awards_data.get('national_names', '')
        if isinstance(init_nat, list):
            selected_nat_awards = init_nat
        else:
            selected_nat_awards = [init_nat] if init_nat else []
            
        nat_names_var = tk.StringVar(value=", ".join(selected_nat_awards) if selected_nat_awards else "None Selected")
        conf_names_var = tk.StringVar(value=awards_data.get('conference_names', ''))

        nat_award_var.trace_add('write', _trigger_preview)
        conf_award_var.trace_add('write', _trigger_preview)
        all_amer_var.trace_add('write', _trigger_preview)
        conf_names_var.trace_add('write', _trigger_preview)

        # Award Row 1: National Awards
        tk.Checkbutton(as_inner, text='Nat Award:', variable=nat_award_var,
                       bg=DARK2, fg=WHITE, selectcolor=DARK, activebackground=DARK2,
                       activeforeground=WHITE, font=FONT_SMALL).grid(row=0, column=0, sticky='w', padx=5, pady=4)
        
        nat_disp_lbl = tk.Label(as_inner, textvariable=nat_names_var, bg=DARK2, fg=GREY, font=FONT_TINY, width=40, anchor='w')
        nat_disp_lbl.grid(row=0, column=1, sticky='w', padx=5, pady=4)

        def open_awards_dialog():
            d = tk.Toplevel(self)
            d.title("Select National Awards")
            d.geometry("400x500")
            d.configure(bg=DARK)
            d.transient(self)
            d.grab_set()

            lbl(d, "Select National Awards", font=FONT_HEAD, pady=10).pack()
            sf = ScrollableFrame(d, bg=DARK)
            sf.pack(fill='both', expand=True, padx=10, pady=10)

            vars = {}
            for award in NATIONAL_AWARDS:
                bv = tk.BooleanVar(value=award in selected_nat_awards)
                cb = tk.Checkbutton(sf.inner, text=award, variable=bv, bg=DARK, fg=WHITE, 
                                   selectcolor=DARK, activebackground=DARK, font=FONT_SMALL)
                cb.pack(anchor='w', padx=10, pady=2)
                vars[award] = bv

            def apply():
                nonlocal selected_nat_awards
                selected_nat_awards = [a for a, v in vars.items() if v.get()]
                if selected_nat_awards:
                    nat_names_var.set(", ".join(selected_nat_awards))
                    nat_award_var.set(True)
                else:
                    nat_names_var.set("None Selected")
                    nat_award_var.set(False)
                d.destroy()
                _trigger_preview()

            btn(d, "Apply Selection", apply, bg=ACCENT, fg=DARK).pack(pady=10)

        btn(as_inner, 'Select...', open_awards_dialog, bg='#444').grid(row=0, column=2, padx=5, pady=4)

        # Award Row 2: Conference & All-American
        tk.Checkbutton(as_inner, text='Conf Award:', variable=conf_award_var,
                       bg=DARK2, fg=WHITE, selectcolor=DARK, activebackground=DARK2,
                       activeforeground=WHITE, font=FONT_SMALL).grid(row=1, column=0, sticky='w', padx=5, pady=4)
        tk.Entry(as_inner, textvariable=conf_names_var, width=25).grid(row=1, column=1, sticky='w', padx=5, pady=4)

        tk.Checkbutton(as_inner, text='All-American', variable=all_amer_var,
                       bg=DARK2, fg=WHITE, selectcolor=DARK, activebackground=DARK2,
                       activeforeground=WHITE, font=FONT_SMALL).grid(row=1, column=2, sticky='w', padx=5, pady=4)

        # Stats
        stats_data = json.loads(edit_data.get('stats_json', '{}'))
        stats_vars = {} # Stores {'key': (entry_widget, career_bool_var)}

        def open_stats_dialog():
            d = tk.Toplevel(self)
            d.title(f"Stats for {inputs['name'].get()}")
            d.geometry("500x550")
            d.configure(bg=DARK)
            d.transient(self)
            d.grab_set()

            lbl(d, "Enter Optional College Stats", font=FONT_HEAD, pady=10).pack()
            
            sf = ScrollableFrame(d, bg=DARK)
            sf.pack(fill='both', expand=True, padx=10, pady=10)
            
            # Common stats to track
            common_stats = [
                ('Passing Yards', 'pass_yds'), ('Passing TDs', 'pass_tds'), ('Interceptions (Thrown)', 'pass_int'),
                ('Completion %', 'pass_pct'), ('Rushing Yards', 'rush_yds'), ('Rushing TDs', 'rush_tds'),
                ('Receptions', 'rec'), ('Receiving Yards', 'rec_yds'), ('Receiving TDs', 'rec_tds'),
                ('Tackles', 'tackles'), ('TFLs', 'tfl'), ('Sacks', 'sacks'), ('Interceptions (Def)', 'def_int'),
                ('Pass Deflections', 'pdef'), ('Forced Fumbles', 'ffum')
            ]
            
            entries = {}
            for i, (label, key) in enumerate(common_stats):
                f = tk.Frame(sf.inner, bg=DARK)
                f.pack(fill='x', pady=4)
                lbl(f, label + ":", width=22, anchor='e').pack(side='left', padx=10)
                
                curr = stats_data.get(key, {})
                if not isinstance(curr, dict): curr = {'val': curr or '0', 'is_career': False}
                
                e = tk.Entry(f, width=12)
                e.insert(0, str(curr.get('val', '0')))
                e.pack(side='left', padx=10)
                
                cv = tk.BooleanVar(value=curr.get('is_career', False))
                tk.Checkbutton(f, text="Career", variable=cv, bg=DARK, fg=GREY, selectcolor=DARK, activebackground=DARK).pack(side='left', padx=10)
                
                entries[key] = (e, cv)

            def save_stats():
                for k, (e, cv) in entries.items():
                    stats_vars[k] = {'val': e.get(), 'is_career': cv.get()}
                d.destroy()
                _trigger_preview()

            btn(d, "Close & Apply", save_stats, bg=ACCENT, fg=DARK).pack(pady=10)

        # Stats Button
        stats_btn = btn(as_inner, '📊 Enter College Stats', open_stats_dialog, bg=BLUE)
        stats_btn.grid(row=2, column=0, columnspan=3, pady=10, sticky='w', padx=5)


        # ---- QB-specific fields ---------------------------------------------
        qb_frame = tk.LabelFrame(self.page, text=' QB Details ',
                                 bg=DARK2, fg=AMBER, font=FONT_HEAD)
        hand_var   = tk.StringVar(value=edit_data.get('handedness', 'Right'))
        motion_var = tk.StringVar(value='Default')

        def build_qb_frame():
            for w in qb_frame.winfo_children():
                w.destroy()
            lbl(qb_frame, 'Handedness:', bg=DARK2, font=FONT_SMALL).grid(
                row=0, column=0, sticky='e', padx=6, pady=4)
            ttk.Combobox(qb_frame, textvariable=hand_var,
                         values=['Right', 'Left'], width=8,
                         state='readonly').grid(row=0, column=1, sticky='w', padx=4)
            lbl(qb_frame, 'CFB 26 Motion:', bg=DARK2, font=FONT_SMALL).grid(
                row=0, column=2, sticky='e', padx=6)
            ttk.Combobox(qb_frame, textvariable=motion_var,
                         values=CFB_QB_MOTIONS, width=20,
                         state='readonly').grid(row=0, column=3, sticky='w', padx=4)
            lbl(qb_frame,
                '→ Madden throwing style will be auto-translated on save.',
                bg=DARK2, fg=GREY, font=FONT_TINY).grid(
                row=1, column=0, columnspan=4, sticky='w', padx=6, pady=2)

        def on_pos_change(*_):
            p = pos_var.get()
            archs = CFB_ARCHETYPES.get(p, ['Balanced'])
            arch_cb['values'] = archs
            arch_var.set(edit_data.get('cfb_archetype', archs[0])
                         if is_edit else archs[0])
            if p == 'QB':
                qb_frame.pack(fill='x', padx=20, pady=4)
                build_qb_frame()
            else:
                qb_frame.pack_forget()
            _rebuild_attrs()

        def on_arch_change(*_):
            _rebuild_attrs()

        pos_var.trace_add('write', on_pos_change)
        arch_var.trace_add('write', on_arch_change)

        # ---- Portrait upload ------------------------------------------------
        port_frame = tk.Frame(bio_outer, bg=DARK2)
        port_frame.pack(side='right', padx=10, pady=8, anchor='n')
        port_lbl = tk.Label(port_frame, text='No Photo', bg='#111',
                            fg=GREY, width=14, height=7)
        port_lbl.pack()
        portrait_path = [edit_data.get('portrait_path', '')]
        logo_path     = [edit_data.get('logo_path', '')]

        def load_portrait_preview(path):
            if HAS_IMG_LIBS and os.path.exists(path):
                try:
                    img = Image.open(path).resize((100, 140))
                    ph  = ImageTk.PhotoImage(img)
                    port_lbl.config(image=ph, text='')
                    port_lbl.image = ph
                except Exception:
                    pass

        load_portrait_preview(portrait_path[0])

        def upload_portrait():
            f = filedialog.askopenfilename(
                filetypes=[('Images', '*.png *.jpg *.jpeg')])
            if f:
                ext  = os.path.splitext(f)[1]
                dest = os.path.join(self.portrait_dir, f'{uuid.uuid4()}{ext}')
                shutil.copy(f, dest)
                portrait_path[0] = dest
                load_portrait_preview(dest)

        btn(port_frame, 'Upload Photo', upload_portrait,
            bg='#333').pack(pady=4)

        # School logo
        logo_lbl = tk.Label(port_frame, bg=DARK2, width=6, height=3)
        logo_lbl.pack(pady=2)

        def _update_logo(path):
            if HAS_IMG_LIBS and os.path.exists(path):
                try:
                    img = Image.open(path).convert('RGBA')
                    img.thumbnail((60, 60))
                    ph = ImageTk.PhotoImage(img)
                    logo_lbl.config(image=ph)
                    logo_lbl.image = ph
                    logo_path[0] = path
                except Exception:
                    pass

        def _on_school_blur(e):
            school = inputs.get('school')
            if school:
                self.logo_mgr.fetch_logo(school.get(), _update_logo)

        if 'school' in inputs:
            inputs['school'].bind('<FocusOut>', _on_school_blur)

        # ---- Real-time Preview Panel ----
        preview_outer = tk.LabelFrame(self.page, text=' Madden Preview (Real-time) ',
                                      bg=DARK2, fg=AMBER, font=FONT_HEAD)
        preview_outer.pack(fill='x', padx=20, pady=6)
        
        preview_frame = tk.Frame(preview_outer, bg=DARK2)
        preview_frame.pack(fill='x', padx=10, pady=8)
        
        ovr_lbl = lbl(preview_frame, "Madden OVR: --", font=('Arial', 18, 'bold'), fg=AMBER, bg=DARK2)
        ovr_lbl.pack(side='left', padx=20)
        
        attr_preview_lbl = lbl(preview_frame, "", font=FONT_SMALL, fg=WHITE, bg=DARK2, justify='left')
        attr_preview_lbl.pack(side='left', padx=20, fill='x', expand=True)

        def _update_preview():
            try:
                cfb_attrs = {}
                for k, e in attr_entries.items():
                    try:
                        cfb_attrs[k] = int(e.get() or 75)
                    except:
                        cfb_attrs[k] = 75
                
                pos = pos_var.get()
                cfb_arch = arch_var.get()
                college_ovr = int(inputs['college_ovr'].get() or 75)
                
                # Mock a conversion without saving
                raw = {
                    'draft_year': int(self.year_var.get()),
                    'name': 'Preview',
                    'pos': pos,
                    'cfb_archetype': cfb_arch,
                    'class': cls_var.get(),
                    'college_ovr': college_ovr,
                    'height': inputs['height'].get() or "6'0",
                    'weight': inputs['weight'].get() or '210',
                    'outcome_tag': 'Standard',
                    'dev_trait_choice': dev_var.get(),
                    'cfb_attrs': cfb_attrs,
                    'age': self.engine.calculate_age(cls_var.get()),
                }
                
                # We need to bypass some randomization for stable preview
                # or just use the engine's internal methods
                age = raw['age']
                outcome = 'Standard' if raw['dev_trait_choice'] == 'Auto' else raw['dev_trait_choice']
                if outcome not in ['Standard', 'BUST', 'GEM', 'GENERATIONAL', 'SLEEPER']:
                     outcome = 'Standard'
                
                madden_attrs = self.engine.generate_full_attributes(pos, cfb_arch, cfb_attrs, outcome, age, college_ovr)
                ovr = self.engine.calculate_ovr(pos, madden_attrs, 'Normal')
                
                ovr_lbl.config(text=f"Madden OVR: {ovr}")
                
                # Show top 5 Madden attributes
                sorted_attrs = sorted(madden_attrs.items(), key=lambda x: x[1], reverse=True)
                top_5 = [f"{k}: {v}" for k, v in sorted_attrs[:6] if k != 'Awareness']
                attr_preview_lbl.config(text="Key Stats: " + " | ".join(top_5))
            except Exception as e:
                ovr_lbl.config(text="Madden OVR: --")
                attr_preview_lbl.config(text="")

        # ---- CFB Attribute entry grid ---------------------------------------
        attr_outer = tk.LabelFrame(self.page, text=' CFB 26 Key Attributes ',
                                   bg=DARK2, fg=GREEN, font=FONT_HEAD)
        attr_outer.pack(fill='x', padx=20, pady=6)
        attr_grid  = tk.Frame(attr_outer, bg=DARK2)
        attr_grid.pack(padx=10, pady=8)

        attr_entries = {}

        def _rebuild_attrs():
            for w in attr_grid.winfo_children():
                w.destroy()
            attr_entries.clear()
            pos = pos_var.get()
            arch = arch_var.get()
            
            # Get attributes based on position and archetype
            pos_dict = CFB_INPUT_ATTRIBUTES.get(pos, {})
            keys = pos_dict.get(arch, pos_dict.get('Default', []))
            
            saved_attrs = {}
            if is_edit:
                try:
                    saved_attrs = json.loads(edit_data.get('raw_cfb_json') or '{}')
                    saved_attrs = saved_attrs.get('cfb_attrs', {})
                except Exception:
                    pass

            for idx, key in enumerate(keys):
                r, c = divmod(idx, 4)
                lbl(attr_grid, key+':', bg=DARK2, fg=GREY,
                    font=FONT_SMALL).grid(row=r, column=c*2, sticky='e', padx=4, pady=2)
                default_val = str(saved_attrs.get(key, '75'))
                e = tk.Entry(attr_grid, width=5)
                e.insert(0, default_val)
                e.grid(row=r, column=c*2+1, sticky='w', padx=4, pady=2)
                e.bind('<KeyRelease>', _trigger_preview)
                attr_entries[key] = e

        # ---- Save button ----------------------------------------------------
        def save():
            try:
                pos = pos_var.get()
                name = inputs['name'].get().strip()
                if not name:
                    messagebox.showerror('Error', 'Name is required.', parent=self)
                    return

                cfb_arch = arch_var.get()
                cfb_attrs = {}
                pos_dict = CFB_INPUT_ATTRIBUTES.get(pos, {})
                keys = pos_dict.get(cfb_arch, pos_dict.get('Default', []))
                for k in keys:
                    e = attr_entries.get(k)
                    if e:
                        try:
                            cfb_attrs[k] = int(e.get())
                        except ValueError:
                            cfb_attrs[k] = 75
                    else:
                        cfb_attrs[k] = 75

                raw = {
                    'draft_year': int(self.year_var.get()),
                    'name': name,
                    'pos': pos,
                    'cfb_archetype': arch_var.get(),
                    'school': inputs['school'].get().strip(),
                    'conference': inputs['conference'].get().strip(),
                    'class': cls_var.get(),
                    'college_ovr': int(inputs['college_ovr'].get() or 75),
                    'height': inputs['height'].get() or "6'0",
                    'weight': inputs['weight'].get() or '210',
                    'jersey': inputs['jersey'].get() or '0',
                    'college_jersey': inputs['college_jersey'].get() or '0',
                    'race': race_var.get(),
                    'handedness': hand_var.get() if pos == 'QB' else 'Right',
                    'college_motion': motion_var.get() if pos == 'QB' else '',
                    'proj_round': rnd_var.get(),
                    'dev_trait_choice': dev_var.get(),
                    'pick_number': int(inputs['pick_number'].get() or 0),
                    'cfb_attrs': cfb_attrs,
                    'logo_path': logo_path[0],
                    'portrait_path': portrait_path[0],
                    'awards': {
                        'national_award': nat_award_var.get(),
                        'national_names': selected_nat_awards,
                        'conference_award': conf_award_var.get(),
                        'conference_names': conf_names_var.get(),
                        'all_american': all_amer_var.get()
                    },
                    'stats': {k: v for k, v in stats_vars.items()}
                }

                # If stats were not edited in this session but exist in edit_data, merge them
                if is_edit:
                    old_stats = json.loads(edit_data.get('stats_json', '{}'))
                    for k, v in old_stats.items():
                        if k not in raw['stats']:
                            raw['stats'][k] = v

                used = self.db.get_used_picks(raw['draft_year'], game_version=self.cfb_version_var.get())
                if is_edit:
                    # Remove this player's current pick from "used" so it can be reassigned
                    if edit_data.get('pick_number'):
                        used.discard(edit_data['pick_number'])

                result = self.engine.convert_player(raw, used)

                if is_edit:
                    self.db.update_player(edit_id, result, game_version=self.cfb_version_var.get())
                    messagebox.showinfo('Saved', f'{name} updated!', parent=self)
                else:
                    self.db.save_player(result, game_version=self.cfb_version_var.get())
                    messagebox.showinfo('Saved',
                                        f'{name} added!\n'
                                        f'Pick #{result["pick_number"]} | '
                                        f'{result["dev_trait"]} | OVR {result["ovr"]}',
                                        parent=self)
                    inputs['name'].delete(0, 'end')

            except Exception as ex:
                traceback.print_exc()
                messagebox.showerror('Error', str(ex), parent=self)

        save_row = tk.Frame(self.page, bg=DARK)
        save_row.pack(pady=12)
        btn(save_row, '💾  Save Player', save, bg='#28a745', fg='#000000').pack(
            side='left', padx=10)
        btn(save_row, '📋  View Roster', self.show_roster, bg='#007acc').pack(
            side='left', padx=10)

        # Init
        on_pos_change()
        _update_preview()

    # =========================================================================
    # SCREEN: ROSTER BOARD
    # =========================================================================

    def show_roster(self):
        self._clear()
        year = self.year_var.get()
        self._page_header(f'{year} Draft Board')

        # Year control row
        ctrl = tk.Frame(self.page, bg=DARK)
        ctrl.pack(fill='x', padx=20, pady=4)
        lbl(ctrl, 'Year:', bg=DARK).pack(side='left')
        yr_e = tk.Entry(ctrl, textvariable=self.year_var, width=7)
        yr_e.pack(side='left', padx=6)
        btn(ctrl, 'Load', self.show_roster, bg='#555').pack(side='left', padx=4)
        btn(ctrl, '+ Add Player', self.show_add_player, bg=GREEN).pack(side='right', padx=4)
        btn(ctrl, 'Creation Mode', self.show_creation_mode, bg='#007acc').pack(side='right', padx=4)
        btn(ctrl, 'Dashboard', self.show_dashboard, bg='#555').pack(side='right', padx=4)

        # Treeview
        cols = ('#', 'Jsy', 'Name', 'Pos', 'School', 'Round', 'Tag', 'Dev', 'OVR', 'Arch')
        self._roster_tree = ttk.Treeview(self.page, columns=cols,
                                         show='headings', height=22)
        widths = [45, 38, 160, 45, 130, 90, 110, 90, 45, 140]
        for c, w in zip(cols, widths):
            self._roster_tree.heading(c, text=c,
                                      command=lambda _c=c: self._sort_roster(_c))
            self._roster_tree.column(c, width=w, anchor='center' if c != 'Name' else 'w')

        vsb = ttk.Scrollbar(self.page, orient='vertical',
                            command=self._roster_tree.yview)
        self._roster_tree.configure(yscrollcommand=vsb.set)
        self._roster_tree.pack(side='left', fill='both', expand=True, padx=(20, 0))
        vsb.pack(side='left', fill='y', pady=4)

        # Tag colours
        self._roster_tree.tag_configure('GEN',     foreground='#FFD700')
        self._roster_tree.tag_configure('SLEEPER', foreground='#00ff88')
        self._roster_tree.tag_configure('GEM',     foreground='#a855f7')
        self._roster_tree.tag_configure('BUST',    foreground='#ff4444')
        self._roster_tree.tag_configure('STD',     foreground='#000000')

        self._roster_map = {}
        players = self.db.get_class(year, game_version=self.cfb_version_var.get())
        for p in players:
            tag_map = {
                'GENERATIONAL': 'GEN', 'SLEEPER': 'SLEEPER',
                'GEM': 'GEM', 'BUST': 'BUST',
            }
            tag   = tag_map.get(p.get('outcome_tag', ''), 'STD')
            rnd_label = p.get('proj_round', 'UDFA')
            iid = self._roster_tree.insert('', 'end', tags=(tag,), values=(
                p.get('pick_number', '–'),
                f'#{p.get("jersey")}',
                p['name'],
                p['pos'],
                p.get('school', ''),
                rnd_label,
                p.get('outcome_tag', ''),
                p.get('dev_trait', ''),
                p.get('ovr', ''),
                p.get('madden_archetype', ''),
            ))
            self._roster_map[iid] = p['id']

        self._roster_tree.bind('<Double-1>',
                               lambda e: self._roster_edit())
        # Right-click menu
        rmenu = tk.Menu(self, tearoff=0)
        rmenu.add_command(label='Edit',   command=self._roster_edit)
        rmenu.add_command(label='Delete', command=self._roster_delete)
        self._roster_tree.bind('<Button-3>',
                               lambda e: (
                                   self._roster_tree.selection_set(
                                       self._roster_tree.identify_row(e.y)),
                                   rmenu.tk_popup(e.x_root, e.y_root)))
        self._roster_sort_rev = {}

    def _sort_roster(self, col):
        data = [(self._roster_tree.set(k, col), k)
                for k in self._roster_tree.get_children('')]
        rev = self._roster_sort_rev.get(col, False)

        def key(x):
            try:
                return (0, float(x[0]))
            except (ValueError, TypeError):
                return (1, str(x[0]).lower())

        data.sort(key=lambda x: key(x), reverse=rev)
        for i, (_, k) in enumerate(data):
            self._roster_tree.move(k, '', i)
        self._roster_sort_rev[col] = not rev
        self._roster_tree.heading(col, command=lambda _c=col: self._sort_roster(_c))

    def _roster_edit(self):
        sel = self._roster_tree.selection()
        if sel:
            self.show_add_player(edit_id=self._roster_map[sel[0]])

    def _roster_delete(self):
        sel = self._roster_tree.selection()
        if sel and messagebox.askyesno('Delete', 'Delete this player?', parent=self):
            self.db.delete_player(self._roster_map[sel[0]])
            self._roster_tree.delete(sel[0])

    # =========================================================================
    # SCREEN: CREATION MODE
    # =========================================================================

    def _ask_for_learning_feedback(self, player_id):
        player = self.db.get_player(player_id)
        if not player:
            return

        # Simple prompt to ask if they want to provide feedback
        if not messagebox.askyesno("Learning Feedback", 
                                  f"Would you like to provide the actual Madden ratings for {player['name']}?\nThis helps the app learn and convert more accurately."):
            return

        pos = player['pos']
        # Resolve normalized position for archetypes
        norm = pos
        for alias, base in [
            ('LE', 'DE'), ('RE', 'DE'), ('LOLB', 'OLB'), ('ROLB', 'OLB'),
            ('WILL', 'OLB'), ('SAM', 'OLB'), ('MIKE', 'MLB'),
        ]:
            if pos == alias:
                norm = base
                break

        # Get archetypes for this position
        formulas = RookieEngine.ARCHETYPE_FORMULAS.get(norm, {})
        archetypes = list(formulas.keys())
        
        # Get ALL attributes for the position from MADDEN_ATTRIBUTES
        attrs_to_ask = MADDEN_ATTRIBUTES.get(pos, MADDEN_ATTRIBUTES.get('HB'))
        
        dialog = tk.Toplevel(self)
        dialog.title(f"Feedback: {player['name']} ({pos})")
        dialog.geometry("500x800")
        dialog.configure(bg=DARK)
        dialog.transient(self)
        dialog.grab_set()

        lbl(dialog, f"Enter Actual Madden Ratings for {player['name']}", font=FONT_HEAD).pack(pady=10)
        
        sf = ScrollableFrame(dialog, bg=DARK)
        sf.pack(padx=20, pady=10, fill='both', expand=True)
        form = sf.inner

        arch_entries = {}
        row = 0
        
        # Archetype OVRs
        if archetypes:
            lbl(form, "Actual Archetype Overalls:", font=FONT_BODY, fg=ACCENT).grid(row=row, column=0, columnspan=2, sticky='w', pady=(10, 5))
            row += 1
            
            predicted_attrs = json.loads(player.get('attrs_json', '{}'))
            dev_trait = player.get('dev_trait', 'Normal')
            
            for arch in archetypes:
                tk.Label(form, text=f"{arch} OVR:", bg=DARK, fg=WHITE, font=FONT_BODY).grid(row=row, column=0, sticky='e', pady=5)
                ent = ttk.Entry(form, width=10)
                ent.grid(row=row, column=1, sticky='w', padx=10, pady=5)
                
                # Pre-fill with engine's prediction for this specific archetype
                weights = formulas.get(arch)
                pred_arch_ovr = self.engine._calculate_single_archetype_ovr(predicted_attrs, weights, dev_trait)
                ent.insert(0, str(pred_arch_ovr))
                
                arch_entries[arch] = ent
                row += 1

        # Individual Attributes
        lbl(form, "Actual Individual Attributes:", font=FONT_BODY, fg=ACCENT).grid(row=row, column=0, columnspan=2, sticky='w', pady=(15, 5))
        row += 1
        
        attr_entries = {}
        predicted = json.loads(player.get('attrs_json', '{}'))

        for attr in attrs_to_ask:
            tk.Label(form, text=f"{attr}:", bg=DARK, fg=WHITE, font=FONT_BODY).grid(row=row, column=0, sticky='e', pady=5)
            ent = ttk.Entry(form, width=10)
            ent.grid(row=row, column=1, sticky='w', padx=10, pady=5)
            
            ent.insert(0, str(predicted.get(attr, 70)))
            attr_entries[attr] = ent
            row += 1

        def save_feedback():
            try:
                actual_attrs = {}
                for attr, ent in attr_entries.items():
                    actual_attrs[attr] = int(ent.get())
                
                actual_arch_ovrs = {}
                for arch, ent in arch_entries.items():
                    actual_arch_ovrs[arch] = int(ent.get())
                
                version = getattr(self, 'madden_version_var', None)
                v_str = version.get() if version else 'Madden 26'
                
                self.engine.learn_from_feedback(pos, actual_attrs, player, actual_arch_ovrs, v_str)
                self.db.save_learned_weights(pos, self.engine.learned_offsets[pos])
                
                messagebox.showinfo("Success", "Feedback saved! The converter will now be more accurate for this position.")
                dialog.destroy()
            except ValueError:
                messagebox.showerror("Error", "Please enter valid integer ratings.")

        btn(dialog, "Save Feedback", save_feedback, bg=ACCENT).pack(pady=20)

    def show_creation_mode(self):
        win = tk.Toplevel(self)
        win.title(f'Creation Mode — {self.year_var.get()} Draft Class')
        win.geometry('1440x840')
        win.configure(bg=DARK)
        win.lift()
        win.focus_force()

        year    = self.year_var.get()
        players = self.db.get_class(year)

        paned = tk.PanedWindow(win, orient='horizontal', bg=DARK,
                               sashwidth=5, sashrelief='ridge')
        paned.pack(fill='both', expand=True, padx=4, pady=4)

        # ---- LEFT: checklist ------------------------------------------------
        left = tk.Frame(paned, bg=DARK2, width=460)
        paned.add(left, minsize=300)

        tk.Label(left, text=f'{year} Draft Class',
                 font=FONT_HEAD, bg=DARK2, fg=ACCENT).pack(pady=(8, 2))
        tk.Label(left,
                 text='Pick #1 → #257 | ☑ = created in Madden | Click status to toggle',
                 font=FONT_TINY, bg=DARK2, fg=GREY).pack(pady=(0, 4))

        cols = ('✓', '#', 'Name', 'Pos', 'Round', 'Dev', 'OVR')
        tree = ttk.Treeview(left, columns=cols, show='headings', selectmode='browse')
        widths = [28, 40, 150, 45, 90, 80, 45]
        for c, w in zip(cols, widths):
            tree.column(c, width=w, anchor='center' if c != 'Name' else 'w')
            tree.heading(c, text=c,
                         command=lambda _c=c: _sort(tree, _c, False))

        vsb = ttk.Scrollbar(left, orient='vertical', command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.pack(side='left', fill='both', expand=True, padx=(4, 0), pady=4)
        vsb.pack(side='right', fill='y', pady=4)

        tree.tag_configure('done',  foreground='#555', font=('Arial', 10, 'overstrike'))
        tree.tag_configure('gen',   foreground='#FFD700', font=FONT_BODY)
        tree.tag_configure('bust',  foreground='#ff4444', font=FONT_BODY)
        tree.tag_configure('sleep', foreground='#00ff88', font=FONT_BODY)
        tree.tag_configure('gem',   foreground='#a855f7', font=FONT_BODY)
        tree.tag_configure('std',   foreground='#000000',     font=FONT_BODY)

        checklist_map = {}

        def _sort(tv, col, rev):
            data = [(tv.set(k, col), k) for k in tv.get_children('')]

            def key(x):
                try:
                    return (0, float(x[0].replace('☑', '').replace('☐', '').strip()))
                except (ValueError, TypeError):
                    return (1, str(x[0]).lower())

            data.sort(key=lambda x: key(x), reverse=rev)
            for i, (_, k) in enumerate(data):
                tv.move(k, '', i)
            tv.heading(col, command=lambda: _sort(tv, col, not rev))

        def _load_list():
            for i in tree.get_children():
                tree.delete(i)
            checklist_map.clear()
            ps = self.db.get_class(year, game_version=self.cfb_version_var.get())
            if not ps:
                return
            for p in ps:
                done  = p.get('is_created', 0) == 1
                icon  = '☑' if done else '☐'
                otag  = p.get('outcome_tag', 'Standard')
                if done:
                    vis_tag = 'done'
                elif otag == 'GENERATIONAL':
                    vis_tag = 'gen'
                elif otag == 'BUST':
                    vis_tag = 'bust'
                elif otag == 'SLEEPER':
                    vis_tag = 'sleep'
                elif otag == 'GEM':
                    vis_tag = 'gem'
                else:
                    vis_tag = 'std'

                iid = tree.insert('', 'end', tags=(vis_tag,), values=(
                    icon,
                    p.get('pick_number', '–'),
                    p['name'],
                    p['pos'],
                    p.get('proj_round', ''),
                    p.get('dev_trait', ''),
                    p.get('ovr', ''),
                ))
                checklist_map[iid] = {'id': p['id'], 'created': p.get('is_created', 0)}

            if tree.get_children():
                first = tree.get_children()[0]
                tree.selection_set(first)
                _on_select(None)

        # ---- RIGHT: player detail -------------------------------------------
        right = tk.Frame(paned, bg=DARK)
        paned.add(right)

        header_f = tk.Frame(right, bg=DARK)
        header_f.pack(fill='x', padx=16, pady=8)
        det_name = tk.Label(header_f, text='Select a Player',
                            font=FONT_TITLE, bg=DARK, fg=WHITE)
        det_name.pack(side='left', fill='x')
        det_logo = tk.Label(header_f, bg=DARK)
        det_logo.pack(side='right')

        detail_scroll = ScrollableFrame(right, bg=DARK)
        detail_scroll.pack(fill='both', expand=True, padx=6, pady=4)
        det = detail_scroll.inner

        def _show_detail(p):
            for w in det.winfo_children():
                w.destroy()

            det_name.config(
                text=f'{p["name"]}  —  Pick #{p.get("pick_number","?")}  |  '
                     f'{p.get("dev_trait","?")}  |  {p.get("ovr","?")} OVR')

            # Logo
            lp = p.get('logo_path', '')
            if lp and os.path.exists(lp) and HAS_IMG_LIBS:
                try:
                    img = Image.open(lp).convert('RGBA')
                    img.thumbnail((60, 60))
                    ph = ImageTk.PhotoImage(img)
                    det_logo.config(image=ph)
                    det_logo.image = ph
                except Exception:
                    det_logo.config(image='')
            else:
                det_logo.config(image='')

            # Portrait
            pp = p.get('portrait_path', '')
            if pp and os.path.exists(pp) and HAS_IMG_LIBS:
                try:
                    img = Image.open(pp).resize((130, 180))
                    ph  = ImageTk.PhotoImage(img)
                    tk.Label(det, image=ph, bg=DARK).pack(side='right',
                                                          anchor='n', padx=16, pady=8)
                    det.image = ph  # keep ref
                except Exception:
                    pass

            # Bio section
            bio_f = tk.LabelFrame(det, text=' Bio ', bg=DARK, fg=ACCENT, font=FONT_HEAD)
            bio_f.pack(fill='x', pady=4)

            def mf(parent, lbl_txt, val, r, c):
                tk.Label(parent, text=lbl_txt, font=FONT_SMALL, bg=DARK,
                         fg=GREY).grid(row=r, column=c*2, sticky='e', padx=5, pady=2)
                tk.Label(parent, text=str(val), font=FONT_BODY, bg=DARK,
                         fg=WHITE).grid(row=r, column=c*2+1, sticky='w', padx=5, pady=2)

            mf(bio_f, 'Position:', p['pos'],                 0, 0)
            mf(bio_f, 'School:',   p.get('school',''),       0, 1)
            mf(bio_f, 'Class:',    p.get('class_year',''),   0, 2)
            mf(bio_f, 'Height:',   p.get('height',''),       1, 0)
            mf(bio_f, 'Weight:',   p.get('weight',''),       1, 1)
            mf(bio_f, 'Age:',      p.get('age',''),          1, 2)
            mf(bio_f, 'Jersey:', f'#{p.get("jersey", 0)}', 2, 0)
            mf(bio_f, 'College #:', f'#{p.get("college_jersey", 0)}', 2, 1)
            mf(bio_f, 'Race:', p.get('race', ''), 2, 2)
            mf(bio_f, 'Round:',    p.get('proj_round',''),   3, 2)
            mf(bio_f, 'CFB Arch:', p.get('cfb_archetype',''),3, 0)
            mf(bio_f, 'M26 Arch:', p.get('madden_archetype',''), 3, 1)
            mf(bio_f, 'Outcome:',  p.get('outcome_tag',''),  4, 2)
            mf(bio_f, 'Conference:', p.get('conference', 'None'), 4, 1)

            # Awards & Stats section
            aw_f = tk.LabelFrame(det, text=' Awards & Stats ', bg=DARK, fg=ACCENT, font=FONT_HEAD)
            aw_f.pack(fill='x', pady=4)

            # Flatten awards
            try:
                awards = json.loads(p.get('awards_json', '{}'))
                stats = json.loads(p.get('stats_json', '{}'))
            except:
                awards, stats = {}, {}

            aw_str = []
            if awards.get('national_award'):
                names = awards.get('national_names')
                if isinstance(names, list):
                    aw_str.extend(names)
                elif names:
                    aw_str.append(names)
                else:
                    aw_str.append("National Award")
            if awards.get('all_american'): aw_str.append("All-American")
            if awards.get('conference_award'):
                name = awards.get('conference_names')
                aw_str.append(f"Conference Award ({name})" if name else "Conference Award")
            
            tk.Label(aw_f, text="Awards: " + (", ".join(aw_str) if aw_str else "None"),
                     font=FONT_SMALL, bg=DARK, fg=WHITE).pack(anchor='w', padx=10, pady=2)
            
            # Show top stats if they exist
            stat_items = []
            for k, v in stats.items():
                if isinstance(v, dict):
                    val = v.get('val', '0')
                    is_career = v.get('is_career', False)
                    if val and val != '0':
                        suffix = ' (Career)' if is_career else ''
                        stat_items.append(f"{k.replace('_', ' ').title()}: {val}{suffix}")
                elif v and v != '0':
                    stat_items.append(f"{k.replace('_', ' ').title()}: {v}")
            
            if stat_items:
                st_txt = "Stats: " + " | ".join(stat_items)
                tk.Label(aw_f, text=st_txt, font=FONT_TINY, bg=DARK, fg=GREY, wraplength=800, justify='left').pack(anchor='w', padx=10, pady=2)
            else:
                tk.Label(aw_f, text="Stats: None provided", font=FONT_TINY, bg=DARK, fg=GREY).pack(anchor='w', padx=10, pady=2)

            if p['pos'] == 'QB':
                mf(bio_f, 'Throws:',   p.get('handedness','Right'),    4, 0)
                mf(bio_f, 'Style:',    p.get('throwing_style',''),     4, 1)

            # Attributes section
            attrs_f = tk.LabelFrame(det, text=' Madden 26 Attributes ',
                                    bg=DARK, fg=GREEN, font=FONT_HEAD)
            attrs_f.pack(fill='x', pady=4)

            try:
                attrs = json.loads(p.get('attrs_json', '{}'))
            except Exception:
                attrs = {}

            athletic = ['Speed','Acceleration','Agility','Strength',
                        'Jumping','Stamina','Injury','Awareness']
            r_a = 0
            for i, k in enumerate(athletic):
                if k in attrs:
                    col = i % 4
                    row = i // 4
                    f   = tk.Frame(attrs_f, bg='#2a2a2a', padx=4, pady=4,
                                   relief='solid', borderwidth=1)
                    f.grid(row=row, column=col, padx=8, pady=6, sticky='ew')
                    tk.Label(f, text=k.upper(), bg='#2a2a2a', fg=GREY,
                             font=FONT_TINY).pack()
                    v   = attrs[k]
                    col_v = '#00ff00' if v >= 90 else ('#ffff00' if v >= 80 else WHITE)
                    tk.Label(f, text=str(v), bg='#2a2a2a', fg=col_v,
                             font=('Arial', 16, 'bold')).pack()
                    r_a = max(r_a, row + 1)

            tk.Label(attrs_f, text='— Positional Skills —',
                     bg=DARK, fg=GREY).grid(row=r_a, column=0, columnspan=4, pady=6)

            pos_attrs = {k: v for k, v in attrs.items() if k not in athletic}
            s_r = r_a + 1
            for i, (k, v) in enumerate(pos_attrs.items()):
                col = i % 4
                row = s_r + i // 4
                col_v = '#00ff00' if v >= 90 else ('#ffff00' if v >= 80 else WHITE)
                tk.Label(attrs_f, text=f'{k}: ',
                         font=FONT_SMALL, bg=DARK, fg=GREY).grid(
                    row=row, column=col*2 if col < 2 else col*2,
                    sticky='e', padx=4, pady=1)
                tk.Label(attrs_f, text=str(v),
                         font=FONT_SMALL, bg=DARK, fg=col_v).grid(
                    row=row, column=col*2+1 if col < 2 else col*2+1,
                    sticky='w', padx=4, pady=1)

            # Equipment section
            equip_f = tk.LabelFrame(det, text=' Equipment & Style ',
                                    bg=DARK, fg=AMBER, font=FONT_HEAD)
            equip_f.pack(fill='x', pady=4)

            # Abbreviated Attribute Block (SPD, ACC, AGI, COD, ...)
            abbrev_f = tk.LabelFrame(det, text=' Madden 26 Attribute Codes (abbrev.) ',
                                     bg=DARK, fg='#00ffcc', font=FONT_HEAD)
            abbrev_f.pack(fill='x', pady=4)
            try:
                abbrev_attrs = json.loads(p.get('abbrev_attrs_json', '{}'))
            except Exception:
                abbrev_attrs = {}

            abbrev_order = [
                'OVR', 'SPD', 'ACC', 'AGI', 'COD', 'STR', 'AWR',
                'CAR', 'BCV', 'BTK', 'TRK', 'SFA', 'SPM', 'JKM',
                'CTH', 'CIT', 'SPC', 'SRR', 'MRR', 'DRR', 'RLS', 'JMP',
                'THP', 'SAC', 'MAC', 'DAC', 'RUN', 'TUP', 'BSK', 'PAC',
                'PBK', 'PBP', 'PBF', 'RBK', 'RBP', 'RBF', 'LBK', 'IBL',
                'PRC', 'TAK', 'POW', 'BSH', 'FMV', 'PMV', 'PUR',
                'MCV', 'ZCV', 'PRS', 'RET', 'KPW', 'KAC',
                'STA', 'TGH', 'INJ', 'LS',
            ]
            COLS_PER_ROW = 9
            for i, abbr in enumerate(abbrev_order):
                val = abbrev_attrs.get(abbr)
                if val is None:
                    continue
                r = i // COLS_PER_ROW
                c = i % COLS_PER_ROW
                cell = tk.Frame(abbrev_f, bg='#1a2a2a', padx=3, pady=3,
                                relief='solid', borderwidth=1)
                cell.grid(row=r, column=c, padx=4, pady=4, sticky='ew')
                tk.Label(cell, text=abbr, bg='#1a2a2a', fg='#00ffcc',
                         font=FONT_TINY).pack()
                col_v = ('#00ff00' if val >= 90
                         else ('#ffff00' if val >= 80
                               else ('#ffffff' if val >= 70 else '#888888')))
                tk.Label(cell, text=str(val), bg='#1a2a2a', fg=col_v,
                         font=('Arial', 13, 'bold')).pack()

            try:
                equip = json.loads(p.get('equipment_json', '{}'))
            except Exception:
                equip = {}

            equip_labels = {
                'helmet':    'Helmet',    'facemask':  'Facemask',
                'visor':     'Visor',     'gloves':    'Gloves',
                'shoe_brand':'Shoes',     'shoe_cut':  'Shoe Cut',
                'towel':     'Towel',     'sleeves':   'Sleeves',
                'spat':      'Spat/Tape', 'wristband': 'Wristband',
            }
            for i, (key, label) in enumerate(equip_labels.items()):
                val = equip.get(key, '—')
                r   = i // 2
                c   = i % 2
                tk.Label(equip_f, text=f'{label}:', font=FONT_SMALL,
                         bg=DARK, fg=GREY).grid(row=r, column=c*2,
                                                sticky='e', padx=6, pady=2)
                tk.Label(equip_f, text=str(val), font=FONT_SMALL,
                         bg=DARK, fg=WHITE).grid(row=r, column=c*2+1,
                                                 sticky='w', padx=6, pady=2)

        def _on_select(event):
            sel = tree.selection()
            if not sel:
                return
            iid     = sel[0]
            db_id   = checklist_map[iid]['id']
            player  = self.db.get_player(db_id)
            if player:
                _show_detail(player)

        def _toggle(event):
            region = tree.identify('region', event.x, event.y)
            col    = tree.identify_column(event.x)
            if region != 'cell' or col != '#1':
                return
            sel = tree.selection()
            if not sel:
                return
            iid  = sel[0]
            d    = checklist_map[iid]
            
            # Check if we are marking as created (from False to True)
            if not d['created']:
                self._ask_for_learning_feedback(d['id'])
                
            new  = self.db.toggle_created(d['id'], d['created'])
            checklist_map[iid]['created'] = new
            icon = '☑' if new else '☐'
            vals = list(tree.item(iid, 'values'))
            vals[0] = icon
            otag = self.db.get_player(d['id']).get('outcome_tag', 'Standard')
            if new:
                vis = 'done'
            elif otag == 'GENERATIONAL':
                vis = 'gen'
            elif otag == 'BUST':
                vis = 'bust'
            elif otag == 'SLEEPER':
                vis = 'sleep'
            elif otag == 'GEM':
                vis = 'gem'
            else:
                vis = 'std'
            tree.item(iid, values=vals, tags=(vis,))

        tree.bind('<<TreeviewSelect>>', _on_select)
        tree.bind('<ButtonRelease-1>', _toggle)
        _load_list()

    # =========================================================================
    # SCREEN: DASHBOARD
    # =========================================================================

    def show_internet_settings(self):
        self._clear()
        self._page_header("Internet & Data Collection", "Configure how the app learns from external NFL data")
        
        container = tk.Frame(self.page, bg=DARK)
        container.pack(fill='both', expand=True, padx=20, pady=20)
        
        # 1. Connection Toggle
        conn_f = tk.LabelFrame(container, text=" Connectivity ", bg=DARK, fg=ACCENT, font=FONT_HEAD, padx=15, pady=15)
        conn_f.pack(fill='x', pady=(0, 20))
        
        tk.Checkbutton(conn_f, text="Allow app to connect to the internet", 
                       variable=self.internet_enabled_var, bg=DARK, fg=WHITE, 
                       selectcolor=DARK, activebackground=DARK, font=FONT_BODY,
                       command=self._save_config).pack(anchor='w')
        
        lbl(conn_f, "Enabling this allows the app to fetch current NFL draft orders, \nrookie ratings, and combine results to improve conversion accuracy.",
            fg=GREY, font=FONT_SMALL, justify='left').pack(anchor='w', padx=25, pady=(5, 0))
            
        # 2. Data Collection Types
        data_f = tk.LabelFrame(container, text=" Information to Collect ", bg=DARK, fg=ACCENT, font=FONT_HEAD, padx=15, pady=15)
        data_f.pack(fill='x', pady=(0, 20))
        
        types = [
            ('nfl_draft', "Current NFL Team Draft Positions", "Learns which teams are drafting at which spots currently."),
            ('rookie_ratings', "Current NFL Rookie Ratings", "Compares Madden ratings to college production to refine attributes."),
            ('combine_stats', "Combine & Pro Day Results", "Uses measurements and athletic testing to better scale physical ratings.")
        ]
        
        for key, title, desc in types:
            frame = tk.Frame(data_f, bg=DARK)
            frame.pack(fill='x', pady=5)
            
            cb = tk.Checkbutton(frame, text=title, variable=self.data_collection_vars[key],
                                bg=DARK, fg=WHITE, selectcolor=DARK, activebackground=DARK,
                                font=FONT_BODY, command=self._save_config)
            cb.pack(anchor='w')
            
            lbl(frame, desc, fg=GREY, font=FONT_TINY).pack(anchor='w', padx=25)

        # 3. Actions
        action_f = tk.Frame(container, bg=DARK)
        action_f.pack(fill='x', pady=10)
        
        self.sync_status_var = tk.StringVar(value="Last sync: Never")
        lbl(action_f, textvariable=self.sync_status_var, fg=GREY, font=FONT_TINY).pack(side='bottom', anchor='w', pady=(10, 0))

        def run_update():
            if not self.internet_enabled_var.get():
                messagebox.showwarning("Internet Disabled", "Please enable internet connection above first.")
                return
            
            # Show a confirmation/educational dialog about what's happening
            msg = "The app will now attempt to connect to the internet to gather:\n\n"
            if self.data_collection_vars['nfl_draft'].get(): msg += "• Current NFL Draft Order\n"
            if self.data_collection_vars['rookie_ratings'].get(): msg += "• Madden Rookie Ratings\n"
            if self.data_collection_vars['combine_stats'].get(): msg += "• Combine/Pro Day Data\n"
            
            msg += "\nThis data will be used to train the app's internal model for more accurate OVR and Draft Pick assignment.\n\nProceed?"
            
            if not messagebox.askyesno("Confirm Data Sync", msg):
                return

            def _thread():
                self.sync_status_var.set("Syncing data... please wait.")
                try:
                    results = self.engine.sync_external_data(
                        collect_draft=self.data_collection_vars['nfl_draft'].get(),
                        collect_ratings=self.data_collection_vars['rookie_ratings'].get(),
                        collect_combine=self.data_collection_vars['combine_stats'].get()
                    )
                    
                    self.sync_status_var.set(f"Last sync: {results.get('timestamp', 'Just now')}")
                    messagebox.showinfo("Sync Complete", 
                                       f"Successfully synchronized data!\n\n"
                                       f"• Draft positions updated: {results.get('draft_count', 0)}\n"
                                       f"• Rating samples collected: {results.get('rating_count', 0)}\n"
                                       f"• Combine metrics refined: {results.get('combine_count', 0)}")
                except Exception as e:
                    self.sync_status_var.set("Sync failed.")
                    messagebox.showerror("Sync Error", f"Failed to gather data: {str(e)}")

            threading.Thread(target=_thread, daemon=True).start()
            
        btn(action_f, "🔄 Sync NFL Data Now", run_update, bg=BLUE).pack(side='left', padx=5)
        btn(action_f, "Back to Roster", self.show_roster, bg=DARK2).pack(side='left', padx=5)

    def show_dashboard(self):
        self._clear()
        year  = self.year_var.get()
        stats = self.db.get_stats(year, game_version=self.cfb_version_var.get())
        self._page_header(f'{year} Class Dashboard',
                          f'{stats["total"]} players')

        # Summary cards
        card_row = tk.Frame(self.page, bg=DARK)
        card_row.pack(fill='x', padx=20, pady=10)

        def card(parent, title, value, color):
            outer = tk.Frame(parent, bg=color, padx=2, pady=2)
            outer.pack(side='left', expand=True, fill='both', padx=8)
            inner = tk.Frame(outer, bg=DARK2)
            inner.pack(fill='both', expand=True)
            lbl(inner, title,       bg=DARK2, fg=GREY, font=FONT_SMALL).pack(pady=(8, 0))
            lbl(inner, str(value),  bg=DARK2, fg=WHITE,
                font=('Arial', 26, 'bold')).pack(pady=(0, 8))

        card(card_row, 'Total Players',  stats['total'],   '#007acc')
        card(card_row, 'Average OVR',    stats['avg_ovr'], '#28a745')
        card(card_row, 'Draft Year',     year,             '#555')

        split = tk.Frame(self.page, bg=DARK)
        split.pack(fill='both', expand=True, padx=20, pady=10)

        # Position breakdown
        pos_f = tk.LabelFrame(split, text=' Position Breakdown ',
                              bg=DARK, fg=ACCENT, font=FONT_HEAD)
        pos_f.pack(side='left', fill='both', expand=True, padx=(0, 8))

        sorted_pos = sorted(stats.get('pos_counts', []),
                            key=lambda x: x[1], reverse=True)
        for i, (p, cnt) in enumerate(sorted_pos):
            bg = '#252525' if i % 2 == 0 else DARK
            rf = tk.Frame(pos_f, bg=bg)
            rf.pack(fill='x')
            lbl(rf, p,       bg=bg, fg=WHITE, font=FONT_BODY).pack(
                side='left',  padx=12, pady=2)
            lbl(rf, str(cnt),bg=bg, fg=ACCENT, font=FONT_BODY).pack(
                side='right', padx=12, pady=2)

        # Dev trait breakdown
        dev_f = tk.LabelFrame(split, text=' Dev Trait Breakdown ',
                              bg=DARK, fg=AMBER, font=FONT_HEAD)
        dev_f.pack(side='right', fill='both', expand=True, padx=(8, 0))

        dev_colors = {
            'X-Factor': '#FFD700', 'Superstar': '#a855f7',
            'Star': '#00bfff',     'Normal': WHITE,
        }
        for dev, cnt in stats.get('dev_counts', []):
            rf = tk.Frame(dev_f, bg=DARK2)
            rf.pack(fill='x', pady=1)
            color = dev_colors.get(dev, WHITE)
            lbl(rf, dev,      bg=DARK2, fg=color,  font=FONT_BODY).pack(
                side='left',  padx=12, pady=3)
            lbl(rf, str(cnt), bg=DARK2, fg=WHITE,  font=FONT_BODY).pack(
                side='right', padx=12, pady=3)

    # =========================================================================
    # SCREEN: CONVERSION SETTINGS
    # =========================================================================

    def show_conversion_settings(self):
        self._clear()
        self._page_header('Conversion Settings', 'Adjust how CFB ratings map to Madden')

        inner = self.page
        inner.configure(bg=DARK)

        # Help Text
        help_txt = ("Adjust retention, boosts, and draft-wide settings.\n"
                    "Regen Class: Applies these settings (and learned feedback) to all players in the current year.")
        lbl(inner, help_txt, fg=GREY, font=FONT_SMALL, justify='left').pack(pady=(0, 20), anchor='w', padx=20)

        settings = self.engine.conversion_settings
        
        # 0. Version Settings
        v_frame = tk.LabelFrame(inner, text=" Game Versions ", bg=DARK, fg=WHITE, font=FONT_HEAD, padx=10, pady=10)
        v_frame.pack(fill='x', pady=5, padx=20)
        
        lbl(v_frame, "CFB Version:", bg=DARK, width=30, anchor='w').grid(row=0, column=0, padx=5, pady=2)
        cfb_v_combo = ttk.Combobox(v_frame, textvariable=self.cfb_version_var, values=['CFB 25', 'CFB 26', 'CFB 27'], state='readonly', width=12)
        cfb_v_combo.grid(row=0, column=1, padx=5, pady=2)
        cfb_v_combo.bind("<<ComboboxSelected>>", lambda e: self._on_version_change())
        
        lbl(v_frame, "Madden Version:", bg=DARK, width=30, anchor='w').grid(row=1, column=0, padx=5, pady=2)
        madden_v_combo = ttk.Combobox(v_frame, textvariable=self.madden_version_var, values=['Madden 25', 'Madden 26', 'Madden 27'], state='readonly', width=12)
        madden_v_combo.grid(row=1, column=1, padx=5, pady=2)
        madden_v_combo.bind("<<ComboboxSelected>>", lambda e: self._on_version_change())

        # 1. Draft-Wide Settings
        d_frame = tk.LabelFrame(inner, text=" Draft Global Settings ", bg=DARK, fg=AMBER, font=FONT_HEAD, padx=10, pady=10)
        d_frame.pack(fill='x', pady=5, padx=20)

        def create_entry(parent, label, val, row):
            lbl(parent, label, bg=DARK, width=30, anchor='w').grid(row=row, column=0, padx=5, pady=2)
            e = tk.Entry(parent, width=10)
            e.insert(0, str(val))
            e.grid(row=row, column=1, padx=5, pady=2)
            return e

        max_ovr_e = create_entry(d_frame, "Max Draft OVR:", settings.get('draft', {}).get('max_ovr', 83), 0)
        pro_readiness_e = create_entry(d_frame, "Pro Readiness Boost (pts):", settings.get('draft', {}).get('pro_readiness', 2.0), 1)
        bust_e = create_entry(d_frame, "Global Bust Intensity (higher=more):", settings.get('draft', {}).get('bust_count', 15), 2)
        sleepers_e = create_entry(d_frame, "Sleepers Per Round (after Rd 1):", settings.get('draft', {}).get('sleepers_per_round', 2), 3)
        busts_early_e = create_entry(d_frame, "Busts Per Round (1st 3 Rounds):", settings.get('draft', {}).get('busts_per_round_1_3', 3), 4)

        # 2. Retention Rates
        ret_frame = tk.LabelFrame(inner, text=" Retention Rates ", bg=DARK, fg=ACCENT, font=FONT_HEAD, padx=10, pady=10)
        ret_frame.pack(fill='x', pady=5, padx=20)
        ath_e = create_entry(ret_frame, "Athletic Retention (SPD/ACC):", settings['retention']['athletic'], 0)
        skl_e = create_entry(ret_frame, "Skill Retention (Positional):", settings['retention']['skill'], 1)

        # 3. Archetype Boosts
        bst_frame = tk.LabelFrame(inner, text=" Archetype Boosts ", bg=DARK, fg=GREEN, font=FONT_HEAD, padx=10, pady=10)
        bst_frame.pack(fill='x', pady=5, padx=20)
        pri_e = create_entry(bst_frame, "Primary Attribute Boost:", settings['boosts']['primary'], 0)
        sec_e = create_entry(bst_frame, "Secondary Attribute Boost:", settings['boosts']['secondary'], 1)
        pen_e = create_entry(bst_frame, "Non-Archetype Penalty:", settings['boosts']['penalty'], 2)

        # 4. Rating Nerfs
        nerf_frame = tk.LabelFrame(inner, text=" Conversion Adjustments ", bg=DARK, fg=RED, font=FONT_HEAD, padx=10, pady=10)
        nerf_frame.pack(fill='x', pady=5, padx=20)
        adj = settings.get('adjustments', {})
        g_nerf_e = create_entry(nerf_frame, "Global Rating Nerf (points):", adj.get('global_nerf', 0.0), 0)
        i_nerf_e = create_entry(nerf_frame, "User Input Nerf (points):", adj.get('input_nerf', 2.0), 1)

        # 5. Fine-Grained Adjustments (UI)
        adv_frame = tk.LabelFrame(inner, text=" Advanced Adjustments ", bg=DARK, fg=GREY, font=FONT_HEAD, padx=10, pady=10)
        adv_frame.pack(fill='x', pady=5, padx=20)
        
        # Tabs for Positional, Archetype, Individual, Conferences
        tabs = ttk.Notebook(adv_frame)
        tabs.pack(fill='both', expand=True, pady=5)
        
        # Data storage for adjustments
        pos_adjs = copy.deepcopy(adj.get('positional', {}))
        arch_adjs = copy.deepcopy(adj.get('archetype', {}))
        ind_adjs = copy.deepcopy(adj.get('individual', {}))
        conf_prestige = copy.deepcopy(settings.get('conferences', {
            'SEC': 2.5, 'Big Ten': 2.5, 'Big 12': 1.5, 'ACC': 1.5, 
            'Pac-12': 1.2, 'AAC': 0.5, 'MWC': 0.3, 'MAC': -0.5, 
            'Sun Belt': -0.5, 'C-USA': -0.8, 'Independents': 1.0
        }))

        def create_adj_ui(parent, current_adjs, all_categories, all_attrs_func):
            # Category selection (Position or Archetype)
            top = tk.Frame(parent, bg=DARK)
            top.pack(fill='x', padx=5, pady=5)
            
            lbl(top, "Select Category:", bg=DARK).pack(side='left', padx=5)
            cat_var = tk.StringVar()
            cat_combo = ttk.Combobox(top, textvariable=cat_var, values=sorted(all_categories), state='readonly')
            cat_combo.pack(side='left', padx=5)
            
            attr_frame = tk.Frame(parent, bg=DARK)
            attr_frame.pack(fill='both', expand=True, padx=5, pady=5)
            
            attr_entries = {} # {attr: entry}

            def refresh_attrs(*args):
                for child in attr_frame.winfo_children():
                    child.destroy()
                attr_entries.clear()
                
                cat = cat_var.get()
                if not cat: return
                
                attrs = all_attrs_func(cat)
                cat_data = current_adjs.get(cat, {})
                
                # Grid for attributes
                for i, attr in enumerate(sorted(attrs)):
                    r, c = divmod(i, 2)
                    f = tk.Frame(attr_frame, bg=DARK)
                    f.grid(row=r, column=c, sticky='w', padx=10, pady=2)
                    
                    lbl(f, f"{attr}:", bg=DARK, width=20, anchor='w', font=FONT_SMALL).pack(side='left')
                    e = tk.Entry(f, width=5)
                    e.insert(0, str(cat_data.get(attr, 0.0)))
                    e.pack(side='left', padx=2)
                    attr_entries[attr] = e

            def save_current_cat():
                cat = cat_var.get()
                if not cat: return
                new_vals = {}
                for attr, e in attr_entries.items():
                    try:
                        val = float(e.get())
                        if val != 0.0:
                            new_vals[attr] = val
                    except ValueError:
                        pass
                if new_vals:
                    current_adjs[cat] = new_vals
                elif cat in current_adjs:
                    del current_adjs[cat]

            cat_var.trace_add('write', lambda *a: (save_current_cat(), refresh_attrs(*a)))
            if all_categories:
                cat_combo.set(all_categories[0])
            
            return save_current_cat

        # 5a. Positional Tab
        pos_tab = tk.Frame(tabs, bg=DARK)
        tabs.add(pos_tab, text=' Positional ')
        save_pos = create_adj_ui(pos_tab, pos_adjs, list(MADDEN_ATTRIBUTES.keys()), 
                                 lambda p: MADDEN_ATTRIBUTES.get(p, []))

        # 5b. Archetype Tab
        arch_tab = tk.Frame(tabs, bg=DARK)
        tabs.add(arch_tab, text=' Archetype ')
        all_archs = set()
        for a_list in CFB_ARCHETYPES.values():
            for a in a_list: all_archs.add(a)
        
        def get_arch_attrs(arch):
            # Find which position this archetype belongs to
            attrs = set()
            for pos, archs in CFB_ARCHETYPES.items():
                if arch in archs:
                    for a in MADDEN_ATTRIBUTES.get(pos, []):
                        attrs.add(a)
            return list(attrs)
            
        save_arch = create_adj_ui(arch_tab, arch_adjs, list(all_archs), get_arch_attrs)

        # 5c. Individual (Global Attribute) Tab
        ind_tab = tk.Frame(tabs, bg=DARK)
        tabs.add(ind_tab, text=' Global Attribute ')
        ind_inner = tk.Frame(ind_tab, bg=DARK)
        ind_inner.pack(fill='both', expand=True, padx=10, pady=10)
        
        all_unique_attrs = set()
        for a_list in MADDEN_ATTRIBUTES.values():
            for a in a_list: all_unique_attrs.add(a)
        
        ind_entries = {}
        for i, attr in enumerate(sorted(all_unique_attrs)):
            r, c = divmod(i, 3)
            f = tk.Frame(ind_inner, bg=DARK)
            f.grid(row=r, column=c, sticky='w', padx=5, pady=1)
            lbl(f, f"{attr}:", bg=DARK, width=15, anchor='w', font=FONT_TINY).pack(side='left')
            e = tk.Entry(f, width=4)
            e.insert(0, str(ind_adjs.get(attr, 0.0)))
            e.pack(side='left')
            ind_entries[attr] = e

        # 5d. OVR Formula Tab
        ovr_tab = tk.Frame(tabs, bg=DARK)
        tabs.add(ovr_tab, text=' OVR Formula ')

        # Help / Instructions at the top
        ovr_help = tk.LabelFrame(ovr_tab, text=" How OVR is Calculated ", bg=DARK, fg=ACCENT, font=FONT_HEAD, padx=10, pady=5)
        ovr_help.pack(fill='x', padx=10, pady=5)
        
        help_text = (
            "• Weights: Madden calculates OVR by multiplying each attribute by its weight.\n"
            "• Example: If 'Speed' has a weight of 0.20 and a player has 90 Speed, it contributes 18 points (90 x 0.20) to the OVR.\n"
            "• Weight Range: Most weights fall between 0.05 (minor) and 0.40 (critical). The sum of weights usually exceeds 1.0.\n"
            "• Highest Wins: The engine scores every archetype for a position; the highest score becomes the player's OVR.\n"
            "• Awareness Gate: Awareness is critical. If AWR is low, it heavily drags down the final OVR regardless of other stats.\n"
            "• Rookie Penalty: A flat -6 point penalty is applied to all rookies to reflect their lack of NFL experience.\n"
            "• Dev Trait Caps: Final OVR is capped by development trait (Normal: 74, Star: 78, Super: 82, X-Factor: 86)."
        )
        lbl(ovr_help, help_text, bg=DARK, fg=WHITE, font=FONT_TINY, justify='left').pack(anchor='w')
        
        ovr_formulas = copy.deepcopy(settings.get('ovr_formulas', {}))
        
        # Re-using the logic from RookieEngine.calculate_ovr's alias normalization
        POS_GROUPS = {
            'QB': ['QB'],
            'HB': ['HB'],
            'FB': ['FB'],
            'WR': ['WR'],
            'TE': ['TE'],
            'OT': ['LT', 'RT', 'OT'],
            'G': ['LG', 'RG', 'G'],
            'C': ['C'],
            'DE': ['LE', 'RE', 'DE'],
            'DT': ['DT'],
            'OLB': ['LOLB', 'ROLB', 'WILL', 'SAM', 'OLB'],
            'MLB': ['MIKE', 'MLB'],
            'CB': ['CB'],
            'FS': ['FS'],
            'SS': ['SS'],
            'K': ['K'],
            'P': ['P']
        }
        
        ovr_top = tk.Frame(ovr_tab, bg=DARK)
        ovr_top.pack(fill='x', padx=5, pady=5)
        
        lbl(ovr_top, "Position Group:", bg=DARK).pack(side='left', padx=5)
        ovr_pos_var = tk.StringVar()
        ovr_pos_combo = ttk.Combobox(ovr_top, textvariable=ovr_pos_var, values=sorted(list(POS_GROUPS.keys())), state='readonly')
        ovr_pos_combo.pack(side='left', padx=5)
        
        lbl(ovr_top, "Archetype:", bg=DARK).pack(side='left', padx=5)
        ovr_arch_var = tk.StringVar()
        ovr_arch_combo = ttk.Combobox(ovr_top, textvariable=ovr_arch_var, state='readonly')
        ovr_arch_combo.pack(side='left', padx=5)
        
        ovr_weight_frame = tk.Frame(ovr_tab, bg=DARK)
        ovr_weight_frame.pack(fill='both', expand=True, padx=5, pady=5)
        
        ovr_weight_entries = {}

        def refresh_ovr_archs(*args):
            pos_group = ovr_pos_var.get()
            if not pos_group: return
            
            # We need the default formulas to show something if user hasn't customized
            # I'll need to make ARCHETYPE_FORMULAS accessible.
            # For now I will mock the list of archetypes based on position
            dummy_engine = RookieEngine()
            # This is a bit hacky but we need to see what archetypes exist for this pos
            # Actually, I can just call calculate_ovr with dummy data or just look at the code.
            # Better to have ARCHETYPE_FORMULAS as a class attribute.
            
            # Let's assume I'll move ARCHETYPE_FORMULAS to class level in a moment.
            # For now, I'll just list them based on my knowledge of the file.
            arch_map = {
                'QB': ['Strong Arm', 'Field General QB', 'Scrambler', 'Improviser'],
                'HB': ['Elusive Back', 'Power Back', 'Receiving Back'],
                'FB': ['Blocking FB', 'Utility'],
                'WR': ['Playmaker', 'Deep Threat', 'Slot', 'Route Runner'],
                'TE': ['Vertical Threat', 'Blocking', 'Possession'],
                'OT': ['Pass Protector', 'Power', 'Agile'],
                'G': ['Pass Protector', 'Power', 'Agile'],
                'C': ['Pass Protector', 'Power', 'Agile'],
                'DE': ['Speed Rusher', 'Power Rusher', 'Run Stopper'],
                'DT': ['Power Rusher', 'Speed Rusher', 'Nose Tackle'],
                'OLB': ['Run Stopper', 'Coverage'],
                'MLB': ['Field General', 'Run Stopper', 'Coverage'],
                'CB': ['Man To Man', 'Zone CB', 'Slot'],
                'FS': ['Run Support', 'Zone Safety', 'Hybrid'],
                'SS': ['Run Support', 'Zone Safety', 'Hybrid'],
                'K': ['Power', 'Accuracy'],
                'P': ['Power', 'Accuracy']
            }
            
            ovr_arch_combo['values'] = arch_map.get(pos_group, [])
            if arch_map.get(pos_group):
                ovr_arch_combo.set(arch_map[pos_group][0])

        def refresh_ovr_weights(*args):
            for child in ovr_weight_frame.winfo_children():
                child.destroy()
            ovr_weight_entries.clear()
            
            pos_group = ovr_pos_var.get()
            arch = ovr_arch_var.get()
            if not pos_group or not arch: return
            
            # Get current custom or default weights
            custom_pos = ovr_formulas.get(pos_group, {})
            custom_arch = custom_pos.get(arch, {})
            
            # If not in custom, we should ideally show defaults.
            # I will move ARCHETYPE_FORMULAS to class level to make this easy.
            defaults = RookieEngine.ARCHETYPE_FORMULAS.get(pos_group, {}).get(arch, {})
            display_weights = custom_arch if custom_arch else defaults
            
            # Grid for weights
            all_attrs = sorted(list(set(list(display_weights.keys()) + MADDEN_ATTRIBUTES.get(pos_group, []))))
            
            for i, attr in enumerate(all_attrs):
                # Only show attributes that HAVE a weight or are common for the position
                weight = display_weights.get(attr, 0)
                if weight == 0 and attr not in display_weights:
                    continue
                    
                r, c = divmod(len(ovr_weight_entries), 3)
                f = tk.Frame(ovr_weight_frame, bg=DARK)
                f.grid(row=r, column=c, sticky='w', padx=10, pady=2)
                
                lbl(f, f"{attr}:", bg=DARK, width=15, anchor='w', font=FONT_TINY).pack(side='left')
                e = tk.Entry(f, width=4)
                e.insert(0, str(weight))
                e.pack(side='left', padx=2)
                ovr_weight_entries[attr] = e

        def save_current_ovr():
            pos_group = ovr_pos_var.get()
            arch = ovr_arch_var.get()
            if not pos_group or not arch: return
            
            new_weights = {}
            for attr, e in ovr_weight_entries.items():
                try:
                    val = int(e.get())
                    if val > 0:
                        new_weights[attr] = val
                except ValueError: pass
            
            if new_weights:
                if pos_group not in ovr_formulas: ovr_formulas[pos_group] = {}
                ovr_formulas[pos_group][arch] = new_weights
        
        ovr_pos_var.trace_add('write', refresh_ovr_archs)
        ovr_arch_var.trace_add('write', lambda *a: (save_current_ovr(), refresh_ovr_weights(*a)))
        
        ovr_pos_combo.set('QB')

        # 5e. Conference Prestige Tab
        conf_tab = tk.Frame(tabs, bg=DARK)
        tabs.add(conf_tab, text=' Conferences ')
        
        lbl(conf_tab, "Adjust Conference Draft Prestige (Positive = earlier picks)", fg=GREY, font=FONT_TINY).pack(pady=5)
        
        conf_inner = ScrollableFrame(conf_tab, bg=DARK)
        conf_inner.pack(fill='both', expand=True, padx=10, pady=5)
        
        conf_entries = {}
        # Sort conferences so they appear consistently
        sorted_confs = sorted(list(conf_prestige.keys()))
        for i, conf in enumerate(sorted_confs):
            r, c = divmod(i, 2)
            f = tk.Frame(conf_inner.inner, bg=DARK)
            f.grid(row=r, column=c, sticky='w', padx=10, pady=2)
            lbl(f, f"{conf}:", bg=DARK, width=15, anchor='w').pack(side='left')
            e = tk.Entry(f, width=6)
            e.insert(0, str(conf_prestige.get(conf, 0.0)))
            e.pack(side='left', padx=5)
            conf_entries[conf] = e

        def save_settings():
            try:
                save_pos()
                save_arch()
                save_current_ovr()
                
                s = self.engine.conversion_settings
                s['draft']['max_ovr'] = int(max_ovr_e.get())
                s['draft']['pro_readiness'] = float(pro_readiness_e.get())
                s['draft']['bust_count'] = int(bust_e.get())
                s['draft']['sleepers_per_round'] = int(sleepers_e.get())
                s['draft']['busts_per_round_1_3'] = int(busts_early_e.get())
                s['retention']['athletic'] = float(ath_e.get())
                s['retention']['skill'] = float(skl_e.get())
                s['boosts']['primary'] = int(pri_e.get())
                s['boosts']['secondary'] = int(sec_e.get())
                s['boosts']['penalty'] = int(pen_e.get())
                
                s['adjustments']['global_nerf'] = float(g_nerf_e.get())
                s['adjustments']['input_nerf'] = float(i_nerf_e.get())
                
                s['adjustments']['positional'] = pos_adjs
                s['adjustments']['archetype'] = arch_adjs
                
                new_ind = {}
                for attr, e in ind_entries.items():
                    try:
                        val = float(e.get())
                        if val != 0.0: new_ind[attr] = val
                    except ValueError: pass
                s['adjustments']['individual'] = new_ind
                s['ovr_formulas'] = ovr_formulas
                
                # Save conference prestige
                new_conf_prestige = {}
                for c, e in conf_entries.items():
                    try: new_conf_prestige[c] = float(e.get())
                    except: pass
                s['conferences'] = new_conf_prestige
                
                self.engine.cfb_version = self.cfb_version_var.get()
                self.engine.madden_version = self.madden_version_var.get()
                
                # Refresh toolbar to update import label
                self._build_toolbar()
                
                self._save_config()
                messagebox.showinfo("Success", "Settings saved!")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save: {e}")

        def regen_class():
            if not self.db_path:
                messagebox.showwarning("Warning", "No database loaded.")
                return
            
            confirm = messagebox.askyesno("Confirm Regen", 
                "This will regenerate ALL converted ratings for the current year based on these new settings and learned data.\n\nContinue?")
            if not confirm: return
            
            save_settings()
            
            try:
                year = self.year_var.get()
                players = self.db.get_class(year)
                if not players:
                    messagebox.showinfo("Info", "No players found for this year.")
                    return
                
                count = 0
                used_picks = [] # Reset picks during regen for better assignment?
                
                # We pass None for used_picks to not conflict with itself if we were just updating
                
                # Use current pick if it's already assigned and we want to keep it?
                # The user might want to regen just ratings. 
                # Let's keep the existing pick if it exists to avoid scrambling the draft board.
                
                for p in players:
                    raw_json = p.get('raw_json')
                    if not raw_json: continue
                    raw = json.loads(raw_json)
                    raw['id'] = p['id']
                    
                    # Force manual pick to keep existing draft order during regen
                    manual_pick = p.get('pick_number', 0)
                    
                    converted = self.engine.convert_player(raw, used_picks=None)
                    converted['pick_number'] = manual_pick # Keep the old pick
                    
                    self.db.update_player(p['id'], converted)
                    count += 1
                
                messagebox.showinfo("Success", f"Regenerated {count} players successfully!")
                self.show_roster()
            except Exception as e:
                messagebox.showerror("Error", f"Regen failed: {e}")
                traceback.print_exc()

        btn_frame = tk.Frame(inner, bg=DARK)
        btn_frame.pack(fill='x', pady=20, padx=20)

        btn(btn_frame, "💾 Save Settings", save_settings, bg='#28a745', fg='#000000', width=20).pack(side='left', padx=5)
        btn(btn_frame, "🔄 Regen Draft Class", regen_class, bg=AMBER, fg='#000000', width=20).pack(side='left', padx=5)
        btn(btn_frame, "↩ Back to Roster", self.show_roster, width=20).pack(side='right', padx=5)


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == '__main__':
    app = App()
    app.mainloop()