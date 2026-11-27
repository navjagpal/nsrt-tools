"""Live readings and settings over the meter's serial port (the vendor's published "Com Protocol V2").

12-byte little-endian command packet: cmd u32 (bit 31 = read), address u32, count u32.
Reads answer with `count` bytes; writes send data after the packet and answer 0x06.
Read_LEQ (0x80000011) is not answered by the NSRT_mk4_Audio, so leq_of() computes Leq on the host.
"""
import datetime as dt, math, struct, time
from .serialport import SerialPort, candidate_ports

ACK = 0x06
WEIGHTINGS = {0: 'C', 1: 'A', 2: 'Z'}
EPOCH_1904 = dt.datetime(1904, 1, 1, tzinfo=dt.timezone.utc)
SECONDS_1904_TO_1970 = 2082844800


class NSRT:
    """Talks the serial protocol over any object with write(bytes), read(n) and close()."""
    def __init__(self, port):
        self.p = port

    def _cmd(self, cmd, count, data=b''):
        self.p.write(struct.pack('<III', cmd, 0, count) + data)

    def _read(self, cmd, count):
        self._cmd(cmd, count); return self.p.read(count)

    def _write(self, cmd, data):
        self._cmd(cmd, len(data), data)
        a = self.p.read(1)
        if a[0] != ACK:
            raise IOError('no ack (got %r)' % a)

    def _str(self, cmd): return self._read(cmd, 32).split(b'\0')[0].decode('ascii', 'replace')
    def _f32(self, cmd): return struct.unpack('<f', self._read(cmd, 4))[0]
    def _u16(self, cmd): return struct.unpack('<H', self._read(cmd, 2))[0]

    def model(self):     return self._str(0x80000031)
    def serial(self):    return self._str(0x80000032)
    def firmware(self):  return self._read(0x80000033, 4).split(b'\0')[0].decode('ascii', 'replace')
    def level(self):     return self._f32(0x80000010)     # running level (time constant Tau), dB
    def temp_c(self):    return self._f32(0x80000012)     # inside the meter
    def tau_s(self):     return self._f32(0x80000022)
    def fs_hz(self):     return self._u16(0x80000021)
    def tint_s(self):    return self._u16(0x80000023) * 0.125
    def weighting(self): return WEIGHTINGS.get(self._read(0x80000020, 1)[0], '?')

    def manifest(self):
        m = self._u16(0x80000024)
        return [n for b, n in enumerate(('Lmax', 'LEQ', 'Lmin', 'Lpeak')) if m >> b & 1]

    def utc(self):
        ticks = struct.unpack('<Q', self._read(0x80000052, 8))[0]     # 125 ms ticks since 1904
        return EPOCH_1904 + dt.timedelta(seconds=ticks / 8)

    def set_weighting(self, w):
        code = {v: k for k, v in WEIGHTINGS.items()}[w.upper()]
        self._write(0x00000020, bytes([code]))

    def sync_clock(self, now=None):
        now = time.time() if now is None else now
        self._write(0x00000052, struct.pack('<Q', int((now + SECONDS_1904_TO_1970) * 8)))

    def close(self):
        self.p.close()


def leq_of(levels_db):
    """Energy average of dB values (how Leq is formed from the 8 Hz running level)."""
    return 10 * math.log10(sum(10 ** (x / 10) for x in levels_db) / len(levels_db))


def open_meter(port=None):
    """Open the meter on `port`, or find it: try each candidate port and keep the one that answers as an NSRT."""
    if port:
        return NSRT(SerialPort(port))
    tried, denied = [], []
    for name in candidate_ports():
        try:
            m = NSRT(SerialPort(name, timeout=0.5))
        except PermissionError:
            denied.append(name); continue
        except OSError:
            tried.append(name); continue
        try:
            found = m.model().startswith('NSRT')
        except (OSError, TimeoutError):
            found = False
        m.close()
        if found:
            return NSRT(SerialPort(name))            # reopen with the normal timeout
        tried.append(name)
    if denied:
        raise OSError('permission denied opening %s. On Linux, add yourself to the dialout group '
                      '(sudo usermod -aG dialout $USER), then log out and back in.' % ', '.join(denied))
    raise OSError('no NSRT meter found%s: plug it in, or pass --port' % (' (tried %s)' % ', '.join(tried) if tried else ''))
