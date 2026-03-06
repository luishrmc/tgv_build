import serial, time

def kermit_checksum(data: bytes) -> int:
    s = sum(data)
    return ((s + ((s & 0xC0) >> 6)) & 0x3F) + 32

def build_packet(seq: int, ptype: bytes, data: bytes = b'') -> bytes:
    seq_char = seq + 32
    body = bytes([seq_char]) + ptype + data
    length_char = len(body) + 32 + 1  # +1 for checksum byte
    header = bytes([length_char])
    checksum = kermit_checksum(header + body)
    return b'\x01' + header + body + bytes([checksum])

def decode_packet(raw: bytes) -> dict:
    if len(raw) < 5 or raw[0] != 0x01:
        return {"error": "invalid packet"}
    length = raw[1] - 32
    seq    = raw[2] - 32
    ptype  = chr(raw[3])
    data   = raw[4:1+length]
    return {"seq": seq, "type": ptype, "data": data}

ser = serial.Serial('/dev/hp50g', baudrate=9600, bytesize=8,
                    parity='N', stopbits=1, timeout=3)
try:
    while True:
        cmd = input("Enter command (S for Init, D for Data, Q to Quit): ").upper()
        
        if cmd == 'Q':
            # Only now do we send the Finish packet to close the server
            packet = build_packet(seq=0, ptype=b'G', data=b'F')
            ser.write(packet)
            break
            
        elif cmd == 'S':
            # Send-Init keeps the server alive and ready for files
            # Data: MaxL, Time, NPAD, PADC, EOL, QCTL, QBIN, CHKT, REPT
            init_data = b'\x5E\x05\x00\x20\x0D\x23' 
            packet = build_packet(seq=0, ptype=b'S', data=init_data)
            ser.write(packet)
            
        # Read response
        time.sleep(0.2)
        raw = ser.read(ser.in_waiting or 64)
        if raw:
            print("Response:", raw.hex())
            print("Decoded:", decode_packet(raw))

finally:
    ser.close()