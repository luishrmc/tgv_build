from hp50g.session import KermitSession
from hp50g.transport import SerialTransport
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

        response = session.send_init()

        print("\n=== SEND-INIT ACK RECEIVED ===")
        print(f"seq  : {response.seq}")
        print(f"type : {response.ptype}")
        print(f"data : {response.data.hex()}")
        print(f"negotiated params: {session.negotiated}")

    finally:
        transport.close()


if __name__ == "__main__":
    main()