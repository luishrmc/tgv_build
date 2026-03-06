from utils.constants import (
    DEFAULT_RETRIES,
    PKT_SEND_INIT,
    PKT_ACK,
    PKT_NAK,
    PKT_FILE_HEADER,
    PKT_DATA,
    PKT_EOF,
    PKT_BREAK,
)
from utils.utils import build_send_init_data
from hp50g.packet import KermitPacket


class KermitSession:
    def __init__(self, transport, retries: int = DEFAULT_RETRIES) -> None:
        self.transport = transport
        self.retries = retries
        self.seq = 0
        self.negotiated = {}

    def next_seq(self) -> int:
        current = self.seq
        self.seq = (self.seq + 1) % 64
        return current

    def _send_and_expect_ack(self, packet: KermitPacket) -> KermitPacket:
        last_error = None

        for attempt in range(1, self.retries + 1):
            try:
                print(
                    f"[DEBUG] TX: seq={packet.seq} type={packet.ptype} data={packet.data.hex()}"
                )
                self.transport.send_packet(packet)

                response = self.transport.read_packet()
                print(
                    f"[DEBUG] RX: seq={response.seq} type={response.ptype} data={response.data.hex()}"
                )

                if response.seq != packet.seq:
                    raise RuntimeError(
                        f"Sequence mismatch: sent={packet.seq}, recv={response.seq}"
                    )

                if response.ptype == PKT_ACK:
                    return response

                if response.ptype == PKT_NAK:
                    raise RuntimeError("Received NAK")

                raise RuntimeError(f"Expected ACK, got {response.ptype}")

            except Exception as exc:
                last_error = exc
                print(f"[WARN] attempt {attempt} failed: {exc}")

        raise RuntimeError(f"Failed after {self.retries} attempts: {last_error}")

    def parse_send_init_ack(self, data: bytes) -> dict:
        parsed = {}

        if len(data) > 0:
            parsed["maxl"] = data[0] - 32
        if len(data) > 1:
            parsed["time"] = data[1] - 32
        if len(data) > 2:
            parsed["npad"] = data[2] - 32
        if len(data) > 3:
            parsed["padc_value"] = data[3] - 32
            parsed["padc_char"] = chr(parsed["padc_value"])
        if len(data) > 4:
            parsed["eol"] = data[4] - 32
        if len(data) > 5:
            parsed["qctl"] = chr(data[5])
        if len(data) > 6:
            parsed["qbin"] = None if data[6] == 0x20 else chr(data[6])
        if len(data) > 7:
            parsed["chkt"] = chr(data[7])

        return parsed

    def send_init(self) -> KermitPacket:
        payload = build_send_init_data()
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_SEND_INIT,
            data=payload,
        )
        response = self._send_and_expect_ack(packet)
        self.negotiated = self.parse_send_init_ack(response.data)
        return response

    def send_file_header(self, remote_name: str) -> KermitPacket:
        payload = remote_name.encode("ascii")
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_FILE_HEADER,
            data=payload,
        )
        return self._send_and_expect_ack(packet)

    def send_data(self, chunk: bytes) -> KermitPacket:
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_DATA,
            data=chunk,
        )
        return self._send_and_expect_ack(packet)

    def send_eof(self) -> KermitPacket:
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_EOF,
            data=b"",
        )
        return self._send_and_expect_ack(packet)

    def send_break(self) -> KermitPacket:
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_BREAK,
            data=b"",
        )
        return self._send_and_expect_ack(packet)

    def send_small_test_file(self, remote_name: str = "TEST", payload: bytes = b"HELLO") -> None:
        print("\n=== STEP 1: SEND-INIT ===")
        init_resp = self.send_init()
        print(f"[INFO] Send-Init ACK: seq={init_resp.seq} data={init_resp.data.hex()}")
        print(f"[INFO] Negotiated: {self.negotiated}")

        print("\n=== STEP 2: FILE HEADER ===")
        fh_resp = self.send_file_header(remote_name)
        print(f"[INFO] File Header ACK: seq={fh_resp.seq}")

        print("\n=== STEP 3: DATA ===")
        data_resp = self.send_data(payload)
        print(f"[INFO] Data ACK: seq={data_resp.seq}")

        print("\n=== STEP 4: EOF ===")
        eof_resp = self.send_eof()
        print(f"[INFO] EOF ACK: seq={eof_resp.seq}")

        print("\n=== STEP 5: BREAK ===")
        brk_resp = self.send_break()
        print(f"[INFO] Break ACK: seq={brk_resp.seq}")

        print("\n=== TEST TRANSFER FINISHED ===")