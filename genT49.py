"""
HP50g T49 Generator
===================
Generates .T49 files compatible with the TGV2 text viewer on the HP50g.
It encapsulates text into an HP Library Data object (Lib 679) and handles
the Saturn architecture's 5-nibble size encoding.
"""

from pathlib import Path
from utils.charmap import HP_HEX_MAP
import filecmp

class T49Generator:
    # Static HP/TGV2 Object Signatures
    HEADER = b"HPHP49-C"
    PREFIX = b"\x9d\x2d\x40\xa7\x02"
    POSTAMBLE = b"\x2b\x31\x20\xe9\x02\x4d\x01\x00\x3b\xdc\xb3\x12\x03"

    @staticmethod
    def _build_string_header(payload_len: int) -> bytes:
        """Calculates and packs the HP String prolog and length."""
        size_nibbles = 5 + (2 * payload_len)
        
        s0 = size_nibbles & 0xF
        s1 = (size_nibbles >> 4) & 0xF
        s2 = (size_nibbles >> 8) & 0xF
        s3 = (size_nibbles >> 12) & 0xF
        s4 = (size_nibbles >> 16) & 0xF
        
        byte0 = 0x2C
        byte1 = 0x2A
        byte2 = (s0 << 4) | 0x00
        byte3 = (s2 << 4) | s1
        byte4 = (s4 << 4) | s3
        
        return bytes([byte0, byte1, byte2, byte3, byte4])

    def format_text(self, text: str) -> bytes:
        """Translates Unicode and tags into HP50g binary format."""
        
        # 1. Replace formatting tags with TGV2 escape sequences
        # Note: Replace closing tags first so they don't get partially matched!
        
        # Toggles (Same code turns it ON and OFF)
        text = text.replace("[/B]", "\x01B")    # Bold Toggle
        text = text.replace("[B]", "\x01B")     
        text = text.replace("[/INV]", "\x01V")  # Reverse Video Toggle
        text = text.replace("[INV]", "\x01V")   
        text = text.replace("[/I]", "\x01/")    # Italic Toggle
        text = text.replace("[I]", "\x01/")     
        text = text.replace("[/U]", "\x01U")    # Underline Toggle
        text = text.replace("[U]", "\x01U")     
        
        # Absolute States
        text = text.replace("[SUB]", "\x014")   # Subscript Mode
        text = text.replace("[SUP]", "\x013")   # Superscript Mode
        text = text.replace("[NORM]", "\x011")  # Normal Text Reset
        
        # 2. Map characters character-by-character
        output = bytearray()
        i = 0
        while i < len(text):
            char = text[i]
            if char in HP_HEX_MAP:
                output.extend(HP_HEX_MAP[char])
            else:
                # Standard characters get encoded to Latin-1
                output.extend(char.encode("latin-1", errors="replace"))
            i += 1
            
        return bytes(output)

    def generate_from_string(self, text: str) -> bytes:
        """Compiles the text into a complete valid .T49 binary payload."""
        payload = self.format_text(text)
        string_header = self._build_string_header(len(payload))
        
        return self.HEADER + self.PREFIX + string_header + payload + self.POSTAMBLE

    def generate_from_file(self, input_path: str, output_path: str) -> None:
        """Reads a text file and saves it as a .T49 file."""
        path = Path(input_path)
        if not path.exists():
            raise FileNotFoundError(f"Input file not found: {path}")

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        t49_data = self.generate_from_string(content)

        out_path = Path(output_path)
        with open(out_path, "wb") as f:
            f.write(t49_data)
        
        print(f"[INFO] Successfully generated T49: {out_path} ({len(t49_data)} bytes)")

# --- Quick Test ---
if __name__ == "__main__":
    gen = T49Generator()
    gen.generate_from_file("test/input/testV1.txt", "output/testV1.T49")
