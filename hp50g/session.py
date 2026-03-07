"""
HP50g Kermit Session Manager
============================

This module implements the Kermit protocol state machine for high-level 
file transfers. It manages sequence numbers, protocol negotiation (Send-Init), 
data chunking, and the specific packet flow required by the HP50g.

Protocol Flow (Upload):
  S (Init) -> F (Header) -> D (Data) -> Z (EOF) -> B (Break)

Protocol Flow (Receive):
  Passive wait for S -> F -> D -> Z -> B

The session manager ensures that data is properly 'chunked' to fit within 
negotiated limits and handles basic retry logic for reliable transmission.
"""

from pathlib import Path

from utils.constants import (
    DEFAULT_RETRIES,
    DEFAULT_NEGOTIATED_MAXL,
    KERMIT_NON_DATA_OVERHEAD,
    PKT_SEND_INIT,
    PKT_ACK,
    PKT_NAK,
    PKT_FILE_HEADER,
    PKT_DATA,
    PKT_EOF,
    PKT_BREAK,
    PKT_ERROR,
)
from utils.utils import debug_log
from utils.exceptions import (
    KermitNakError,
    KermitProtocolError,
    KermitSequenceError,
    KermitRemoteError,
)
from hp50g.packet import KermitPacket

def _build_send_init_data() -> bytes:
    """
    Build a conservative Kermit Send-Init parameter block.

    Fields are encoded as printable characters by adding 32.
    This starter block is intentionally simple and safe.

    Byte meaning (classic short packet Kermit style):
    1. MAXL  - max incoming packet length
    2. TIME  - timeout
    3. NPAD  - padding count
    4. PADC  - padding character
    5. EOL   - end-of-line
    6. QCTL  - control quote character
    """
    maxl = 94 + 32        # standard conservative size
    timeo = 5 + 32        # 5 second timeout
    npad = 0 + 32         # no padding
    padc = 0 + 32         # pad char unused
    eol = 13 + 32         # carriage return
    qctl = ord("#")       # control quote

    return bytes([maxl, timeo, npad, padc, eol, qctl])

