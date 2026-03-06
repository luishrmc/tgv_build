def hex_bytes(data: bytes) -> str:
    return data.hex()

def build_send_init_data() -> bytes:
    """
    Build a conservative Kermit Send-Init parameter block.

    Fields are encoded as printable characters by adding 32.
    This starter block is intentionally simple and safe.

    Byte meaning (classic short packet Kermit style):
    1. MAXL  - max incoming packet length
    2. TIME  - timeout
    3. NPAD  - padding count
    4. PADC  - padding character
    5. EOL   - end-of-line
    6. QCTL  - control quote character
    """
    maxl = 94 + 32        # standard conservative size
    timeo = 5 + 32        # 5 second timeout
    npad = 0 + 32         # no padding
    padc = 0 + 32         # pad char unused
    eol = 13 + 32         # carriage return
    qctl = ord("#")       # control quote

    return bytes([maxl, timeo, npad, padc, eol, qctl])

def debug_log(enabled: bool, message: str) -> None:
    if enabled:
        print(message)

def build_minimal_hp_ascii_program() -> bytes:
    lines = [
        "%%HP: ;",
        ":: 1 2 + ;",
        "",
    ]
    text = "\r\n".join(lines)
    return text.encode("ascii")
