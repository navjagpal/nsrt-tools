"""Minimal serial port with read timeouts, standard library only.

Windows: Win32 API through ctypes.  Linux / macOS: termios + select.
The NSRT is a USB CDC device, so the baud rate is irrelevant; it is set to 115200 anyway.
"""
import os, sys, time

class SerialPort:
    def __new__(cls, name, timeout=1.5):
        impl = _WinSerial if sys.platform == 'win32' else _PosixSerial
        return impl(name, timeout)


class _PosixSerial:
    def __init__(self, name, timeout=1.5):
        import termios, tty
        self.timeout = timeout
        self.fd = os.open(name, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            tty.setraw(self.fd)
            a = termios.tcgetattr(self.fd)
            a[2] |= termios.CLOCAL | termios.CREAD          # cflag: ignore modem lines, enable receiver
            a[4] = a[5] = termios.B115200
            termios.tcsetattr(self.fd, termios.TCSANOW, a)
            termios.tcflush(self.fd, termios.TCIOFLUSH)
        except Exception:
            os.close(self.fd); raise

    def write(self, data):
        import select
        view = memoryview(bytes(data))
        while view:
            if not select.select([], [self.fd], [], self.timeout)[1]:
                raise TimeoutError('serial write timed out')
            view = view[os.write(self.fd, view):]

    def read(self, count):
        import select
        out, deadline = b'', time.monotonic() + self.timeout
        while len(out) < count:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.fd], [], [], left)[0]:
                raise TimeoutError('meter sent %d of %d bytes' % (len(out), count))
            try:
                out += os.read(self.fd, count - len(out))
            except BlockingIOError:
                pass
        return out

    def flush_input(self):
        import termios
        termios.tcflush(self.fd, termios.TCIFLUSH)

    def close(self):
        os.close(self.fd)


class _WinSerial:
    def __init__(self, name, timeout=1.5):
        import ctypes
        from ctypes import wintypes
        self._ct, self._wt = ctypes, wintypes
        k32 = self.k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        k32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        path = name if name.startswith('\\\\.\\') else '\\\\.\\' + name
        self.h = k32.CreateFileW(path, 0xC0000000, 0, None, 3, 0, None)      # GENERIC_READ|WRITE, OPEN_EXISTING
        if self.h in (None, ctypes.c_void_p(-1).value):
            raise OSError('cannot open %s (error %d); is it in use by another program?' % (name, ctypes.get_last_error()))

        class COMMTIMEOUTS(ctypes.Structure):
            _fields_ = [(n, wintypes.DWORD) for n in ('ReadIntervalTimeout', 'ReadTotalTimeoutMultiplier',
                        'ReadTotalTimeoutConstant', 'WriteTotalTimeoutMultiplier', 'WriteTotalTimeoutConstant')]
        ms = int(timeout * 1000)
        k32.SetCommTimeouts(self.h, ctypes.byref(COMMTIMEOUTS(0, 0, ms, 0, ms)))
        self.flush_input()

    def write(self, data):
        data = bytes(data); n = self._wt.DWORD()
        if not self.k32.WriteFile(self.h, data, len(data), self._ct.byref(n), None) or n.value != len(data):
            raise OSError('serial write failed')

    def read(self, count):
        out = b''
        while len(out) < count:
            buf = self._ct.create_string_buffer(count - len(out)); n = self._wt.DWORD()
            self.k32.ReadFile(self.h, buf, count - len(out), self._ct.byref(n), None)
            if n.value == 0:
                raise TimeoutError('meter sent %d of %d bytes' % (len(out), count))
            out += buf.raw[:n.value]
        return out

    def flush_input(self):
        self.k32.PurgeComm(self.h, 0x0008 | 0x0004)    # PURGE_RXCLEAR | PURGE_TXCLEAR

    def close(self):
        self.k32.CloseHandle(self.h)


def candidate_ports(vid=0x0A59, pid=0x0144):
    """Serial ports that may be the meter, most likely first. Callers should probe each one."""
    if sys.platform == 'win32':
        import winreg
        base = r'SYSTEM\CurrentControlSet\Enum\USB\VID_%04X&PID_%04X&MI_01' % (vid, pid)
        out = []
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as k:
                for i in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, i) + r'\Device Parameters') as d:
                            out.append(winreg.QueryValueEx(d, 'PortName')[0])
                    except OSError:
                        pass
        except OSError:
            pass
        return out
    if sys.platform.startswith('linux'):
        out, rest = [], []
        for name in sorted(os.listdir('/sys/class/tty')) if os.path.isdir('/sys/class/tty') else []:
            if not name.startswith(('ttyACM', 'ttyUSB')):
                continue
            ids = ''
            try:
                usbdir = os.path.realpath('/sys/class/tty/%s/device/..' % name)
                ids = open(usbdir + '/idVendor').read().strip() + ':' + open(usbdir + '/idProduct').read().strip()
            except OSError:
                pass
            (out if ids == '%04x:%04x' % (vid, pid) else rest).append('/dev/' + name)
        return out + [p for p in rest if p.startswith('/dev/ttyACM')]
    import glob                                                     # macOS and other Unixes
    return sorted(glob.glob('/dev/cu.usbmodem*')) + sorted(glob.glob('/dev/ttyACM*'))
