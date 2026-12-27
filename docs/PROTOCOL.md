# BLE-9908 Bluetooth protocol

Unofficial notes. Each item says how it is known:

- **Confirmed**: seen on a real BLE-9908.
- **App**: found by analysing the official app for interoperability; not tried on a real meter.
- **Family**: documented for related meters only.

## Connection

| Item | Value | Source |
|---|---|---|
| Advertised name | starts with `BLE-9908` | Confirmed |
| Service | `0000ff01-0000-1000-8000-00805f9b34fb` | Confirmed |
| Characteristic for reading and commands | `0000ff02-0000-1000-8000-00805f9b34fb` | Confirmed |
| Pairing | not needed | Confirmed |

A frame has 29 bytes and the default MTU leaves room for 22. Computers and phones negotiate a larger
MTU by themselves; MicroPython has to ask for it (`gattc_exchange_mtu`).

## Scrambling

Frames read from FF02 are scrambled; commands are not. For the scrambled bytes `s[0..n-1]`, the
plain byte `p[i]` is

```
p[i] = ~((high & 0xAA) | (low & 0x55))
```

| `i` | `high` | `low` |
|---|---|---|
| `0` | `s[0] << 1` | `~s[1]` |
| `1` to `n-3` | `s[i+1] << 1` | `s[i-1] >> 1` |
| `n-2` | `~s[n-1]` | `s[n-3] >> 1` |
| `n-1` | `s[n-1] << 1` | `s[n-2] >> 1` |

## Plain frame

Numbers have 16 bits, high byte first.

| Bytes | Content | Source |
|---|---|---|
| 0 | frame type: 1 reading, 2 calibration, 3 settings | App; readings confirmed |
| 3-4 | pH x 100 | Confirmed |
| 5-6 | EC, unit set by byte 17 | Confirmed in µS/cm |
| 7-8 | TDS, unit set by byte 17 | Confirmed in ppm |
| 13-14 | temperature in °C x 10 | Confirmed |
| 15-16 | battery: percent = value x 0.125 - 275, from 0 to 100 | App |
| 17 | flags, below | |

| Bits of byte 17 | Meaning | Source |
|---|---|---|
| none of `0x01`, `0x02` | EC in µS/cm | Confirmed |
| `0x01` | EC in mS/cm x 100 | App |
| `0x01` and `0x02` | EC in mS/cm x 10 | App |
| `0x04` | TDS in ppt x 10 (otherwise ppm) | App |
| `0x08` | display backlight is on | Confirmed |
| `0x10` | hold | App |
| `0x40` | the official app skips the frame | App |

On the BLE-YC01 the last byte is the XOR of all the others. On the BLE-9908 that check fails, so
the libraries validate the range of the values instead.

Out of the water, EC and TDS are 0 and the pH jumps between unrelated values.

## Commands

Written to FF02 with response, not scrambled. The last byte is the XOR of the others.

| Command | Bytes (hex) | Source |
|---|---|---|
| Backlight off | `01 00 00 01` | Confirmed |
| Backlight on | `01 00 01 00` | Confirmed |
| Hold | `01 01 00` | App |
| Request data | `01 02 00 00 00 03` | App; asks for the settings, not for readings |
| Set clock | `0B 02 YY MM DD hh mm ss XOR` | App; `YY` is the year minus 2000, values in binary |

No command was found that keeps the meter from turning itself off.
