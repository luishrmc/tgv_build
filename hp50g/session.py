from utils.constants import PKT_SEND_INIT, PKT_ACK
from utils.utils import build_send_init_data
from hp50g.packet import KermitPacket


class KermitSession:
    def __init__(self, transport, retries=3):
        self.transport = transport
        self.retries = retries
        self.seq = 0
        self.negotiated = {}

    def next_seq(self) -> int:
        current = self.seq
        self.seq = (self.seq + 1) % 64
        return current

    def send_and_expect_ack(self, packet: KermitPacket) -> KermitPacket:
        last_error = None

        for attempt in range(1, self.retries + 1):
            try:
                print(f"[DEBUG] TX: seq={packet.seq} type={packet.ptype} data={packet.data.hex()}")
                self.transport.send_packet(packet)

                response = self.transport.read_packet()
                print(f"[DEBUG] RX: seq={response.seq} type={response.ptype} data={response.data.hex()}")

                if response.ptype == PKT_ACK:
                    return response

                raise RuntimeError(f"Expected ACK, got {response.ptype}")

            except Exception as exc:
                last_error = exc
                print(f"[WARN] attempt {attempt} failed: {exc}")

        raise RuntimeError(f"Failed after {self.retries} attempts: {last_error}")

    def send_init(self) -> KermitPacket:
        payload = build_send_init_data()

        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_SEND_INIT,
            data=payload,
        )

        response = self.send_and_expect_ack(packet)

        self.negotiated = self.parse_send_init_ack(response.data)
        return response

    def parse_send_init_ack(self, data: bytes) -> dict:
        """
        Parse returned negotiation bytes from ACK to Send-Init.
        Keep this tolerant: HP50g may return fewer fields than expected.
        """
        parsed = {}

        if len(data) > 0:
            parsed["maxl"] = data[0] - 32
        if len(data) > 1:
            parsed["time"] = data[1] - 32
        if len(data) > 2:
            parsed["npad"] = data[2] - 32
        if len(data) > 3:
            parsed["padc"] = data[3] - 32
        if len(data) > 4:
            parsed["eol"] = data[4] - 32
        if len(data) > 5:
            parsed["qctl"] = chr(data[5])

        return parsed