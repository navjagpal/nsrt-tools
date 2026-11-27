"""nsrt: live readings and settings for the NSRT_mk4 over its serial port.

  nsrt info                         model, serial, firmware, weighting, sample rate, temperature, clock
  nsrt level                        one reading of the running level
  nsrt watch [--every 1] [--csv f]  Leq over each interval until Ctrl-C (computed from 8 Hz readings)
  nsrt set-weighting A|C|Z --yes    saved in the meter; ENDS a running recording
  nsrt sync-clock --yes             set the meter clock from this computer

Options: --port COM3 | /dev/ttyACM0 | /dev/cu.usbmodem...  (default: find the meter)
"""
import argparse, csv, datetime as dt, sys, time
from .live import open_meter, leq_of

def main(argv=None):
    ap = argparse.ArgumentParser(prog='nsrt', description=__doc__.split('\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n', 2)[2])
    ap.add_argument('--port', help='serial port (default: find the meter)')
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('info'); sub.add_parser('level')
    w = sub.add_parser('watch'); w.add_argument('--every', type=float, default=1.0); w.add_argument('--csv')
    sw = sub.add_parser('set-weighting'); sw.add_argument('w', choices=list('ACZacz')); sw.add_argument('--yes', action='store_true')
    sc = sub.add_parser('sync-clock'); sc.add_argument('--yes', action='store_true')
    a = ap.parse_args(argv)
    try:
        m = open_meter(a.port)
    except OSError as e:
        sys.exit(str(e))
    try:
        wt = m.weighting()
        if a.cmd == 'info':
            u = m.utc(); drift = (u - dt.datetime.now(dt.timezone.utc)).total_seconds()
            print('model       %s\nserial      %s\nfirmware    %s' % (m.model(), m.serial(), m.firmware()))
            print('weighting   dB(%s)\nsample rate %d Hz\ntime const  %g s' % (wt, m.fs_hz(), m.tau_s()))
            print('log every   %g s\nlogs        %s' % (m.tint_s(), ', '.join(m.manifest())))
            print('temperature %.1f C (inside the meter)\nlevel now   %.1f dB(%s)' % (m.temp_c(), m.level(), wt))
            print('clock       %s (meter minus computer: %+.1f s)' % (u.astimezone().strftime('%Y-%m-%d %H:%M:%S %Z'), drift))
        elif a.cmd == 'level':
            print('%.1f dB(%s)' % (m.level(), wt))
        elif a.cmd == 'watch':
            out = f = None
            if a.csv:
                f = open(a.csv, 'a', newline=''); out = csv.writer(f)
                if f.tell() == 0:
                    out.writerow(['time', 'leq_db' + wt.lower(), 'max_level_db' + wt.lower(), 'samples'])
            print('time      Leq dB(%s) over %g s   (Ctrl-C to stop)' % (wt, a.every), flush=True)
            nxt = time.monotonic() + a.every; acc = []
            while True:
                acc.append(m.level())
                if time.monotonic() >= nxt:
                    nxt += a.every; t = dt.datetime.now(); q = leq_of(acc)
                    print('%s  %6.1f   %s' % (t.strftime('%H:%M:%S'), q, '#' * max(0, int(q - 20))), flush=True)
                    if out:
                        out.writerow([t.isoformat(timespec='seconds'), '%.2f' % q, '%.2f' % max(acc), len(acc)]); f.flush()
                    acc = []
                time.sleep(0.125)
        elif a.cmd == 'set-weighting':
            if not a.yes:
                sys.exit('refusing to change the meter without --yes (currently dB(%s)); this ends a running recording' % wt)
            m.set_weighting(a.w); time.sleep(1.5); print('weighting now dB(%s)' % m.weighting())
        elif a.cmd == 'sync-clock':
            if not a.yes:
                sys.exit('refusing to set the meter clock without --yes')
            m.sync_clock(); print('clock now %s' % m.utc().astimezone().strftime('%Y-%m-%d %H:%M:%S'))
    except KeyboardInterrupt:
        pass
    finally:
        m.close()

if __name__ == '__main__':
    main()