class KermitSession:
    def __init__(self, transport, retries: int = DEFAULT_RETRIES, debug: bool = False) -> None:
        """Initialize the session with a transport layer and protocol state."""
        self.transport = transport
        self.retries = retries
        self.debug = debug
        self.seq = 0
        self.negotiated: dict = {}
        self.initialized = False

    def next_seq(self) -> int:
        """Increment and return the next sequence number (modulo 64)."""
        current = self.seq
        self.seq = (self.seq + 1) % 64
        return current

    def negotiated_maxl(self) -> int:
        """Return the maximum packet length negotiated during Send-Init."""
        return self.negotiated.get("maxl", DEFAULT_NEGOTIATED_MAXL)

    def max_data_size(self) -> int:
        """
        Calculate the safe number of raw bytes per DATA packet.
        
        Accounts for Kermit overhead and worst-case quoting expansion.
        """
        maxl   = self.negotiated_maxl()
        usable = maxl - KERMIT_NON_DATA_OVERHEAD
        if usable <= 0:
            raise KermitProtocolError(
                f"Negotiated MAXL is invalid for data packets: {maxl}"
            )
        return usable // 2

    def chunk_data(self, data: bytes) -> list[bytes]:
        """Split a large byte array into protocol-compliant smaller chunks."""
        chunk_size = self.max_data_size()
        return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]

    def _send_and_expect_ack(self, packet: KermitPacket) -> KermitPacket:
        """Transmit a packet and block until a valid ACK or NAK is received."""
        last_error = None

        for attempt in range(1, self.retries + 1):
            try:
                debug_log(
                    self.debug,
                    f"[DEBUG] TX: seq={packet.seq} type={packet.ptype} data={packet.data.hex()}",
                )

                self.transport.send_packet(packet)
                response = self.transport.read_packet()

                debug_log(
                    self.debug,
                    f"[DEBUG] RX: seq={response.seq} type={response.ptype} data={response.data.hex()}",
                )

                if response.seq != packet.seq:
                    raise KermitSequenceError(
                        f"Sequence mismatch: sent={packet.seq}, recv={response.seq}"
                    )

                if response.ptype == PKT_ACK:
                    return response

                if response.ptype == PKT_NAK:
                    raise KermitNakError(
                        message=f"Received NAK for seq={packet.seq} type={packet.ptype}",
                        seq=packet.seq,
                        ptype=packet.ptype,
                    )

                if response.ptype == PKT_ERROR:
                    message = response.data.decode("ascii", errors="replace")
                    raise KermitRemoteError(
                        f"Remote error for seq={packet.seq} type={packet.ptype}: {message}"
                    )

                raise KermitProtocolError(
                    f"Expected ACK, got packet type '{response.ptype}'"
                )

            except KermitNakError:
                raise
            except Exception as exc:
                last_error = exc
                debug_log(self.debug, f"[WARN] attempt {attempt} failed: {exc}")

        raise KermitProtocolError(
            f"Failed after {self.retries} attempts: {last_error}"
        )

    def _send_ack(self, seq: int, data: bytes = b"") -> None:
        """Send an ACK packet to the remote peer."""
        ack = KermitPacket(seq=seq, ptype=PKT_ACK, data=data)
        debug_log(
            self.debug,
            f"[DEBUG] TX ACK: seq={ack.seq} type={ack.ptype} data={ack.data.hex()}",
        )
        self.transport.send_packet(ack)

    def _send_nak(self, seq: int, data: bytes = b"") -> None:
        """Send a NAK packet to the remote peer."""
        nak = KermitPacket(seq=seq, ptype=PKT_NAK, data=data)
        debug_log(
            self.debug,
            f"[DEBUG] TX NAK: seq={nak.seq} type={nak.ptype} data={nak.data.hex()}",
        )
        self.transport.send_packet(nak)

    def parse_send_init_ack(self, data: bytes) -> dict:
        """Decode the parameter block from a Send-Init (S) or ACK (Y) packet."""
        parsed: dict = {}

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
        """Perform the protocol handshake to negotiate packet parameters."""
        payload = _build_send_init_data()
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_SEND_INIT,
            data=payload,
        )
        response = self._send_and_expect_ack(packet)
        self.negotiated = self.parse_send_init_ack(response.data)
        self.initialized = True
        return response

    def ensure_initialized(self) -> None:
        """Check if negotiation has occurred; if not, trigger Send-Init."""
        if not self.initialized:
            self.send_init()

    def send_file_header(self, remote_name: str) -> KermitPacket:
        """Transmit the filename to be used on the remote device."""
        payload = remote_name.encode("ascii")
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_FILE_HEADER,
            data=payload,
        )
        return self._send_and_expect_ack(packet)

    def send_data(self, chunk: bytes) -> KermitPacket:
        """Transmit a single chunk of file data."""
        if len(chunk) > self.max_data_size():
            raise KermitProtocolError(
                f"Data chunk too large: {len(chunk)} > {self.max_data_size()}"
            )

        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_DATA,
            data=chunk,
        )
        return self._send_and_expect_ack(packet)

    def send_eof(self) -> KermitPacket:
        """Signal the end of the current file transfer."""
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_EOF,
            data=b"",
        )
        return self._send_and_expect_ack(packet)

    def send_break(self) -> KermitPacket:
        """Signal the end of the entire transmission session."""
        packet = KermitPacket(
            seq=self.next_seq(),
            ptype=PKT_BREAK,
            data=b"",
        )
        return self._send_and_expect_ack(packet)

    def upload_bytes(
        self,
        remote_name: str,
        data: bytes,
        auto_init: bool = True,
        show_progress: bool = True,
    ) -> None:
        """High-level method to upload a byte array as a file to the HP50g."""
        if not remote_name:
            raise KermitProtocolError("remote_name must not be empty")

        try:
            remote_name.encode("ascii")
        except UnicodeEncodeError as exc:
            raise KermitProtocolError(
                "remote_name must contain ASCII characters only"
            ) from exc

        if auto_init:
            self.ensure_initialized()

        chunks = self.chunk_data(data)

        print("\n=== UPLOAD START ===")
        print(f"[INFO] Remote name      : {remote_name}")
        print(f"[INFO] Total bytes      : {len(data)}")
        print(f"[INFO] Negotiated MAXL  : {self.negotiated_maxl()}")
        print(f"[INFO] Data chunk size  : {self.max_data_size()}")
        print(f"[INFO] Number of chunks : {len(chunks)}")

        print("\n=== STEP 1: FILE HEADER ===")
        fh_resp = self.send_file_header(remote_name)
        print(f"[INFO] File Header ACK: seq={fh_resp.seq}")

        print("\n=== STEP 2: DATA PACKETS ===")
        sent = 0
        total = len(data)

        if total == 0:
            print("[INFO] Empty payload: no DATA packets will be sent")
        else:
            for index, chunk in enumerate(chunks, start=1):
                resp = self.send_data(chunk)
                sent += len(chunk)

                if show_progress:
                    print(
                        f"[INFO] DATA ACK: seq={resp.seq} "
                        f"chunk={index}/{len(chunks)} "
                        f"bytes={len(chunk)} "
                        f"sent={sent}/{total}"
                    )

        print("\n=== STEP 3: EOF ===")
        eof_resp = self.send_eof()
        print(f"[INFO] EOF ACK: seq={eof_resp.seq}")

        print("\n=== STEP 4: BREAK ===")
        brk_resp = self.send_break()
        print(f"[INFO] Break ACK: seq={brk_resp.seq}")

        print("\n=== UPLOAD FINISHED ===")

    def upload_text_file(
        self,
        local_path: str,
        remote_name: str | None = None,
        auto_init: bool = True,
        show_progress: bool = True,
    ) -> None:
        """Read a local file and upload it to the HP50g."""
        path = Path(local_path)

        if not path.exists():
            raise KermitProtocolError(f"Local file does not exist: {path}")

        if not path.is_file():
            raise KermitProtocolError(f"Local path is not a file: {path}")

        path = path.resolve()
        with open(path, "rb") as f:
            raw_content = f.read()

        # 4. Header Injector: Wrap the file data in HP50g "Magic String" tags
        # T(1) defines a String object. A(R) defines the character set.
        hp_header = b"%%HP: T(1)A(R)F(.);\r\n\""
        hp_footer = b"\"\r\n"
        payload = hp_header + raw_content + hp_footer

        if remote_name is None:
            remote_name = path.name

        self.upload_bytes(
            remote_name=remote_name,
            data=payload,
            auto_init=auto_init,
            show_progress=show_progress,
        )

    def receive_file(self, show_progress: bool = True) -> tuple[str, bytes]:
        """
        Act as a passive receiver, listening for inbound Kermit packets.
        
        Returns a tuple of (remote_filename, payload_bytes).
        """
        print("\n=== RECEIVE MODE START ===")
        print("[INFO] Waiting for HP50g to initiate transfer...")

        remote_name: str | None = None
        payload = bytearray()
        got_init = False
        got_file_header = False

        while True:
            packet = self.transport.read_packet()

            debug_log(
                self.debug,
                f"[DEBUG] RX inbound: seq={packet.seq} type={packet.ptype} data={packet.data.hex()}",
            )

            if packet.ptype == PKT_ERROR:
                message = packet.data.decode("ascii", errors="replace")
                raise KermitRemoteError(f"Remote error during receive: {message}")

            if packet.ptype == PKT_SEND_INIT:
                self.negotiated = self.parse_send_init_ack(packet.data)
                self.initialized = True
                got_init = True

                print("\n=== STEP 1: RECEIVE SEND-INIT ===")
                print(f"[INFO] RX Send-Init: seq={packet.seq}")
                print(f"[INFO] Remote params: {self.negotiated}")

                self._send_ack(packet.seq, data=packet.data)
                continue

            if not got_init and packet.ptype != PKT_SEND_INIT:
                raise KermitProtocolError(
                    f"Unexpected first packet from HP50g: seq={packet.seq}, "
                    f"type={packet.ptype}, data={packet.data.hex()}"
                )

            if packet.ptype == PKT_FILE_HEADER:
                try:
                    remote_name = packet.data.decode("ascii")
                except UnicodeDecodeError:
                    remote_name = packet.data.decode("ascii", errors="replace")

                got_file_header = True

                print("\n=== STEP 2: RECEIVE FILE HEADER ===")
                print(f"[INFO] Remote name: {remote_name}")
                self._send_ack(packet.seq, data=packet.data)
                continue

            if packet.ptype == PKT_DATA:
                if not got_file_header:
                    self._send_nak(packet.seq)
                    raise KermitProtocolError("Received DATA before FILE HEADER")

                payload.extend(packet.data)
                self._send_ack(packet.seq)

                if show_progress:
                    print(
                        f"[INFO] Received DATA: seq={packet.seq} "
                        f"chunk_bytes={len(packet.data)} "
                        f"total_bytes={len(payload)}"
                    )
                continue

            if packet.ptype == PKT_EOF:
                if not got_file_header:
                    self._send_nak(packet.seq)
                    raise KermitProtocolError("Received EOF before FILE HEADER")

                print("\n=== STEP 3: RECEIVE EOF ===")
                self._send_ack(packet.seq)
                print(f"[INFO] EOF received for: {remote_name}")
                continue

            if packet.ptype == PKT_BREAK:
                print("\n=== STEP 4: RECEIVE BREAK ===")
                self._send_ack(packet.seq)
                print("[INFO] Break received, transfer complete")
                break

            if packet.ptype == PKT_NAK:
                raise KermitProtocolError("Remote sent NAK while PC was receiving")

            raise KermitProtocolError(
                f"Unexpected inbound packet type during receive: '{packet.ptype}'"
            )

        if remote_name is None:
            raise KermitProtocolError("Receive completed without a file header")

        print("\n=== RECEIVE MODE FINISHED ===")
        print(f"[INFO] Filename     : {remote_name}")
        print(f"[INFO] Total bytes  : {len(payload)}")

        return remote_name, bytes(payload)

    def save_received_file(
        self,
        output_dir: str = ".",
        show_progress: bool = True,
    ) -> Path:
        """Trigger passive receive and write the result to a local directory."""
        remote_name, data = self.receive_file(show_progress=show_progress)

        out_dir = Path(output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)

        out_path = out_dir / remote_name
        out_path.write_bytes(data)

        print(f"[INFO] Saved received file to: {out_path}")
        print(f"[INFO] First 64 bytes (hex): {data[:64].hex()}")

        return out_path
