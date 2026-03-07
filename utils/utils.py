def hex_bytes(data: bytes) -> str:
    return data.hex()

def debug_log(enabled: bool, message: str) -> None:
    if enabled:
        print(message)
