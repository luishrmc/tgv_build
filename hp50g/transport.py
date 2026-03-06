import time
import serial

from utils.constants import SOH, CR, DEFAULT_BAUDRATE, DEFAULT_TIMEOUT
from utils.utils import debug_log
from utils.exceptions import KermitTimeoutError, KermitTransportError, KermitProtocolError
from hp50g.packet import KermitPacket


class SerialTransport:
    def __init__(
        self,
        port: str,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout: float = DEFAULT_TIMEOUT,
        debug: bool = False,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.debug = debug
        self.ser: serial.Serial | None = None

    def open(self) -> None:
        self.ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=8,
            parity="N",
            stopbits=1,
            timeout=self.timeout,
        )
        debug_log(self.debug, f"[DEBUG] Opened serial port {self.port} @ {self.baudrate}")

    def close(self) -> None:
        if self.ser and self.ser.is_open:
            self.ser.close()
            debug_log(self.debug, f"[DEBUG] Closed serial port {self.port}")

    def flush_input(self) -> None:
        if self.ser is None:
            raise KermitTransportError("Serial port not open")
        self.ser.reset_input_buffer()
        debug_log(self.debug, "[DEBUG] Input buffer flushed")

    def send_packet(self, packet: KermitPacket) -> None:
        if self.ser is None:
            raise KermitTransportError("Serial port not open")

        raw = packet.encode()
        debug_log(self.debug, f"[DEBUG] TX raw: {raw.hex()}")
        self.ser.write(raw)
        self.ser.flush()

    def read_packet(self) -> KermitPacket:
        if self.ser is None:
            raise KermitTransportError("Serial port not open")

        start = time.monotonic()

        while True:
            b = self.ser.read(1)
            if not b:
                raise KermitTimeoutError("Timed out waiting for SOH")
            if b[0] == SOH:
                break
            if time.monotonic() - start > self.timeout:
                raise KermitTimeoutError("Timed out before SOH")

        length_raw = self.ser.read(1)
        if len(length_raw) != 1:
            raise KermitTimeoutError("Timed out waiting for LEN")

        length = length_raw[0] - 32
        if length < 3:
            raise KermitProtocolError(f"Invalid packet length: {length}")

        remainder = self.ser.read(length)
        if len(remainder) != length:
            raise KermitTimeoutError(
                f"Incomplete packet body: expected {length}, got {len(remainder)}"
            )

        raw = bytes([SOH]) + length_raw + remainder

        trailer = self.ser.read(1)
        if trailer and trailer[0] != CR:
            debug_log(self.debug, f"[DEBUG] Ignored non-CR trailer byte: 0x{trailer[0]:02x}")

        debug_log(self.debug, f"[DEBUG] RX raw: {raw.hex()}")
        return KermitPacket.decode(raw)