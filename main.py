from hp50g.transport import SerialTransport
from hp50g.session import KermitSession
from utils.exceptions import KermitError
from utils.constants import (
    DEFAULT_PORT,
    DEFAULT_BAUDRATE,
    DEFAULT_TIMEOUT,
    DEFAULT_DEBUG,
)
from utils.utils import build_minimal_hp_ascii_program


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

        print("\n=== STEP 0: SEND-INIT ===")
        init_resp = session.send_init()
        print(f"[INFO] Send-Init ACK: seq={init_resp.seq} data={init_resp.data.hex()}")
        print(f"[INFO] Negotiated: {session.negotiated}")
        print(f"[INFO] Max data size: {session.max_data_size()} bytes")

        payload = build_minimal_hp_ascii_program()

        print("\n=== ASCII SOURCE PREVIEW ===")
        print(payload.decode("ascii"))

        session.upload_bytes(
            remote_name="TESTSRC",
            data=payload,
            auto_init=False,
            show_progress=True,
        )

    except KermitError as exc:
        print(f"[ERROR] {exc}")

    finally:
        transport.close()


if __name__ == "__main__":
    main()