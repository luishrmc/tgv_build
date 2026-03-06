SOH = 0x01
CR = 0x0D

DEFAULT_PORT = "/dev/ttyUSB0"
DEFAULT_BAUDRATE = 9600
DEFAULT_TIMEOUT = 9.0
DEFAULT_RETRIES = 3
DEFAULT_DEBUG = True

PKT_SEND_INIT = "S"
PKT_ACK = "Y"
PKT_NAK = "N"
PKT_FILE_HEADER = "F"
PKT_DATA = "D"
PKT_EOF = "Z"
PKT_BREAK = "B"
PKT_ERROR = "E"
PKT_GENERIC = "G"

# Kermit short packet framing:
# SOH LEN SEQ TYPE DATA... CHECK
#
# The negotiated MAXL is the maximum count of characters from LEN through CHECK.
# Therefore, maximum data size is:
#   MAXL - (SEQ + TYPE + CHECK)
# = MAXL - 3
#
# We keep this explicit to avoid magic numbers.
KERMIT_NON_DATA_OVERHEAD = 3

# Conservative fallback if negotiation is absent
DEFAULT_NEGOTIATED_MAXL = 94