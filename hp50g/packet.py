from dataclasses import dataclass
from utils.constants import SOH
from utils.exceptions import KermitChecksumError, KermitProtocolError


def kermit_checksum(frame_wo_soh: bytes) -> int:
    """
    Kermit 6-bit checksum over LEN..DATA.
    """
    total = sum(frame_wo_soh)
    return ((total + ((total & 0xC0) >> 6)) & 0x3F) + 0x20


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
            raise KermitProtocolError(f"Packet too short: {raw.hex()}")

        if raw[0] != SOH:
            raise KermitProtocolError(f"Missing SOH: {raw.hex()}")

        length = raw[1] - 32
        expected_total = 2 + length  # SOH + LEN + remaining chars

        if len(raw) < expected_total:
            raise KermitProtocolError(
                f"Incomplete packet: expected {expected_total}, got {len(raw)}"
            )

        frame = raw[:expected_total]

        seq = frame[2] - 32
        ptype = chr(frame[3])
        data = frame[4:-1]
        recv_check = frame[-1]
        calc_check = kermit_checksum(frame[1:-1])

        if recv_check != calc_check:
            raise KermitChecksumError(
                f"Checksum mismatch: recv=0x{recv_check:02x}, calc=0x{calc_check:02x}"
            )

        return KermitPacket(seq=seq, ptype=ptype, data=data)