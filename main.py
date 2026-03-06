from hp50g.transport import SerialTransport
from hp50g.session import KermitSession
from utils.constants import DEFAULT_PORT, DEFAULT_BAUDRATE, DEFAULT_TIMEOUT


def main() -> None:
    transport = SerialTransport(
        port=DEFAULT_PORT,
        baudrate=DEFAULT_BAUDRATE,
        timeout=DEFAULT_TIMEOUT,
    )

    try:
        transport.open()
        transport.flush_input()

        session = KermitSession(transport=transport, retries=3)
        session.send_small_test_file(
            remote_name="TEST",
            payload=b"HELLO",
        )

    finally:
        transport.close()


if __name__ == "__main__":
    main()