import argparse
import re
from pathlib import Path

from hp50g.latex2txt import convert_tex_to_hp_text
from hp50g.genT49 import T49Generator
from hp50g.genBMP_model_0 import DiagramOptimizer

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate HP50g .T49 files from LaTeX and manage images.")
    
    parser.add_argument("target_dir", type=str, help="Path to the directory containing the hp.tex file and img/ folder.")
    parser.add_argument("--gen-imgs", action="store_true", help="Generate optimized BMP variations for all images.")
    parser.add_argument("--gen-text", action="store_true", help="Generate the formatted hp.txt from the hp.tex source.")
    parser.add_argument("--gen-t49", action="store_true", help="Generate the .T49 binary from the hp.txt source.")
    parser.add_argument("--gen-all", action="store_true", help="Generate both .txt and .T49 in one step.")
    parser.add_argument("--tex_file", type=str, default="hp.tex", help="Name of the input LaTeX file (default: hp.tex)")
    parser.add_argument("--bmp_options_dir", type=str, default="img/bmp_options", help="Relative path to generate options")
    parser.add_argument("--bmp_selected_dir", type=str, default="img/bmp_images", help="Relative path to selected BMPs")

    args = parser.parse_args()

    # Base Paths
    target_path = Path(args.target_dir).resolve()
    tex_path = target_path / args.tex_file
    
    # --- NEW OUTPUT DIRECTORY ---
    # Final production files go into the /HP folder
    hp_output_dir = target_path / "HP"
    hp_output_dir.mkdir(parents=True, exist_ok=True)
    
    txt_path = hp_output_dir / f"{tex_path.stem}.txt"
    t49_path = hp_output_dir / f"{tex_path.stem}.T49"

    # Asset Paths
    img_src_path = target_path / "img"
    bmp_options_path = target_path / args.bmp_options_dir
    bmp_selected_path = target_path / args.bmp_selected_dir

    bmp_options_path.mkdir(parents=True, exist_ok=True)
    bmp_selected_path.mkdir(parents=True, exist_ok=True)

    print(f"[INFO] Processing project directory: {target_path}")

    # --- IMAGE GENERATION ---
    if args.gen_imgs:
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