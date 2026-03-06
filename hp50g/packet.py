from dataclasses import dataclass
from utils.constants import SOH, CR
from utils.utils import kermit_checksum


@dataclass
class KermitPacket:
    seq: int
    ptype: str
    data: bytes = b""

    def encode(self) -> bytes:
        seq_char = self.seq + 32
        body = bytes([seq_char]) + self.ptype.encode("ascii") + self.data
        length_char = len(body) + 1 + 32  # +1 for checksum
        header = bytes([length_char])
        check = kermit_checksum(header + body)
        return bytes([SOH]) + header + body + bytes([check])

    @staticmethod
    def decode(raw: bytes) -> "KermitPacket":
        if len(raw) < 5:
            raise ValueError(f"Packet too short: {raw.hex()}")

        if raw[0] != SOH:
            raise ValueError(f"Missing SOH: {raw.hex()}")

        length = raw[1] - 32
        expected_total = 2 + length  # SOH + LEN + <length bytes after LEN>

        if len(raw) < expected_total:
            raise ValueError(
                f"Incomplete packet: expected {expected_total} bytes, got {len(raw)}"
            )

        frame = raw[:expected_total]

        seq = frame[2] - 32
        ptype = chr(frame[3])

        # frame layout:
        # [SOH][LEN][SEQ][TYPE][DATA...][CHECK]
        data = frame[4:-1]
        received_check = frame[-1]
        computed_check = kermit_checksum(frame[1:-1])

        if received_check != computed_check:
            raise ValueError(
                f"Checksum mismatch: recv=0x{received_check:02x}, calc=0x{computed_check:02x}"
            )

        return KermitPacket(seq=seq, ptype=ptype, data=data)

    @staticmethod
    def strip_trailing(raw: bytes) -> bytes:
        """
        HP50g may append CR after the packet.
        """
        return raw.rstrip(bytes([CR]))