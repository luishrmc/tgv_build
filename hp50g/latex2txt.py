import re
from pathlib import Path
from utils.charmap import HP_HEX_MAP, LATEX_TO_CHAR_MAP

def clean_latex(text: str, target_dir: Path | None, bmp_selected_dir: str = "img/bmp_images") -> str:
    """Parses and replaces LaTeX specific formatting with HP50g equivalents."""
    
    # 1. Strip structural environments and labels (now catching optional args like [ht])
    text = re.sub(r'\\begin\{.*?\}(?:\[.*?\])?', '', text)
    text = re.sub(r'\\end\{.*?\}', '', text)
    text = re.sub(r'\\label\{.*?\}', '', text)
    text = re.sub(r'\\centering\s*', '', text)
    
    # 2. Transform captions into plain text
    text = re.sub(r'\\caption\{([^}]+)\}', r'\1', text)
    
    # 3. Transform \includegraphics into placeholders so filenames are protected from subscript formatting
    image_placeholders = []
    def format_image_tag(match):
        img_path = match.group(1)
        stem = Path(img_path).stem
        actual_name = f"{stem}.bmp" # Fallback if not found
        
        if target_dir:
            search_path = target_dir / bmp_selected_dir
            if search_path.exists():
                # Find whichever variation the user chose
                found = list(search_path.glob(f"{stem}*.bmp"))
                if found:
                    actual_name = found[0].name
                    
        # Store the real tag and return a safe placeholder without underscores
        image_placeholders.append(f"\\image{{{actual_name}}}")
        return f"@@IMGPLACEHOLDER{len(image_placeholders)-1}@@"
        
    text = re.sub(r'\\includegraphics(?:\[.*?\])?\{([^}]+)\}', format_image_tag, text)
    
    # 4. Standard text replacements
    text = re.sub(r'\\text\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\item', '-', text)
    text = text.replace('~', ' ')
    text = text.replace('$', '')
    
    accent_replacements = {
        'ã': 'a', 'õ': 'o', 
        'Ã': 'A', 'Õ': 'O'
    }
    for bad_char, good_char in accent_replacements.items():
        text = text.replace(bad_char, good_char)

    # 5. Translate subscripts and superscripts 
    text = re.sub(r'_\{([^}]+)\}', r'[SUB]\1[NORM]', text)
    text = re.sub(r'_([a-zA-Z0-9])', r'[SUB]\1[NORM]', text)
    text = re.sub(r'\^\{([^}]+)\}', r'[SUP]\1[NORM]', text)
    text = re.sub(r'\^([a-zA-Z0-9])', r'[SUP]\1[NORM]', text)

    # 6. Apply direct LaTeX to character mapping
    for cmd in sorted(LATEX_TO_CHAR_MAP.keys(), key=len, reverse=True):
        text = text.replace(cmd, LATEX_TO_CHAR_MAP[cmd])
        
    # 7. Format fractions
    while re.search(r'\\frac\{([^}]+)\}\{([^}]+)\}', text):
        text = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'(\1)/(\2)', text)
    
    # 8. Restore the protected \image{} tags
    for i, img_tag in enumerate(image_placeholders):
        text = text.replace(f"@@IMGPLACEHOLDER{i}@@", img_tag)
        
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def is_char_supported(char: str) -> bool:
    if char in HP_HEX_MAP:
        return True
    try:
        char.encode("latin-1")
        return True
    except UnicodeEncodeError:
        return False

def smart_wrap(text: str, max_cols: int = 22) -> str:
    words = text.split(' ')
    lines = []
    current_line = []
    current_len = 0
    
    tag_pattern = re.compile(r'\[(?:SUB|SUP|NORM|B|/B|I|/I|U|/U|INV|/INV)\]')
    
    for word in words:
        if not word:
            continue
            
        if word.startswith('\\image{'):
            if current_line:
                lines.append(" ".join(current_line))
                current_line = []
                current_len = 0
            lines.append(word)
            continue

        visible_word = tag_pattern.sub('', word)
        word_len = len(visible_word)
        space_needed = 1 if current_line else 0
        
        if current_len + word_len + space_needed <= max_cols:
            current_line.append(word)
            current_len += word_len + space_needed
        else:
            if current_line:
                lines.append(" ".join(current_line))
            current_line = [word]
            current_len = word_len
            
    if current_line:
        lines.append(" ".join(current_line))
        
    return "\n".join(lines)

def convert_tex_to_hp_text(input_path: str, output_path: str, bmp_selected_dir: str = "img/bmp_images", max_cols: int = 22):
    in_file = Path(input_path)
    out_file = Path(output_path)
    
    if not in_file.exists():
        print(f"[ERROR] Input file not found: {in_file}")
        return

    with open(in_file, 'r', encoding='utf-8') as f:
        content = f.read()
        
    blocks = re.split(r'\n\s*\n', content)
    processed_blocks = []
    
    target_dir = in_file.parent
    
    for block in blocks:
        source_match = re.search(r'\'', block)
        source_tag = source_match.group(0) + "\n" if source_match else ""
        block = re.sub(r'\'', '', block)
        
        clean_block = clean_latex(block, target_dir=target_dir, bmp_selected_dir=bmp_selected_dir)
        if not clean_block:
            continue
            
        safe_block = ""
        for c in clean_block:
            if is_char_supported(c):
                safe_block += c
            else:
                print(f"[WARNING] Unmapped character '{c}' replaced with '?'")
                safe_block += "?"
        
        wrapped_block = smart_wrap(safe_block, max_cols=max_cols)
        processed_blocks.append(source_tag + wrapped_block)
        
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, 'w', encoding='utf-8') as f:
        f.write("\n\n".join(processed_blocks))
        
    print(f"[INFO] Successfully converted {in_file.name} to {out_file.name}")
