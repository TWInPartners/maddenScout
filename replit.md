# Madden Draft Class Converter

## Overview
A tkinter-based desktop GUI application that converts EA College Football 26 players into Madden 26 rookie draft class entries. Uses archetype-based logic to apply realistic "pro tax" stat conversions, randomly assigns development traits, and supports scouting reports.

## Project Architecture
- **main.py**: Single-file Python application containing all logic, UI, and database code
- **madden_draft_v17.db**: SQLite database for storing draft class data
- **logos/**: Directory with team logo images
- **scout_config.json**: Persisted user settings (last DB, year, screen)

## Key Components
- `RookieEngine`: Core conversion logic (archetypes, stat conversion, draft outcomes)
- `DraftClassDB`: SQLite database manager for rookies/scouting data
- Tkinter GUI with multiple screens (roster, scouting, conversion)

## Tech Stack
- Python 3.12
- tkinter (GUI framework, loaded via nix tkinter package)
- SQLite3 (embedded database)
- Pillow (image processing for logos)
- requests (for downloading logos)

## Running
The app runs as a VNC desktop application in Replit. The workflow sets `PYTHONPATH` to include the nix-built tkinter package.
