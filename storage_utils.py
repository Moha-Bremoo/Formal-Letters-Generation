# storage_utils.py

import json
import os

def store_texts_in_json(data_dict, output_path):
    """
    Stores the provided dictionary into a JSON file at 'output_path'.
    Creates any necessary parent directories.
    """
    parent_dir = os.path.dirname(output_path)
    if parent_dir and not os.path.exists(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data_dict, f, ensure_ascii=False, indent=2)
        print(f"[Storage] Successfully wrote to {output_path}")
    except Exception as e:
        print(f"[Storage] Error writing to {output_path}: {e}")

def load_texts_from_json(input_path):
    """
    Loads and returns the dictionary from the specified JSON file.
    """
    if not os.path.exists(input_path):
        return {}
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data
    except Exception as e:
        print(f"[Storage] Error reading from {input_path}: {e}")
        return {}
