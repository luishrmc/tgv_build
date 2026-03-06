class KermitError(Exception):
    """Base exception for HP50g/Kermit communication errors."""


class KermitTimeoutError(KermitError):
    """Raised when a serial or protocol timeout occurs."""

class KermitNakError(KermitError):
    """Raised when the remote peer explicitly returns a NAK."""

    def __init__(self, message: str, seq: int | None = None, ptype: str | None = None):
        super().__init__(message)
        self.seq = seq
        self.ptype = ptype


class KermitSequenceError(KermitError):
    """Raised when the received sequence number does not match the transmitted one."""


class KermitChecksumError(KermitError):
    """Raised when a received packet has an invalid checksum."""


class KermitProtocolError(KermitError):
    """Raised when a packet is structurally valid but semantically unexpected."""


class KermitTransportError(KermitError):
    """Raised for transport-layer issues such as unopened serial ports."""

class KermitRemoteError(KermitError):
    """Raised when the remote peer sends an ERROR packet."""
