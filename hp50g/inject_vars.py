import argparse
import re
import shutil
from pathlib import Path

def load_variables(data_file_path: Path) -> dict:
    """Extracts variables and their values from a LaTeX file using \\newcommand."""
    variables = {}
    
    if not data_file_path.exists():
        print(f"[ERROR] Data file not found: {data_file_path}")
        return variables

    with open(data_file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Matches \newcommand{\VariableName}{Value}
    # The regex (?:[^{}]|\{[^{}]*\})* allows for capturing exactly one level of nested curly braces (e.g., 10^{-3})
    pattern = re.compile(r'\\newcommand\{\\([a-zA-Z0-9]+)\}\{((?:[^{}]|\{[^{}]*\})*)\}')
    matches = pattern.findall(content)
    
    for var_name, var_value in matches:
        variables[var_name] = var_value
        
    return variables

def inject_variables(target_file_path: Path, output_file_path: Path, variables: dict):
    r"""Replaces \VariableName with its mapped value in the target file."""
    if not target_file_path.exists():
        print(f"[ERROR] Target file not found: {target_file_path}")
        return

    with open(target_file_path, 'r', encoding='utf-8') as f:
        content = f.read()
        
    # Sort variables by length (longest first) to prevent partial word replacements
    sorted_vars = sorted(variables.items(), key=lambda x: len(x[0]), reverse=True)
    
    for var_name, var_value in sorted_vars:
        # Regex ensures we only match the exact command (not part of a longer word)
        pattern = r'\\' + re.escape(var_name) + r'(?![a-zA-Z])'
        
        # The lambda _ : var_value prevents re.sub from parsing backslashes 
        # in the replacement string as invalid regex escapes.
        content = re.sub(pattern, lambda _: var_value, content)
        
    output_file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file_path, 'w', encoding='utf-8') as f:
        f.write(content)
        
    print(f"[INFO] Successfully injected {len(variables)} variables into {output_file_path.name}")

def main(dir_path: str, input_name: str, data_name: str, output_name: str = "") -> None:
    # Resolve paths
    base_dir = Path(dir_path)
    data_file = base_dir / data_name
    input_file = base_dir / input_name
    
    # Determine output file name and backup logic
    if output_name:
        output_file = base_dir / output_name
        source_for_mapping = input_file
    else:
        # The mapped output takes the place of the original input file
        output_file = input_file
        backup_file = base_dir / f"{input_file.stem}_org{input_file.suffix}"
        
        if input_file.exists():
            # Create a backup ONLY if it doesn't already exist. 
            # This protects the original source if the script is run multiple times.
            shutil.copy2(input_file, backup_file)
            print(f"[INFO] Backed up original file to {backup_file.name}")
            
            # Use the protected original as the source to map from
            source_for_mapping = backup_file
        else:
            source_for_mapping = input_file
    
    # Execute mapping
    print(f"[INFO] Loading variables from {data_file.name}...")
    extracted_vars = load_variables(data_file)
    
    if extracted_vars:
        print(f"[INFO] Processing {source_for_mapping.name}...")
        inject_variables(source_for_mapping, output_file, extracted_vars)
    else:
        print(f"[WARNING] No variables were extracted. Check your data file: {data_file.name}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inject LaTeX variables from a data file into a target file.")
    
    parser.add_argument("-d", "--dir", type=str, default=".", 
                        help="Path to the directory containing the files (default: current directory).")
    parser.add_argument("-i", "--input", type=str, required=True, 
                        help="Name of the input TeX file (e.g., hp.tex).")
    parser.add_argument("-D", "--data", type=str, required=True, 
                        help="Name of the data TeX file with variables (e.g., 4-data.tex).")
    parser.add_argument("-o", "--output", type=str, default="",
                        help="Name of the output TeX file (optional).")
    
    args = parser.parse_args()
    main(args.dir, args.input, args.data, args.output)