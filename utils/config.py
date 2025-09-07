import json
import os

def load_settings(settings_file: str) -> dict:
    """Load settings from JSON file."""
    if os.path.exists(settings_file):
        try:
            with open(settings_file, 'r') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_settings(settings: dict, settings_file: str):
    """Save settings to JSON file."""
    try:
        with open(settings_file, 'w') as f:
            json.dump(settings, f, indent=4)
    except Exception as e:
        print(f"Error saving settings: {str(e)}")

def load_prefixes(prefix_file: str) -> list:
    """Load prefix list from JSON file."""
    if os.path.exists(prefix_file):
        try:
            with open(prefix_file, 'r') as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_prefixes(prefix_list: list, prefix_file: str):
    """Save prefix list to JSON file."""
    try:
        with open(prefix_file, 'w') as f:
            json.dump(prefix_list, f, indent=4)
    except Exception as e:
        print(f"Error saving prefixes: {str(e)}")