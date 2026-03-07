"""
HP50g Kermit Packet Encapsulation
=================================

This module defines the structural unit of the Kermit protocol: the Packet.
It handles the transformation between raw application bytes and the 
specially encoded 'wire' format required for serial transmission.

Key Features:
* 6-bit Checksum: Implements the standard Kermit Type-1 checksum.
* Control Character Quoting: Transforms non-printable characters into 
  printable sequences using the '#' prefix.
* Robust Decoding: Validates packet length, SOH presence, and checksum 
  integrity before presenting data to the session layer.
"""

from dataclasses import dataclass
from utils.constants import SOH
from utils.exceptions import KermitChecksumError, KermitProtocolError

_QCTL = ord('#')   # must match the QCTL negotiated in Send-Init (0x23)


def kermit_checksum(frame_wo_soh: bytes) -> int:
    """
    Calculate the Kermit 6-bit checksum over the packet frame.
    
    The checksum covers everything from the LEN byte to the end of the DATA.
    """
    total = sum(frame_wo_soh)
    return ((total + ((total & 0xC0) >> 6)) & 0x3F) + 0x20


def _kermit_quote(data: bytes, qctl: int = _QCTL) -> bytes:
    """
    Escape control bytes and the quote character itself for safe transmission.

    Converts characters < 0x20 or 0x7F into printable ASCII sequences 
    starting with the quote character (standard is '#').
    """
    out = bytearray()
    for b in data:
        if b < 0x20 or b == 0x7F:
            out.append(qctl)
            out.append(b ^ 0x40)
        elif b == qctl:
            out.append(qctl)
            out.append(qctl)
        else:
            out.append(b)
    return bytes(out)


def _kermit_unquote(data: bytes, qctl: int = _QCTL) -> bytes:
    """
    Restore escaped control bytes to their original 8-bit values.

    This reverses the process of _kermit_quote for received packets.
    """
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == qctl and i + 1 < len(data):
            nxt = data[i + 1]
            out.append(qctl if nxt == qctl else nxt ^ 0x40)
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


@dataclass
class KermitPacket:
    """
    Represents a single Kermit protocol frame.
    
    Attributes:
        seq: The sequence number (0-63).
        ptype: The single-character packet type (e.g., 'D' for Data, 'Y' for ACK).
        data: The raw application bytes (unquoted).
    """
    seq:   int
    ptype: str
    data:  bytes = b""

    def encode(self) -> bytes:
        """
        Convert the packet into a byte string ready for serial transmission.
        
        Handles sequence encoding, data quoting, length calculation, and checksumming.
        """
        seq_char = self.seq + 32
        quoted   = _kermit_quote(self.data)
        body     = bytes([seq_char]) + self.ptype.encode("ascii") + quoted
        length_char = len(body) + 1 + 32   # +1 for the checksum byte
        header   = bytes([length_char])
        check    = kermit_checksum(header + body)
        return bytes([SOH]) + header + body + bytes([check])

    @staticmethod
    def decode(raw: bytes) -> "KermitPacket":
        """
        Parse a raw byte stream into a structured KermitPacket object.
        
        Performs validation on SOH, length, and checksum before unquoting the data.
        """
        if len(raw) < 5:
            raise KermitProtocolError(f"Packet too short: {raw.hex()}")
        if raw[0] != SOH:
            raise KermitProtocolError(f"Missing SOH: {raw.hex()}")

        length         = raw[1] - 32
        expected_total = 2 + length
        if len(raw) < expected_total:
            raise KermitProtocolError(
                f"Incomplete packet: expected {expected_total}, got {len(raw)}"
            )

        frame      = raw[:expected_total]
        seq        = frame[2] - 32
        ptype      = chr(frame[3])
        recv_check = frame[-1]
        calc_check = kermit_checksum(frame[1:-1])

        if recv_check != calc_check:
            raise KermitChecksumError(
                f"Checksum mismatch: recv=0x{recv_check:02x}, calc=0x{calc_check:02x}"
            )

        data = _kermit_unquote(frame[4:-1])
        return KermitPacket(seq=seq, ptype=ptype, data=data)