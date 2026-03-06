import time
import serial

from utils.constants import SOH, DEFAULT_BAUDRATE, DEFAULT_TIMEOUT
from hp50g.packet import KermitPacket


class SerialTransport:
    def __init__(
        self,
        port: str,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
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

    def close(self) -> None:
        if self.ser and self.ser.is_open:
            self.ser.close()

    def flush_input(self) -> None:
        if self.ser is None:
            raise RuntimeError("Serial port not open")
        self.ser.reset_input_buffer()

    def send_packet(self, packet: KermitPacket) -> None:
        if self.ser is None:
            raise RuntimeError("Serial port not open")
        raw = packet.encode()
        self.ser.write(raw)
        self.ser.flush()

    def read_packet(self) -> KermitPacket:
        if self.ser is None:
            raise RuntimeError("Serial port not open")

        start = time.monotonic()

        # Step 1: wait for SOH
        while True:
            b = self.ser.read(1)
            if not b:
                raise TimeoutError("Timed out waiting for SOH")
            if b[0] == SOH:
                break
            if time.monotonic() - start > self.timeout:
                raise TimeoutError("Timed out before SOH")

        # Step 2: read LEN
        length_raw = self.ser.read(1)
        if len(length_raw) != 1:
            raise TimeoutError("Timed out waiting for LEN")

        length = length_raw[0] - 32
        if length < 3:
            raise ValueError(f"Invalid Kermit length: {length}")

        # Step 3: read exactly the remaining frame bytes
        remainder = self.ser.read(length)
        if len(remainder) != length:
            raise TimeoutError(
                f"Incomplete packet body: expected {length}, got {len(remainder)}"
            )

        raw = bytes([SOH]) + length_raw + remainder

        # Optional CR after frame
        trailer = self.ser.read(1)
        if trailer and trailer[0] != 0x0D:
            # If it is not CR, keep behavior simple for now and ignore it.
            pass

        return KermitPacket.decode(raw)