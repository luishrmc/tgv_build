"""
HP50g TGV Project Builder
=========================
An automated pipeline to convert LaTeX sources into optimized .T49 binaries 
for the TGV document viewer on the HP50g graphing calculator.

The pipeline operates in four distinct stages:

1. VARIABLE INJECTION (inject_vars.py):
   Scans a data file (default: 4-data.tex) for \newcommand definitions and 
   injects those values into the main source. This allows for dynamic 
   content updates without manual search-and-replace.

2. IMAGE OPTIMIZATION (genBMP_model_0.py):
   Processes source images (PNG/JPG) into multiple monochrome BMP variants. 
   This generates a 'buffet' of options (different thresholds, dithering, 
   and thickening) so the user can select the most legible version for 
   the calculator's 131x80 display.

3. TEXT TRANSFORMATION (latex2txt.py):
   Parses the (mapped) LaTeX source into HP-friendly plain text. It handles 
   math character mapping (via charmap.py), converts complex structures 
   like frac and sqrt into readable text approximations, and applies 
   smart word-wrapping for the narrow 22-column TGV screen.

4. BINARY PACKAGING (genT49.py):
   Encodes the final text and selected image GROBs (Graphics Objects) into 
   the proprietary HP HPHP49-C binary format, including the specific 
   headers and postambles required for TGV compatibility.

USAGE:
    python main.py "path/to/project" --gen-imgs <- After placing source images in img/
    python main.py "path/to/project" --gen-text <- After selecting the best BMP variants in img/bmp_images/
    python main.py "path/to/project" --gen-t49
    python main.py "path/to/project" --gen-all
"""

import argparse
import shutil
from pathlib import Path

from hp50g.inject_vars import load_variables, inject_variables
from hp50g.latex2txt import convert_tex_to_hp_text
from hp50g.genT49 import T49Generator
from hp50g.genBMP_model_0 import DiagramOptimizer

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate HP50g .T49 files from LaTeX and manage images.")
    
    parser.add_argument("target_dir", type=str, help="Path to the directory containing the hp.tex file and img/ folder.")
    parser.add_argument("--inject-vars", action="store_true", help="Inject variables from the data file into the target file.")
    parser.add_argument("--gen-imgs", action="store_true", help="Generate optimized BMP variations for all images.")
    parser.add_argument("--gen-text", action="store_true", help="Generate the formatted hp.txt from the hp.tex source.")
    parser.add_argument("--gen-t49", action="store_true", help="Generate the .T49 binary from the hp.txt source.")
    parser.add_argument("--gen-all", action="store_true", help="Generate everything in one step.")
    
    parser.add_argument("--tex_file", type=str, default="hp.tex", help="Name of the input LaTeX file (default: hp.tex)")
    parser.add_argument("--data_file", type=str, default="4-data.tex", help="Name of the data file with variables (default: 4-data.tex)")
    parser.add_argument("--bmp_options_dir", type=str, default="img/bmp_options", help="Relative path to generate options")
    parser.add_argument("--bmp_selected_dir", type=str, default="img/bmp_images", help="Relative path to selected BMPs")

    args = parser.parse_args()

    # Base Paths
    target_path = Path(args.target_dir).resolve()
    tex_path = target_path / args.tex_file
    data_path = target_path / args.data_file
    mapped_tex_path = target_path / f"{tex_path.stem}_mapped{tex_path.suffix}"
    
    # --- NEW OUTPUT DIRECTORY ---
    # Final production files go into the /HP folder
    hp_output_dir = target_path / "HP"
    hp_output_dir.mkdir(parents=True, exist_ok=True)
    
    # We define txt and t49 paths later, in case tex_path gets updated by variable injection
    txt_path = hp_output_dir / f"{tex_path.stem}.txt"
    t49_path = hp_output_dir / f"{tex_path.stem}.T49"

    # Asset Paths
    img_src_path = target_path / "img"
    bmp_options_path = target_path / args.bmp_options_dir
    bmp_selected_path = target_path / args.bmp_selected_dir

    bmp_options_path.mkdir(parents=True, exist_ok=True)
    bmp_selected_path.mkdir(parents=True, exist_ok=True)

    print(f"[INFO] Processing project directory: {target_path}")

    # --- VARIABLE INJECTION ---
    if args.inject_vars or args.gen_all:
        if data_path.exists():
            print(f"[INFO] Loading variables from {data_path.name}...")
            extracted_vars = load_variables(data_path)
            
            if extracted_vars:
                print(f"[INFO] Injecting variables into {tex_path.name}...")
                inject_variables(tex_path, mapped_tex_path, extracted_vars)
                
                # Copy the original hp.tex to the HP folder as a backup (hp_org.tex)
                backup_path = hp_output_dir / f"{tex_path.stem}_org{tex_path.suffix}"
                shutil.copy2(tex_path, backup_path)
                print(f"[INFO] Backed up original {tex_path.name} to HP/{backup_path.name}")
                
                # Rename hp_mapped.tex to hp.tex (overwriting the original)
                mapped_tex_path.replace(tex_path)
                print(f"[INFO] Replaced {tex_path.name} with the mapped output.")
                
                # The paths remain the same because tex_path is still "hp.tex"
                txt_path = hp_output_dir / f"{tex_path.stem}.txt"
                t49_path = hp_output_dir / f"{tex_path.stem}.T49"
            else:
                print(f"[WARNING] No variables were extracted from {data_path.name}.")
        else:
            if args.inject_vars:
                print(f"[ERROR] Data file not found: {data_path}")
                return
            else:
                print(f"[INFO] Skipping variable injection: {data_path.name} not found.")

    # --- IMAGE GENERATION ---
    if args.gen_imgs or args.gen_all:
        if img_src_path.exists() and img_src_path.is_dir():
            print(f"[INFO] Scanning for source images in: {img_src_path}")
            supported_exts = {".png", ".jpg", ".jpeg", ".bmp"}
            optimizer = DiagramOptimizer()
            
            images_found = False
            for img_file in img_src_path.iterdir():
                if img_file.is_file() and img_file.suffix.lower() in supported_exts:
                    images_found = True
                    specific_opt_dir = bmp_options_path / img_file.stem
                    optimizer.process_diagram(
                        input_path_str=str(img_file),
                        output_dir_str=str(specific_opt_dir)
                    )
            
            if not images_found:
                print(f"[WARNING] No supported images found in {img_src_path}")
        else:
            print(f"[WARNING] Source image directory not found at: {img_src_path}")

    # --- TEXT GENERATION ---
    if args.gen_text or args.gen_all:
        if not tex_path.exists():
            print(f"[ERROR] Target LaTeX file not found: {tex_path}")
            return
            
        print(f"[INFO] Generating text file: {txt_path.name} in {hp_output_dir.name}...")
        
        # Pass the relative selected directory down so latex2txt can find the exact variation chosen
        convert_tex_to_hp_text(
            str(tex_path), 
            str(txt_path), 
            bmp_selected_dir=args.bmp_selected_dir
        )

    # --- T49 GENERATION ---
    if args.gen_t49 or args.gen_all:
        if not txt_path.exists():
            print(f"[ERROR] Text file not found: {txt_path}")
            return

        print(f"[INFO] Generating T49 file: {t49_path.name} in {hp_output_dir.name}...")
        gen = T49Generator()
        
        # The generator needs target_path as the base to resolve img/bmp_images
        gen.generate_from_file(
            str(txt_path), 
            str(t49_path), 
            # bmp_selected_dir=args.bmp_selected_dir
        )

if __name__ == "__main__":
    main()
