"""
HP50g T49 Generator
===================
Generates .T49 files compatible with the TGV2 text viewer on the HP50g.
It encapsulates text into an HP Library Data object (Lib 679) and handles
the Saturn architecture's 5-nibble size encoding.

Image Support:
- Detects directives like: \\image{path/to/file.bmp}
- Automatically converts images to 1-bit monochrome and packs them 
  into the HP50g GROB binary format (1-byte row alignment, LSB first).
- Supports independent object chaining (String -> GROB -> String).
"""

from pathlib import Path
import re
from PIL import Image

# Ensure this points to your charmap dictionary!
from utils.charmap import HP_HEX_MAP
class T49Generator:
    # Static HP/TGV2 Object Signatures
    HEADER = b"HPHP49-C"
    PREFIX = b"\x9d\x2d\x40\xa7\x02"
    POSTAMBLE = b"\x2b\x31\x20\xe9\x02\x4d\x01\x00\x3b\xdc\xb3\x12\x03"

    IMAGE_DIRECTIVE_RE = re.compile(r"\\image\{([^}]+)\}")

    @staticmethod
    def _build_string_header(payload_len: int) -> bytes:
        """Calculates and packs the HP String prolog and length with half-byte alignment."""
        size_nibbles = 5 + (2 * payload_len)
        
        # HP Saturn 5-nibble overlap:
        # Prolog 0x02A2C is exactly 5 nibbles (C, 2, A, 2, 0).
        # Because it's an odd number, the size field starts in the upper half of 
        # the 3rd byte. We use a nibble array to pack it perfectly.
        nibbles = [
            0xC, 0x2, 0xA, 0x2, 0x0, # Prolog \x02A2C
            size_nibbles & 0xF,
            (size_nibbles >> 4) & 0xF,
            (size_nibbles >> 8) & 0xF,
            (size_nibbles >> 12) & 0xF,
            (size_nibbles >> 16) & 0xF
        ]
        
        header = bytearray()
        for i in range(0, len(nibbles), 2):
            header.append((nibbles[i+1] << 4) | nibbles[i])
            
        return bytes(header)

    def _apply_text_formatting_tags(self, text: str) -> str:
        """Translates inline formatting tags into TGV2 escape sequences."""
        text = text.replace("\r", "")
        
        text = text.replace("[/B]", "\x01B")
        text = text.replace("[B]", "\x01B")
        text = text.replace("[/INV]", "\x01V")
        text = text.replace("[INV]", "\x01V")
        text = text.replace("[/I]", "\x01/")
        text = text.replace("[I]", "\x01/")
        text = text.replace("[/U]", "\x01U")
        text = text.replace("[U]", "\x01U")

        text = text.replace("[SUB]", "\x014")
        text = text.replace("[SUP]", "\x013")
        text = text.replace("[NORM]", "\x011")

        return text

    def _encode_text_chunk(self, text: str) -> bytes:
        """Encodes a plain text chunk using the existing symbol map."""
        text = self._apply_text_formatting_tags(text)

        output = bytearray()
        for char in text:
            if char in HP_HEX_MAP:
                output.extend(HP_HEX_MAP[char])
            else:
                try:
                    output.extend(char.encode("latin-1"))
                except UnicodeEncodeError:
                    print(f"[WARNING] Unmapped character ignored: {char}")
                    output.extend(b"?")

        return bytes(output)

    def _build_image_object(self, image_ref: str, base_dir: Path) -> bytes:
        """
        Loads an image, converts it to 1-bit monochrome, and builds the 
        dynamic HP50g GROB object (with 1-byte padded rows, LSB first).
        """
        image_path = Path(image_ref)
        if not image_path.is_absolute():
            image_path = (base_dir / image_path).resolve()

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
                
                # HP50g uses 1 for Black, 0 for White. (LSB First Encoding)
                if pixel == 0:
                    row_byte |= (1 << bit_idx) 
                
                bit_idx += 1
                if bit_idx == 8:
                    grob_data.append(row_byte)
                    row_byte = 0
                    bit_idx = 0
            
            if bit_idx > 0:
                grob_data.append(row_byte)
                
        # Calculate Saturn 5-nibble sizes
        grob_len_nibbles = len(grob_data) * 2 + 10 + 5
        
        # Safe strict packing for the complex 5-nibble Saturn overlapped sequence
        nibbles = [
            0xE, 0x1, 0xB, 0x2, 0x0, # Prolog \x02B1E
            grob_len_nibbles & 0xF, (grob_len_nibbles >> 4) & 0xF, (grob_len_nibbles >> 8) & 0xF, (grob_len_nibbles >> 12) & 0xF, (grob_len_nibbles >> 16) & 0xF,
            height & 0xF, (height >> 4) & 0xF, (height >> 8) & 0xF, (height >> 12) & 0xF, (height >> 16) & 0xF,
            width & 0xF, (width >> 4) & 0xF, (width >> 8) & 0xF, (width >> 12) & 0xF, (width >> 16) & 0xF
        ]
        
        header = bytearray()
        for i in range(0, len(nibbles), 2):
            header.append((nibbles[i+1] << 4) | nibbles[i])
            
        return bytes(header) + grob_data

    def format_text(self, text: str, base_dir: Path | None = None) -> bytes:
            """
            Compiles the mixed text and image objects into a sequence of HP50g objects.
            TGV2 expects ONE Master String containing all text and escape markers, 
            followed sequentially by all GROB objects.
            """
            if base_dir is None:
                base_dir = Path.cwd()
    
            text = text.strip()
            
            master_string_data = bytearray()
            grobs_data = bytearray()
            
            last_end = 0
            image_index = 1  # TGV2 requires a 1-based index for embedded images
    
            for match in self.IMAGE_DIRECTIVE_RE.finditer(text):
                start, end = match.span()
                image_ref = match.group(1).strip()
    
                # 1. Extract and encode the text chunk before this image
                text_chunk = text[last_end:start]
                master_string_data.extend(self._encode_text_chunk(text_chunk))
                
                # 2. Build the GROB image object
                grob_bytes = self._build_image_object(image_ref, base_dir)
                
                if grob_bytes:
                    # 3. Inject the Image Escape Sequence (\x02 + dynamic index)
                    master_string_data.extend(b"\x02" + bytes([image_index]))
                    # 4. Queue the GROB data to be appended at the end of the file
                    grobs_data.extend(grob_bytes)
                    image_index += 1
                    
                last_end = end
    
            # 5. Encode any trailing text after the last image
            if last_end < len(text):
                trailing = text[last_end:]
                if trailing:
                    master_string_data.extend(self._encode_text_chunk(trailing))
    
            # 6. Assemble the final payload: [String Header] + [Master String] + [All GROBs]
            output = bytearray()
            output.extend(self._build_string_header(len(master_string_data)))
            output.extend(master_string_data)
            output.extend(grobs_data)
    
            return bytes(output)

    def generate_from_string(self, text: str, base_dir: Path | None = None) -> bytes:
        """Compiles mixed text/image content into a complete .T49 payload."""
        payload = self.format_text(text, base_dir=base_dir)
        
        # Payload now manages its own object wrapping, so we just attach the outer Library bounds
        return self.HEADER + self.PREFIX + payload + self.POSTAMBLE

    def generate_from_file(self, input_path: str, output_path: str) -> None:
        """Reads a text file and saves it as a .T49 file."""
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        t49_data = self.generate_from_string(content, base_dir=path.parent)

        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with open(out_path, "wb") as f:
            f.write(t49_data)

        print(f"[INFO] Successfully generated T49: {out_path} ({len(t49_data)} bytes)")

# --- Quick Test ---
if __name__ == "__main__":
    gen = T49Generator()
    gen.generate_from_file("test/input/testV2.txt", "test/output/testV2.T49")
