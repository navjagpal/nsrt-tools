"""Platform layer: the POSIX serial port against a pseudo-terminal."""
import os, struct, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


@unittest.skipIf(sys.platform == 'win32', 'POSIX serial only')
class PosixSerial(unittest.TestCase):
    def test_protocol_over_a_pty(self):
        import pty
        from nsrt_tools.live import open_meter
        master, slave = pty.openpty()
        name = os.ttyname(slave)
        stop = threading.Event()

        def meter():                                   # answer Read_Model and Read_Level on the other end
            buf = b''
            while not stop.is_set():
                try:
                    buf += os.read(master, 64)
                except OSError:
                    return
                while len(buf) >= 12:
                    cmd = struct.unpack('<I', buf[:4])[0]; buf = buf[12:]
                    os.write(master, b'NSRT_mk4_Audio'.ljust(32, b'\0') if cmd == 0x80000031 else struct.pack('<f', 39.25))
        t = threading.Thread(target=meter, daemon=True); t.start()
        try:
            m = open_meter(name)
            self.assertEqual(m.model(), 'NSRT_mk4_Audio')
            self.assertAlmostEqual(m.level(), 39.25, places=5)
            m.close()
        finally:
            stop.set(); os.close(slave)

    def test_read_timeout(self):
        import pty
        from nsrt_tools.serialport import SerialPort
        master, slave = pty.openpty()
        p = SerialPort(os.ttyname(slave), timeout=0.2)
        try:
            with self.assertRaises(TimeoutError):
                p.read(4)
        finally:
            p.close(); os.close(slave); os.close(master)


if __name__ == '__main__':
    unittest.main()
