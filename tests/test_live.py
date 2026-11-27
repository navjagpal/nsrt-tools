import datetime as dt, os, struct, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from nsrt_tools.live import NSRT, leq_of


class FakeSerialMeter:
    """Answers the published serial protocol like an NSRT_mk4_Audio (Read_LEQ never answers)."""
    def __init__(self):
        self.rx, self.weighting, self.ticks, self.sent = b'', 1, 0, []
        self.answers = {0x80000031: b'NSRT_mk4_Audio'.ljust(32, b'\0'), 0x80000032: b'TESTSERIAL'.ljust(32, b'\0'),
                        0x80000033: b'2.0\0', 0x80000010: struct.pack('<f', 41.5), 0x80000012: struct.pack('<f', 23.4),
                        0x80000021: struct.pack('<H', 48000), 0x80000022: struct.pack('<f', 0.125),
                        0x80000023: struct.pack('<H', 2), 0x80000024: struct.pack('<H', 0xF)}

    def write(self, data):
        cmd, addr, count = struct.unpack('<III', data[:12]); payload = data[12:]; self.sent.append(cmd)
        if cmd == 0x80000020: self.rx += bytes([self.weighting])
        elif cmd == 0x80000052: self.rx += struct.pack('<Q', self.ticks)
        elif cmd == 0x80000011: pass                                   # not answered on this model
        elif cmd & 0x80000000: self.rx += self.answers[cmd][:count]
        else:
            assert len(payload) == count
            if cmd == 0x20: self.weighting = payload[0]
            if cmd == 0x52: self.ticks = struct.unpack('<Q', payload)[0]
            self.rx += b'\x06'

    def read(self, n):
        if len(self.rx) < n:
            raise TimeoutError('meter sent %d of %d bytes' % (len(self.rx), n))
        out, self.rx = self.rx[:n], self.rx[n:]; return out

    def close(self): pass


class Live(unittest.TestCase):
    def setUp(self):
        self.port = FakeSerialMeter(); self.m = NSRT(self.port)

    def test_reads(self):
        m = self.m
        self.assertEqual((m.model(), m.serial(), m.firmware(), m.weighting()), ('NSRT_mk4_Audio', 'TESTSERIAL', '2.0', 'A'))
        self.assertAlmostEqual(m.level(), 41.5, places=5); self.assertAlmostEqual(m.temp_c(), 23.4, places=5)
        self.assertEqual((m.fs_hz(), m.tint_s(), m.manifest()), (48000, 0.25, ['Lmax', 'LEQ', 'Lmin', 'Lpeak']))

    def test_packet_format(self):
        self.m.model()
        self.assertEqual(self.port.sent, [0x80000031])

    def test_set_weighting_writes_and_acks(self):
        self.m.set_weighting('c')
        self.assertEqual(self.m.weighting(), 'C')

    def test_sync_clock_uses_1904_ticks(self):
        now = dt.datetime(2026, 11, 27, 12, 0, tzinfo=dt.timezone.utc)
        self.m.sync_clock(now.timestamp())
        self.assertEqual(self.m.utc(), now)

    def test_leq_is_an_energy_average(self):
        self.assertAlmostEqual(leq_of([40, 40, 40]), 40)
        self.assertAlmostEqual(leq_of([30, 50]), 47.0, places=1)     # the loud half dominates

    def test_read_leq_times_out_on_this_model(self):
        with self.assertRaises(TimeoutError):
            self.m._f32(0x80000011)


if __name__ == '__main__':
    unittest.main()
