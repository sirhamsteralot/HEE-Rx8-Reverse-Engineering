# Limiter request-side tables & constants — ROM 60E15120_N3J1E

All dumps read directly from `submodules/Mazda_RX8_PCM_ReverseEngineering/Stock_ROMs/60E15120_N3J1E.bin` (read-only).
Descriptor layouts per the repo's lookup family (0x2068 lookup_2d_descriptor_scaled,
0x20dc lookup_3d_descriptor_scaled decompiles):
- 2D descriptor (20 B): `u8 count, u8 type, u16 pad, u32 axis_addr, u32 data_addr, f32 mult, f32 offset`
  (type: 0=f32, 4=u8, 8=u16, 12=s8, 16=s16 cells; scaled = fmac(mult, cell, offset) unless type 0).
- 3D descriptor (28 B): `u8 pad0, u8 x_count, u8 pad2, u8 y_count, u32 x_axis, u32 y_axis, u32 data_addr, u8 type @+16, 3 pad, f32 mult @+20, f32 offset @+24`.

## 3D coolant-margin tables used by 0xe910 (a484/a488)

| descriptor | x_count | y_count | type | x axis | y axis | data | mult | offset |
|---|---|---|---|---|---|---|---|---|
| 0x68fe0 (tbl 3D-2) | 16 | 6 | 4 (u8) | 0x6c5c4 | 0x6c604 | 0x6c61c | 10.0 | 0.0 |
| 0x68ffc (tbl 3D-3) | 16 | 6 | 4 (u8) | 0x6c67c | 0x6c6bc | 0x6c6d4 | 10.0 | 0.0 |

- x axis (both): coolant temp °C: -40,-30,-20,-10,0,10,20,30,40,50,60,70,80,90,100,110
  (x = inferred_coolant_temperature_ffffa98c at 0xe9aa/0xe9be).
- y axis (both): 1.0,2.0,3.0,4.0,5.0,6.0 (y = rx8_decode_u8_affine(1.0,0,DAT_ffffa461),
  gear byte written by 0xe560: current_gear 0xffffbc3d for AT, else 1/2 for MT).
- data 0x6c61c / 0x6c6d4: 96 u8 cells, identical for both tables:
  rows x=-40..-30: cells 5 (×10 = 50 rpm); x=-20 row: 30,30,30,30,5,5 (300 rpm on
  gears 1-4); x=-10..0: 10,10,10,10,10 (100 rpm gears 1-5) etc. — i.e. cold-engine,
  low-gear cells raise the effective margin up to 300 rpm (warm-up rev-limit
  derate). Cell→(x,y) ordering (row-major by x) is `candidate_`; values are raw ROM.

## 2D tables used by 0xe910

| descriptor | count | type | axis | data | mult | offset | used for |
|---|---|---|---|---|---|---|---|
| 0x6a4dc (tbl 2D-145) | 18 | 8 (u16) | 0x74828 | 0x74870 | 0.01 | 0.0 | a470 = f(predicted rpm 0xffffb55c) |
| 0x6a4f0 (tbl 2D-146) | 9 | 8 (u16) | 0x74894 | 0x748b8 | 0.001 | 0.0 | a474 = f(IAT 0xffffaddc) |
| 0x68f34 (tbl 2D-3) | 10 | 4 (u8) | 0x6c2ec | 0x6c314 | 0.005 | 0.0 | a47c = f(rpm 0xffffb548); a450 load compare (+0.015 = ROM 0x6c2d0) |

## 2D/3D tables used by 0xe560 (limit computation)

| descriptor | dims | type | axis/axes | data | mult | offset | produces |
|---|---|---|---|---|---|---|---|
| 0x68f48 | 6 | 4 | 0x6c320 | 0x6c338 | 25.0 | 0.0 | a468 = f(decode_u16_affine(8.0,0,engine_running_timer a424)) -> a458 base |
| 0x68f80 | 16 | 4 | 0x6c3a0 | 0x6c3e0 | 1.0 | 0.0 | a46c neutral (coolant) |
| 0x68fa8 | 3D | 16 @? | x 0x6c454? (see note) | 0x6c494 | — | — | a46c in-gear (coolant x gear) |
| 0x68fc4 | 3D | | | 0x6c54c | | | a480 margin (in gear) -> a45c |

Note: 0x68fa8/0x68fc4 dumped with the 2D stride above show type byte 16 at +1;
read as 3D descriptors (28 B) they are x_count/y_count at +1/+3 — raw bytes at
0x68fa8: `00 09 04 00 00 06 c4 54 ...`; treat exact field split as `candidate_`,
the data pointers 0x6c494/0x6c54c are from the 0xe560 pool words (0xeb70 area
for 0x68fa8; 0xe560 decompile names tbl_00068fa8 / tbl_00068fc4).

## Constants (ROM)

- 0x6c744 = 5500.0, 0x6c748 = 200.0 -> 5300.0 reset (a4ab, rpm soft limit)
- 0x6c74c = 9000.0, 0x6c750 = 200.0 -> 8800.0 reset (a4ac, hard limit)
- 0x6c736 = 275 (0x113), 0x6c738 = 450 (0x1c2): a4a8 countdown compare thresholds in 0xeefa
- 0x6c2d0 = 0.015 (load margin in a450), 0x6c2d8 = 3000.0, 0x6c2e0 = 200.0 -> 2800.0 (a49f/a4a0)
- 0x6c29a/0x6c29c/0x6c29e/0x6c2a0 = 0x0000 (ROM-verified; a48e select words in 0xe910/0xe560);
  0x6c296 = 0x0058 (88) written to a48c by 0xe560 when a4a1 && !neutral; 0x6c298 = 0x005e (94) compare vs a496
- 0x6c294 = 0x00 (byte read in 0xe910 @0xec0e/0xecca)
- 0xfa90 = 0.25 (divisor in 0xf960: pulse value = int(fr4 / 0.25))
- 0x747dc = 0.5 (a49e margin), 0x6db44 = 120.0, 0x6db48 = 5.0 (vss compare in 0xe560)

## Per-phase channel tables used by 0xf960

- 0x4e27c: u16 bitmask per phase param: 0x0001, 0x0002, 0x0004, 0x0008, 0x0010, ...
  (index = 2*param at 0xf994: `mov.w @(0x4e27c + 2*param)`).
- 0x4e2c8: channel-id bytes, 3 per phase (stride 3*param): 00 01 02 | 03 04 05 |
  01 00 00 | 01 00 00 | 00 01 00 | 02 00 04 | 00 08 00 | 10 00 20 | 00 40 00 |
  80 01 00 | 02 00 04 | ... (raw dump 0x4e2c8..0x4e2f8).
- 0x4e2ce: enable bytes, 3 per phase (stride 3*param): 00 01 00 02 00 04 ...
  (byte == 1 -> call 0x8b4c for that channel, 0xf9b6-0xf9c2).
