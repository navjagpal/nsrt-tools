# nsrt-tools

Live readings and settings for the **Convergence Instruments NSRT_mk4** sound level meter, from **Chrome** or the **command line**, on any platform — without the vendor's Windows-only Instrument Manager.

> Unofficial. Not affiliated with or endorsed by Convergence Instruments. Use at your own risk.

## Why

I wanted to see my meter's readings from a Chromebook: plug it in, watch the sound level, switch the weighting — locally, over USB. The vendor's software, Instrument Manager, only runs on Windows, so I wrote these tools to do that from any computer with Chrome, or from the command line on Windows, Linux and macOS.

## What's here

- **Web app** ([`docs/index.html`](docs/index.html)) — **Connect meter** over Web Serial: a live level 8 times a second, a 1- or 5-minute chart, Leq, max and min, and a weighting switch (A/C/Z). Bilingual (English and French).
- **Command line** ([`nsrt_tools/`](nsrt_tools/)) — the `nsrt` command, for Windows, Linux and macOS.

Both use the serial protocol that Convergence Instruments publishes in `NSRT_mk4_Dev_Com_Protocol.pdf` (shipped with Instrument Manager). See [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Web app

Open **https://navjagpal.github.io/nsrt-tools/** in Chrome or Edge, or open `docs/index.html` from a local copy. Plug in the meter, click **Connect meter**, and pick it from the list Chrome shows.

The page is a single file: no server, no dependencies, no network requests. Nothing you measure is stored or sent anywhere. It's in **English and French** (Canadian), following your browser's language, with a switch in the top corner.

**Browser support:** Web Serial is Chromium-only (Chrome, Edge) and needs a desktop or ChromeOS. On Windows, close Instrument Manager first, since only one program can use the meter's serial port at a time.

## Command line

Python 3.10+, standard library only. Install from a clone of this repo:

```
pip install .
```

```
nsrt info                 # model, serial, firmware, weighting, sample rate, temperature, clock
nsrt level                # one reading
nsrt watch --csv live.csv # live 1 s Leq until Ctrl-C
nsrt set-weighting A --yes # saved in the meter
nsrt sync-clock --yes      # set the meter clock from this computer
```

Without installing, `python -m nsrt_tools.cli_live` does the same. Writes (`set-weighting`, `sync-clock`) refuse to run without `--yes`. `nsrt` finds the meter's serial port automatically (`COMx`, `/dev/ttyACMx` or `/dev/cu.usbmodem…`); pass `--port` to override.

On **Linux**, give your user access to the serial port once, then log out and back in:

```
sudo usermod -aG dialout $USER
```

## Tested on

- **Meter:** NSRT_mk4_Audio, firmware 2.0 (`NSRTW_mk4_AudioClass_V200`), 48 kHz.
- **Windows 11:** command line and Chrome 158, with the real meter.
- **Linux** (Ubuntu under WSL2), with the real meter.
- **macOS:** automated tests only; not yet tried with a real meter. Reports welcome.

**Firmware matters.** The serial protocol is documented by Convergence Instruments for the NSRT_mk4_Dev and Spark models. The NSRTW_mk4 answered it on firmware 2.0, the most recent release, and probably doesn't on earlier firmware. If `nsrt info` or **Connect meter** gets no answer, check the firmware version in Instrument Manager.

## Tests

The tests use a simulated meter, with no data from a real one. They run on Linux, macOS and Windows on every push.

```
python -m unittest discover -s tests -t .
```

## Related projects

- [brandonweeks/nsrt](https://github.com/brandonweeks/nsrt): Rust driver for the NSRT_mk4's serial protocol.
- [xanderhendriks/nsrt-mk3-dev](https://github.com/xanderhendriks/nsrt-mk3-dev): Python driver for the NSRT_mk3_Dev.
- The vendor's protocol document, `NSRT_mk4_Dev_Com_Protocol.pdf`, ships with Instrument Manager.

## License

[MIT](LICENSE). "NSRT" and "Convergence Instruments" are trademarks of their owner and are used here only to identify compatible hardware.
