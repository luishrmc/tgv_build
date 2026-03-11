import re
from pathlib import Path
from utils.charmap import HP_HEX_MAP, LATEX_TO_CHAR_MAP


DISPLAY_MATH_RE = re.compile(r'\\\[(.*?)\\\]', re.DOTALL)
FIGURE_RE = re.compile(r'\\begin\{figure\}(?:\[[^\]]*\])?(.*?)\\end\{figure\}', re.DOTALL)
NEWCOMMAND_RE = re.compile(
    r'\\newcommand\s*\{\\([A-Za-z@]+)\}\s*(?:\[[^\]]*\])?\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}',
    re.DOTALL,
)
TAG_PATTERN = re.compile(r'\[(?:SUB|SUP|NORM|B|/B|I|/I|U|/U|INV|/INV)\]')


def read_tex_with_includes(input_path: Path, visited: set[Path] | None = None) -> str:
    """
    Reads a TeX file and expands \\include{} and \\input{} recursively.
    Missing files are kept as the original command so the caller can notice it.
    """
    if visited is None:
        visited = set()

    input_path = input_path.resolve()
    if input_path in visited:
        return ""

    visited.add(input_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    text = input_path.read_text(encoding="utf-8")

    def replace_include(match: re.Match[str]) -> str:
        name = match.group(2).strip()
        include_path = (input_path.parent / name)
        if include_path.suffix == "":
            include_path = include_path.with_suffix(".tex")

        if include_path.exists():
            return read_tex_with_includes(include_path, visited)

        print(f"[WARNING] Included file not found: {include_path}")
        return match.group(0)

    return re.sub(r'\\(include|input)\{([^}]+)\}', replace_include, text)


def extract_newcommands(text: str) -> tuple[dict[str, str], str]:
    """
    Extracts \\newcommand definitions and returns:
      1. a dict mapping command name -> replacement text
      2. the original text with those definitions removed
    """
    commands: dict[str, str] = {}

    for match in NEWCOMMAND_RE.finditer(text):
        name = match.group(1).strip()
        value = match.group(2).strip()
        commands[name] = value

    text_wo_commands = NEWCOMMAND_RE.sub("", text)
    return commands, text_wo_commands


def resolve_commands(text: str, commands: dict[str, str], max_passes: int = 8) -> str:
    """
    Replaces user-defined commands like \\HMax using the extracted \\newcommand values.
    Multiple passes are used so one command can reference another.
    """
    resolved = text

    for _ in range(max_passes):
        changed = False
        for name, value in commands.items():
            pattern = rf'\\{re.escape(name)}\b'
            new_resolved = re.sub(pattern, value, resolved)
            if new_resolved != resolved:
                changed = True
                resolved = new_resolved
        if not changed:
            break

    return resolved


def extract_sequence_blocks(text: str) -> list[str]:
    """
    Extracts blocks in document order.
    For hp.tex-like files, display equations are kept as explicit sequence items.
    Figures are also kept as items so \\image{} placeholders can be emitted.
    Text outside those structures is preserved as paragraph blocks.
    """
    pattern = re.compile(
        r'\\\[(.*?)\\\]|\\begin\{figure\}(?:\[[^\]]*\])?(.*?)\\end\{figure\}',
        re.DOTALL,
    )

    blocks: list[str] = []
    last_end = 0

    for match in pattern.finditer(text):
        prefix = text[last_end:match.start()]
        blocks.extend(split_text_blocks(prefix))

        display_math = match.group(1)
        figure_body = match.group(2)

        if display_math is not None:
            blocks.append(display_math.strip())
        elif figure_body is not None:
            blocks.append(figure_body.strip())

        last_end = match.end()

    suffix = text[last_end:]
    blocks.extend(split_text_blocks(suffix))
    return [block for block in blocks if block.strip()]


def split_text_blocks(text: str) -> list[str]:
    """
    Splits free text into paragraph-like blocks while discarding structural noise.
    """
    text = re.sub(r'%.*', '', text)
    text = re.sub(r'\\section\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\subsection\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\subsubsection\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\paragraph\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\label\{[^}]*\}', '', text)
    text = re.sub(r'\\ref\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\cite\{([^}]*)\}', r'[\1]', text)

    parts = re.split(r'\n\s*\n', text)
    return [part.strip() for part in parts if part.strip()]


def clean_latex_fragment(
    text: str,
    target_dir: Path | None,
    bmp_selected_dir: str = "img/bmp_images",
    commands: dict[str, str] | None = None,
) -> str:
    """
    Converts one TeX fragment into HP-friendly plain text while preserving the
    sequence of fragments from the source document.
    """
    commands = commands or {}
    text = resolve_commands(text, commands)

    text = re.sub(r'%.*', '', text)

    image_placeholders: list[str] = []

    def format_image_tag(match: re.Match[str]) -> str:
        img_path = match.group(1).strip()
        stem = Path(img_path).stem
        actual_name = f"{stem}.bmp"

        if target_dir:
            search_path = target_dir / bmp_selected_dir
            if search_path.exists():
                found = sorted(search_path.glob(f"{stem}*.bmp"))
                if found:
                    actual_name = found[0].name

        image_placeholders.append(f"\\image{{{actual_name}}}")
        return f"@@IMGPLACEHOLDER{len(image_placeholders)-1}@@"

    text = re.sub(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', format_image_tag, text)

    text = re.sub(r'\\caption\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\text\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\mathrm\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\mathbf\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\mathit\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\mathcal\{([^}]+)\}', r'\1', text)
    text = re.sub(r'\\left', '', text)
    text = re.sub(r'\\right', '', text)
    text = re.sub(r'\\label\{[^}]*\}', '', text)
    text = re.sub(r'\\centering\b', '', text)
    text = re.sub(r'\\begin\{[^}]+\}(?:\[[^\]]*\])?', '', text)
    text = re.sub(r'\\end\{[^}]+\}', '', text)
    text = re.sub(r'\\item\b', '-', text)
    text = text.replace('~', ' ')
    text = text.replace('$', '')

    accent_replacements = {
        'ã': 'a', 'õ': 'o', 'á': 'a', 'à': 'a', 'â': 'a',
        'é': 'e', 'ê': 'e', 'í': 'i', 'ó': 'o', 'ô': 'o',
        'ú': 'u', 'ç': 'c',
        'Ã': 'A', 'Õ': 'O', 'Á': 'A', 'À': 'A', 'Â': 'A',
        'É': 'E', 'Ê': 'E', 'Í': 'I', 'Ó': 'O', 'Ô': 'O',
        'Ú': 'U', 'Ç': 'C',
    }
    for bad_char, good_char in accent_replacements.items():
        text = text.replace(bad_char, good_char)

    # --- PROCESS SUBSCRIPTS FIRST ---
    # Processing these before fractions removes curly braces inside variables (e.g. 10^{-3})
    # allowing the \frac and \sqrt pattern matching below to work perfectly.
    text = re.sub(r'_\{([^}]+)\}', r'[SUB]\1[NORM]', text)
    text = re.sub(r'_([a-zA-Z0-9])', r'[SUB]\1[NORM]', text)
    text = re.sub(r'\^\{([^}]+)\}', r'[SUP]\1[NORM]', text)
    text = re.sub(r'\^([a-zA-Z0-9])', r'[SUP]\1[NORM]', text)

    # --- PROCESS FRACTIONS ---
    # Upgraded regex: (?:[^{}]|\{[^{}]*\})* allows matching up to one level of nested {}
    frac_pattern = r'\\frac\{((?:[^{}]|\{[^{}]*\})*)\}\{((?:[^{}]|\{[^{}]*\})*)\}'
    while re.search(frac_pattern, text):
        text = re.sub(frac_pattern, r'(\1)/(\2)', text)

    # --- PROCESS SQUARE ROOTS ---
    sqrt_pattern = r'\\sqrt\{((?:[^{}]|\{[^{}]*\})*)\}'
    while re.search(sqrt_pattern, text):
        text = re.sub(sqrt_pattern, r'√(\1)', text)

    for cmd in sorted(LATEX_TO_CHAR_MAP.keys(), key=len, reverse=True):
        text = text.replace(cmd, LATEX_TO_CHAR_MAP[cmd])

    text = re.sub(r'\\([A-Za-z]+)\b', r'\1', text)

    for i, img_tag in enumerate(image_placeholders):
        text = text.replace(f"@@IMGPLACEHOLDER{i}@@", img_tag)

    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\s*\n\s*', ' ', text)
    return text.strip()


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
    lines: list[str] = []
    current_line: list[str] = []
    current_len = 0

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

        visible_word = TAG_PATTERN.sub('', word)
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


def sanitize_for_hp(text: str) -> str:
    safe = []
    for char in text:
        if is_char_supported(char):
            safe.append(char)
        else:
            print(f"[WARNING] Unmapped character '{char}' replaced with '?'")
            safe.append('?')
    return "".join(safe)


def convert_tex_to_hp_text(
    input_path: str,
    output_path: str,
    bmp_selected_dir: str = "img/bmp_images",
    max_cols: int = 22,
) -> None:
    in_file = Path(input_path)
    out_file = Path(output_path)

    expanded_content = read_tex_with_includes(in_file)
    commands, body = extract_newcommands(expanded_content)
    blocks = extract_sequence_blocks(body)

    processed_blocks: list[str] = []
    target_dir = in_file.parent

    for block in blocks:
        clean_block = clean_latex_fragment(
            block,
            target_dir=target_dir,
            bmp_selected_dir=bmp_selected_dir,
            commands=commands,
        )
        if not clean_block:
            continue

        safe_block = sanitize_for_hp(clean_block)
        wrapped_block = smart_wrap(safe_block, max_cols=max_cols)
        processed_blocks.append(wrapped_block)

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n\n".join(processed_blocks), encoding="utf-8")

    print(f"[INFO] Successfully converted {in_file.name} to {out_file.name}")
    print(f"[INFO] Extracted command definitions: {len(commands)}")
    print(f"[INFO] Emitted sequence blocks: {len(processed_blocks)}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Convert TeX into HP50g-friendly text.")
    parser.add_argument("input_path", help="Input .tex file")
    parser.add_argument("output_path", help="Output .txt file")
    parser.add_argument("--bmp-selected-dir", default="img/bmp_images", help="Directory containing selected BMP files")
    parser.add_argument("--max-cols", type=int, default=22, help="Maximum columns per wrapped line")
    args = parser.parse_args()

    convert_tex_to_hp_text(
        input_path=args.input_path,
        output_path=args.output_path,
        bmp_selected_dir=args.bmp_selected_dir,
        max_cols=args.max_cols,
    )