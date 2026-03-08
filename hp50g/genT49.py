from pathlib import Path
import re
from PIL import Image
from utils.charmap import HP_HEX_MAP

class T49Generator:
    HEADER = b"HPHP49-C"
    PREFIX = b"\x9d\x2d\x40\xa7\x02"
    POSTAMBLE = b"\x2b\x31\x20\xe9\x02\x4d\x01\x00\x3b\xdc\xb3\x12\x03"

    IMAGE_DIRECTIVE_RE = re.compile(r"\\image\{([^}]+)\}")

    # ... (Keep _build_string_header, _apply_text_formatting_tags, _encode_text_chunk the same) ...
    
    def _build_string_header(self, payload_len: int) -> bytes:
        size_nibbles = 5 + (2 * payload_len)
        nibbles = [
            0xC, 0x2, 0xA, 0x2, 0x0,
            size_nibbles & 0xF, (size_nibbles >> 4) & 0xF, (size_nibbles >> 8) & 0xF, (size_nibbles >> 12) & 0xF, (size_nibbles >> 16) & 0xF
        ]
        header = bytearray()
        for i in range(0, len(nibbles), 2):
            header.append((nibbles[i+1] << 4) | nibbles[i])
        return bytes(header)

    def _apply_text_formatting_tags(self, text: str) -> str:
        text = text.replace("\r", "")
        text = text.replace("[/B]", "\x01B").replace("[B]", "\x01B")
        text = text.replace("[/INV]", "\x01V").replace("[INV]", "\x01V")
        text = text.replace("[/I]", "\x01/").replace("[I]", "\x01/")
        text = text.replace("[/U]", "\x01U").replace("[U]", "\x01U")
        text = text.replace("[SUB]", "\x014").replace("[SUP]", "\x013").replace("[NORM]", "\x011")
        return text

    def _encode_text_chunk(self, text: str) -> bytes:
        text = self._apply_text_formatting_tags(text)
        output = bytearray()
        for char in text:
            if char in HP_HEX_MAP:
                output.extend(HP_HEX_MAP[char])
            else:
                try:
                    output.extend(char.encode("latin-1"))
                except UnicodeEncodeError:
                    output.extend(b"?")
        return bytes(output)

    def _build_image_object(self, image_ref: str, base_dir: Path, bmp_selected_dir: str) -> bytes:
        """Looks for the image inside the specific bmp_selected_dir."""
        image_path = Path(image_ref)
        if not image_path.is_absolute():
            # Dynamically resolve path using the expected image directory
            image_path = (base_dir / bmp_selected_dir / image_path).resolve()

        if not image_path.exists():
            print(f"[ERROR] Image not found: {image_path}")
            return b""
            
        try:
            img = Image.open(image_path).convert('1', dither=Image.Dither.NONE)
        except Exception as e:
            print(f"[ERROR] Failed to load image {image_path}: {e}")
            return b""

        width, height = img.size
        pixels = img.load() 
        grob_data = bytearray()
        
        for y in range(height):
            row_byte = 0
            bit_idx = 0
            for x in range(width):
                pixel = pixels[x, y] # type: ignore
                if pixel == 0:
                    row_byte |= (1 << bit_idx) 
                bit_idx += 1
                if bit_idx == 8:
                    grob_data.append(row_byte)
                    row_byte = 0
                    bit_idx = 0
            if bit_idx > 0:
                grob_data.append(row_byte)
                
        grob_len_nibbles = len(grob_data) * 2 + 10 + 5
        nibbles = [
            0xE, 0x1, 0xB, 0x2, 0x0,
            grob_len_nibbles & 0xF, (grob_len_nibbles >> 4) & 0xF, (grob_len_nibbles >> 8) & 0xF, (grob_len_nibbles >> 12) & 0xF, (grob_len_nibbles >> 16) & 0xF,
            height & 0xF, (height >> 4) & 0xF, (height >> 8) & 0xF, (height >> 12) & 0xF, (height >> 16) & 0xF,
            width & 0xF, (width >> 4) & 0xF, (width >> 8) & 0xF, (width >> 12) & 0xF, (width >> 16) & 0xF
        ]
        
        header = bytearray()
        for i in range(0, len(nibbles), 2):
            header.append((nibbles[i+1] << 4) | nibbles[i])
            
        return bytes(header) + grob_data

    def format_text(self, text: str, base_dir: Path | None = None, bmp_selected_dir: str = "img/bmp_images") -> bytes:
        if base_dir is None:
            base_dir = Path.cwd()

        text = text.strip()
        master_string_data = bytearray()
        grobs_data = bytearray()
        
        last_end = 0
        image_index = 1 

        for match in self.IMAGE_DIRECTIVE_RE.finditer(text):
            start, end = match.span()
            image_ref = match.group(1).strip()

            text_chunk = text[last_end:start]
            master_string_data.extend(self._encode_text_chunk(text_chunk))
            
            # Pass the selected dir explicitly
            grob_bytes = self._build_image_object(image_ref, base_dir, bmp_selected_dir)
            
            if grob_bytes:
                master_string_data.extend(b"\x02" + bytes([image_index]))
                grobs_data.extend(grob_bytes)
                image_index += 1
                
            last_end = end

        if last_end < len(text):
            trailing = text[last_end:]
            if trailing:
                master_string_data.extend(self._encode_text_chunk(trailing))

        output = bytearray()
        output.extend(self._build_string_header(len(master_string_data)))
        output.extend(master_string_data)
        output.extend(grobs_data)

        return bytes(output)

    def generate_from_string(self, text: str, base_dir: Path | None = None, bmp_selected_dir: str = "../img/bmp_images") -> bytes:
        payload = self.format_text(text, base_dir=base_dir, bmp_selected_dir=bmp_selected_dir)
        return self.HEADER + self.PREFIX + payload + self.POSTAMBLE

    def generate_from_file(self, input_path: str, output_path: str, bmp_selected_dir: str = "../img/bmp_images") -> None:
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        t49_data = self.generate_from_string(content, base_dir=path.parent, bmp_selected_dir=bmp_selected_dir)

        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with open(out_path, "wb") as f:
            f.write(t49_data)

        print(f"[INFO] Successfully generated T49: {out_path} ({len(t49_data)} bytes)")
