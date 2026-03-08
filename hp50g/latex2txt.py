import re
from pathlib import Path

# Import both maps from your central bridge
from utils.charmap import HP_HEX_MAP, LATEX_TO_CHAR_MAP

def clean_latex(text: str) -> str:
    """Parses and replaces LaTeX specific formatting with HP50g equivalents."""
    # 1. Strip structural environments and labels
    text = re.sub(r'\\begin\{.*?\}', '', text)
    text = re.sub(r'\\end\{.*?\}', '', text)
    text = re.sub(r'\\label\{.*?\}', '', text)
    
    # Strip \text{} wrappers but keep the content
    text = re.sub(r'\\text\{([^}]+)\}', r'\1', text)
    
    # Handle list items and non-breaking spaces
    text = re.sub(r'\\item', '-', text)
    text = text.replace('~', ' ')
    
    # Remove $ marks from inline math
    text = text.replace('$', '')
    
    # Handle characters that render poorly on HP50g 
    accent_replacements = {
        'ã': 'a', 'õ': 'o', 
        'Ã': 'A', 'Õ': 'O'
    }
    for bad_char, good_char in accent_replacements.items():
        text = text.replace(bad_char, good_char)

    # Translate subscripts and superscripts to TGV format BEFORE fractions
    # This prevents inner braces in expressions like x_{2} from breaking the fraction regex
    text = re.sub(r'_\{([^}]+)\}', r'[SUB]\1[NORM]', text)
    text = re.sub(r'_([a-zA-Z0-9])', r'[SUB]\1[NORM]', text)
    text = re.sub(r'\^\{([^}]+)\}', r'[SUP]\1[NORM]', text)
    text = re.sub(r'\^([a-zA-Z0-9])', r'[SUP]\1[NORM]', text)

    # Apply the direct LaTeX -> Char dictionary mappings
    for cmd in sorted(LATEX_TO_CHAR_MAP.keys(), key=len, reverse=True):
        text = text.replace(cmd, LATEX_TO_CHAR_MAP[cmd])
        
    # --- FRACTION FORMATTING ---
    # Converts \frac{numerator}{denominator} into (numerator)/(denominator)
    # Uses a loop to handle nested fractions from the inside out safely
    while re.search(r'\\frac\{([^}]+)\}\{([^}]+)\}', text):
        text = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'(\1)/(\2)', text)
    
    # Clean up excess whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def is_char_supported(char: str) -> bool:
    """Checks if a character is safe to pass to the genT49 encoder."""
    if char in HP_HEX_MAP:
        return True
    try:
        char.encode("latin-1")
        return True
    except UnicodeEncodeError:
        return False

def smart_wrap(text: str, max_cols: int = 22) -> str:
    """Wraps text to a max column width, ignoring TGV tags in length calculations."""
    words = text.split(' ')
    lines = []
    current_line = []
    current_len = 0
    
    tag_pattern = re.compile(r'\[(?:SUB|SUP|NORM|B|/B|I|/I|U|/U|INV|/INV)\]')
    
    for word in words:
        if not word:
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

def convert_tex_to_hp_text(input_path: str, output_path: str, max_cols: int = 22):
    """Reads a LaTeX file, formats it, and writes an HP50g compatible text file."""
    in_file = Path(input_path)
    out_file = Path(output_path)
    
    if not in_file.exists():
        print(f"[ERROR] Input file not found: {in_file}")
        return

    with open(in_file, 'r', encoding='utf-8') as f:
        content = f.read()
        
    # Split content by logical blocks (double newlines)
    blocks = re.split(r'\n\s*\n', content)
    processed_blocks = []
    
    for block in blocks:
        # Fixed source tag matching regex
        source_match = re.search(r'\'', block)
        source_tag = source_match.group(0) + "\n" if source_match else ""
        block = re.sub(r'\'', '', block)
        
        clean_block = clean_latex(block)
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

if __name__ == "__main__":
    convert_tex_to_hp_text("test/input/hp.tex", "test/output/hp.txt")
