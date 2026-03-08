from pathlib import Path

from hp50g.transport import SerialTransport
from hp50g.session import KermitSession
from utils.exceptions import KermitError
from utils.constants import (
    DEFAULT_PORT,
    DEFAULT_BAUDRATE,
    DEFAULT_TIMEOUT,
    DEFAULT_DEBUG,
    DEFAULT_RETRIES,
)

from utils.utils import is_equal_bytes, print_file_bytes

def main() -> None:
    # 1. Setup transport with your existing constants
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
            retries=DEFAULT_RETRIES,
            debug=DEFAULT_DEBUG,
        )

        # 2. Define the local file and remote variable name
        local_filename = "input/test.txt"
        remote_var_name = "TESTVAR"
        
        # 5. Execute the upload using the session manager
        session.upload_text_file(
            remote_name=remote_var_name,
            local_path=local_filename,
        )

    except FileNotFoundError:
        print(f"[ERROR] Local file not found.")
    except KermitError as exc:
        print(f"[ERROR] {exc}")
    finally:
        transport.close()

if __name__ == "__main__":
    #main()
    files = ['genT49Image.T49', 'testV2.T49']
    #print_file_bytes(files)
    is_equal = is_equal_bytes(files)
    print(f"Files are {'identical' if is_equal else 'different'}")
    if not is_equal:
        print_file_bytes(files)
