# NSRT_mk4 serial protocol notes

How these tools read live levels and settings from the meter.

They use the vendor's published **"Com Protocol V2"**, documented in `NSRT_mk4_Dev_Com_Protocol.pdf`. Instrument Manager installs it under `Documentation/`. It was written for the *Dev* and *Spark* variants, but an NSRT_mk4_Audio on firmware 2.0 answers it too.

**Verified on:** NSRT_mk4_Audio, firmware 2.0, on Windows, Linux and macOS. Other models and firmware may differ — please open an issue with what you find.

## USB layout

VID `0x0A59`, PID `0x0144`, a composite USB device. These tools use only the serial (CDC) interface:

| Interface | Class | Windows driver | Used here |
|---|---|---|---|
| 1–2 | CDC ACM (virtual COM port) | usbser | Yes — live readings and settings |
| 3+ | USB Audio | usbaudio | No (the meter also appears as a calibrated microphone) |

## The protocol

- **Command packet:** 12 bytes, little-endian: `cmd u32` (bit 31 set = read), `address u32`, `count u32`.
- **Replies:** a read returns `count` bytes. A write sends its data after the packet, and the meter answers `0x06`.

| Command | Code | Returns |
|---|---|---|
| Read level (running, Tau) | `0x80000010` | f32, dB |
| Read temperature | `0x80000012` | f32, °C (inside the meter) |
| Read / write weighting | `0x80000020` / `0x20` | u8: 0=C, 1=A, 2=Z |
| Read sample rate | `0x80000021` | u16, Hz |
| Read time constant (Tau) | `0x80000022` | f32, s |
| Read log interval | `0x80000023` | u16, in 125 ms units |
| Read channel manifest | `0x80000024` | u16 bitmask |
| Read model / serial / firmware | `0x80000031` / `32` / `33` | string |
| Read / write clock (UTC) | `0x80000052` / `0x52` | u64, 125 ms ticks since 1904-01-01 |

Notes:
- **Read_LEQ (`0x80000011`) is not answered by the NSRT_mk4_Audio.** The tools compute Leq on the host by energy-averaging the running level sampled at 8 Hz.
- **Writing a setting (for example the weighting) ends a recording that is running.**
- Settings are stored in the meter's flash, so don't toggle them in a loop.

That's all these tools use. The meter's logging functions (stored recordings, start timer) are not covered here.
