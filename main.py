from hp50g.transport import SerialTransport
from hp50g.session import KermitSession
from utils.exceptions import KermitError
from utils.utils import build_minimal_hp_ascii_program  # Import the helper
from utils.constants import (
    DEFAULT_PORT,
    DEFAULT_BAUDRATE,
    DEFAULT_TIMEOUT,
    DEFAULT_DEBUG,
)

def main() -> None:
    transport = SerialTransport(
        port=DEFAULT_PORT,
        baudrate=DEFAULT_BAUDRATE,
        timeout=DEFAULT_TIMEOUT,
        debug=DEFAULT_DEBUG,
    )

    try:
        transport.open()
        transport.flush_input()

        session = KermitSession(
            transport=transport,
            retries=3,
            debug=DEFAULT_DEBUG,
        )

        # Build the specific HP-formatted payload
        payload = build_minimal_hp_ascii_program()
        
        # Execute the upload
        session.upload_bytes(
            remote_name="TESTPROG",
            data=payload,
            show_progress=True
        )

    except KermitError as exc:
        print(f"[ERROR] {exc}")

    finally:
        transport.close()

if __name__ == "__main__":
    main()
