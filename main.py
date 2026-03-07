from hp50g.transport import SerialTransport
from hp50g.session import KermitSession
from utils.exceptions import KermitError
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

        text_content = "Hello HP50g! This is a TGV 2.1 test."

        # Natural Python string — encode() now quotes \r (→ #M) and \n (→ #J)
        payload = f"%%HP: T(1)A(R)F(.);\r\n\"{text_content}\"\r\n".encode("ascii")

        print(f"[INFO] Payload ({len(payload)} bytes): {payload!r}")

        session.upload_bytes(
            remote_name="MYDATA",
            data=payload,
            show_progress=True,
        )

    except KermitError as exc:
        print(f"[ERROR] {exc}")

    finally:
        transport.close()


if __name__ == "__main__":
    main()
