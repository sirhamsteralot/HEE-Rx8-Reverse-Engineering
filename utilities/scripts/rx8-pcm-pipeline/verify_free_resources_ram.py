#!/usr/bin/env python3
"""Re-verify the free-RAM / free-flash resource figures against raw ROM bytes
and the committed disassemblies (rule-7 checks).

Corrects the static-allocation conclusions of

  * docs/investigations/60E15120_N3J1E/labeling/free_resources_report.md
  * docs/investigations/60E15120_N3J1E/labeling/live_tuning_feasibility_report.md

whose §10 "static-free islands" (0xffff8109-0xffff8547, 0xffff893b-0xffff8d4b,
0xffff87bf-0xffff88ff) are proven here to be live pointer-indexed arrays, and
whose idle-boot write-tracking counted the boot RAM self-test's
content-preserving save/march/restore writes to 0xffff6000-0xffff7fff as
runtime usage.

Writes the evidence log

  docs/investigations/60E15120_N3J1E/reviews/free_resources_ram/static_reverify_log.txt

Usage (from the repo root):

  python utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py           # check only
  python utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py --write   # refresh the log

Pool operands are the absolute pool addresses the disassembler prints for
``mov.l @(0xPOOL,pc),rN`` / ``mov.w @(0xPOOL,pc),rN``; a 16-bit pool holds the
sign-extended low half of a RAM address (0x8108 -> 0xffff8108).
"""

from __future__ import annotations

import hashlib
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STOCK = ROOT / 'submodules' / 'Mazda_RX8_PCM_ReverseEngineering' / 'Stock_ROMs'
ROM_N3J1E = STOCK / '60E15120_N3J1E.bin'
ROM_N3YLEE = STOCK / '60E0E700_N3YLEE.bin'
ROM_N3ZHEC = ROOT / 'binaries' / 'dumps' / '60E0G500_N3ZHEC.bin'
ASM_N3J1E = (ROOT / 'reverse-engineered' / 'disassembly' / '60E15120_N3J1E'
             / 'firmware_disassembly.asm')
ASM_N3ZHEC = (ROOT / 'reverse-engineered' / 'disassembly' / '60E0G500_N3ZHEC'
              / 'firmware_disassembly.asm')
LOG = (ROOT / 'docs' / 'investigations' / '60E15120_N3J1E' / 'reviews'
       / 'free_resources_ram' / 'static_reverify_log.txt')

SHA_N3J1E = 'a7cd953c2a87af12ee2814a95c958dc23959d352ef9c5e7f82b8ab8952f264f1'
SHA_N3YLEE = 'bba52346a076c35ded281c14b7ff81fcfa6c6e8119b6ec544048e269b0c53dc0'
SHA_N3ZHEC = 'a33f79a4f1c47007fd95a667ef8a8e14740eb8522c0b26a4fc1022db7fd85db2'

RAM_LO, RAM_HI = 0xFFFF6000, 0xFFFFE000
POOL_LO, POOL_HI = 0xFFFF7690, 0xFFFF7FFF          # claimed-free 2,416 B pool
ERRNO = 0xFFFF768C                                  # dual-purpose cell
ISLAND_A = (0xFFFF8109, 0xFFFF8547)                 # old §10 "static-free" run 1
ISLAND_B = (0xFFFF893B, 0xFFFF8D4B)                 # old §10 "static-free" run 2
ISLAND_C = (0xFFFF87BF, 0xFFFF88FF)                 # old §10 "static-free" run 3
BASE_A = 0xFFFF8108                                 # actual island-A array base
BASE_B = 0xFFFF8908                                 # actual island-B array base

# (kind, address, expected, description); kinds: w16/w32 raw ROM words, sha256
CHECKS: list[tuple[str, object, object, str]] = [
    # --- ROM identity ------------------------------------------------------
    ('sha', ROM_N3J1E, SHA_N3J1E, 'reference ROM 60E15120_N3J1E sha256'),
    ('sha', ROM_N3YLEE, SHA_N3YLEE, 'corpus ROM 60E0E700_N3YLEE sha256 (external note ROM)'),
    ('sha', ROM_N3ZHEC, SHA_N3ZHEC, 'donor dump 60E0G500_N3ZHEC sha256'),

    # --- island A: live 8-byte-stride cell array, base 0xffff8108 ----------
    ('w32', 0x27154, 0xFFFF8108, 'island A clear 0x27034 pool 0x27154 = array base 0xffff8108'),
    ('w32', 0x27158, 0xFFFF8548, 'island A clear 0x27038 pool 0x27158 = second array base 0xffff8548'),
    ('w16', 0x27144, 0x0220, 'island A clear 0x27068 mov.w pool 0x27144 = bank stride 0x220'),
    ('w16', 0x27146, 0x0088, 'island A clear 0x2706c mov.w pool 0x27146 = second-array bank stride 0x88'),
    ('w16', 0x27060, 0xE244, 'island A clear 0x27060 mov #0x44,r2 (68 cells per bank)'),
    ('w16', 0x27066, 0x7D08, 'island A clear 0x27066 add 0x8,r13 (cell stride 8, delay slot)'),
    ('w16', 0x2706A, 0xE002, 'island A clear 0x2706a mov #0x2,r0 (2 banks)'),
    ('w16', 0x27078, 0x3A2C, 'island A clear 0x27078 add r2,r10 (base += 0x220 per bank, delay slot)'),
    ('w32', 0x282B8, 0xFFFF8108, 'island A apply 0x281e0 pool 0x282b8 = array base 0xffff8108'),
    ('w16', 0x281E6, 0x4D08, 'island A apply 0x281e6 shll2 r13 (index*4)'),
    ('w16', 0x281E8, 0x4D00, 'island A apply 0x281e8 shll r13 (index*8 total)'),
    ('w16', 0x281F4, 0x3DAC, 'island A apply 0x281f4 add r10,r13 (cell = base + 8*index)'),

    # --- island B: live 21 x 0x34 entry array, base 0xffff8908 ------------
    ('w32', 0x63670, 0xFFFF8908, 'island B init 0x63614 pool 0x63670 = array base 0xffff8908'),
    ('w16', 0x63662, 0x0444, 'island B init 0x63610 mov.w pool 0x63662 = span 0x444 (21*0x34)'),
    ('w16', 0x63646, 0x7434, 'island B init 0x63646 add 0x34,r4 (entry stride 0x34)'),
    ('w16', 0x6364A, 0x3482, 'island B init 0x6364a cmp/hs r8,r4 (loop bound base+0x444)'),
    ('w32', 0x637B0, 0xFFFF8908, 'island B live loop 0x63688 pool 0x637b0 = array base 0xffff8908'),
    ('w16', 0x63686, 0xE115, 'island B live loop 0x63686 mov #0x15,r1 (21 entries)'),
    ('w16', 0x6368A, 0xE534, 'island B live loop 0x6368a mov #0x34,r5 (stride 0x34)'),
    ('w16', 0x636A6, 0x0E57, 'island B live loop 0x636a6 mul.l r5,r14 (index*0x34)'),
    ('w16', 0x636AA, 0x326C, 'island B live loop 0x636aa add r6,r2 (entry = base + index*0x34)'),
    ('w32', 0x637A4, 0xFFFF8D4C, 'island B live loop 0x63684 pool 0x637a4 = bound cell 0xffff8d4c'),

    # --- boot RAM self-test (write-tracker false positive) -----------------
    ('w32', 0xD730, 0xFFFF768C, 'self-test table 0xd730 = 0xffff768c (errno/SP cell entry)'),
    ('w32', 0xD734, 0xFFFF6000, 'self-test table 0xd734 = save/march region start 0xffff6000'),
    ('w32', 0xD738, 0xFFFF7FFF, 'self-test table 0xd738 = save/march region end 0xffff7fff'),
    ('w32', 0xD73C, 0xFFFF8000, 'self-test table 0xd73c = keep-alive start 0xffff8000'),
    ('w32', 0xD740, 0xFFFF92FF, 'self-test table 0xd740 = keep-alive end 0xffff92ff'),
    ('w32', 0xD744, 0xFFFF9300, 'self-test table 0xd744 = volatile start 0xffff9300'),
    ('w32', 0xD748, 0xFFFFDFFB, 'self-test table 0xd748 = volatile end 0xffffdffb'),
    ('w32', 0xD61C, 0x0000D744, 'self-test 0xd526 pool 0xd61c -> table 0xd744 (volatile start)'),
    ('w32', 0xD620, 0x0000D748, 'self-test 0xd51c pool 0xd620 -> table 0xd748 (volatile end)'),
    ('w32', 0xD62C, 0x0000D734, 'self-test 0xd550 pool 0xd62c -> table 0xd734 (save src start)'),
    ('w32', 0xD630, 0x0000D738, 'self-test 0xd552 pool 0xd630 -> table 0xd738 (save src end)'),
    ('w32', 0xD69C, 0xA55A5AA5, 'march helper 0xd648 pool 0xd69c = 0xa55a5aa5'),
    ('w32', 0xD6A0, 0x5AA5A55A, 'march helper 0xd64c pool 0xd6a0 = 0x5aa5a55a'),
    ('w16', 0xD52A, 0xB08D, 'self-test 0xd52a bsr 0xd648 (march #1 on volatile region)'),
    ('w16', 0xD56A, 0xB06D, 'self-test 0xd56a bsr 0xd648 (march #2 on 0xffff6000-0xffff7fff)'),
    ('w16', 0xD55A, 0x6246, 'self-test save loop 0xd55a mov.l @r4+,r2 (copy 0xffff6000.. -> 0xffff9300..)'),
    ('w16', 0xD586, 0x2422, 'self-test restore loop 0xd586 mov.l r2,@r4 (copy back)'),
    ('w16', 0xD60E, 0xECB0, 'DMAC helper 0xd5ac mov.w pool 0xd60e = 0xffecb0 (DMAC0 base, sign-extended)'),
    ('w16', 0xD5FE, 0x8DFC, 'DMAC helper 0xd5fe bt/s 0xd5fa (TE poll loop)'),

    # --- errno cell 0xffff768c: write sites and values ----------------------
    ('w32', 0x4094, 0xFFFF768C, 'divide exit 0x4086 pool 0x4094 = errno cell address'),
    ('w32', 0x4098, 0x0000044E, 'divide exit 0x4088 pool 0x4098 = value 0x44e written at 0x408c'),
    ('w32', 0x413C, 0xFFFF768C, 'divide exit 0x412e pool 0x413c = errno cell address'),
    ('w32', 0x4140, 0x0000044E, 'divide exit 0x4130 pool 0x4140 = value 0x44e written at 0x4134'),
    ('w32', 0x4204, 0xFFFF768C, 'divide exit 0x41f6 pool 0x4204 = errno cell address'),
    ('w32', 0x4208, 0x0000044E, 'divide exit 0x41f8 pool 0x4208 = value 0x44e written at 0x41fc'),
    ('w32', 0x473C, 0xFFFF768C, 'float helper 0x470e/0x4716 pool 0x473c = errno cell address'),
    ('w16', 0x4726, 0x044C, 'float helper 0x4714 mov.w pool 0x4726 = value 0x44c written at 0x4718'),
    ('w16', 0x408C, 0x2122, 'divide exit 0x408c mov.l r2,@r1 (store to errno cell)'),
    ('w16', 0x4718, 0x2122, 'float helper 0x4718 mov.l r2,@r1 (store 0x44c to errno cell)'),

    # --- errno cell dual purpose: app-entry SP ------------------------------
    ('w32', 0xD2C8, 0x0000D730, 'app entry 0xd20c pool 0xd2c8 -> table 0xd730'),
    ('w16', 0xD212, 0x6412, 'app entry 0xd212 mov.l @r1,r4 (r4 = u32@0xd730 = 0xffff768c)'),
    ('w16', 0x4C7C, 0x6F43, 'SP helper 0x4c7c mov r4,r15 (installs SP = 0xffff768c)'),
    ('w32', 0xD2C0, 0x0007FC50, 'app entry 0xd204 pool 0xd2c0 = VBR 0x7fc50'),
    ('w32', 0xD2D0, 0x00009E68, 'app entry 0xd20e pool 0xd2d0 = init chain 0x9e68'),

    # --- RTOS task contexts (8 B each, not a 644 B TCB block) ---------------
    ('w32', 0x37B0, 0x00004990, 'os_switch_to_task 0x3760 pool 0x37b0 = task table 0x4990'),
    ('w16', 0x3768, 0x4D08, 'os_switch_to_task 0x3768 shll2 r13 (record stride 16, part 1)'),
    ('w16', 0x376A, 0x4D08, 'os_switch_to_task 0x376a shll2 r13 (record stride 16, part 2)'),
    ('w16', 0x376E, 0x5ED1, 'os_switch_to_task 0x376e mov.l @(0x4,r13),r14 (context ptr from record+4)'),
    ('w16', 0x3792, 0x1E31, 'os_switch_to_task 0x3792 mov.l r3,@(0x4,r14) (saved SP at context+4)'),
    ('w16', 0x3EFE, 0x7D10, 'os init 0x3efe add 0x10,r13 (record stride 16, delay slot)'),
    ('w16', 0x3EEC, 0x8042, 'os init 0x3eec mov.b r0,@(0x2,r4) (context+2 = 0xff init)'),
    ('w32', 0x3F78, 0x0000493C, 'os init 0x3ed6 pool 0x3f78 -> task-count word 0x493c'),
    ('w16', 0x493C, 0x0013, 'task-count word ROM 0x493c = 0x13 (19 tasks)'),
    ('w32', 0x4994, 0xFFFF7408, 'task record 0 rec+4 = context pointer 0xffff7408'),

    # --- data-dependent indexed site below the pool -------------------------
    ('w32', 0x3574, 0xFFFF762C, 'indexed site 0x34b0 pool 0x3574 = table base 0xffff762c'),
    ('w16', 0x34AE, 0x640E, 'indexed site 0x34ae exts.b r0,r4 (signed byte index)'),
    ('w16', 0x34B2, 0x4400, 'indexed site 0x34b2 shll r4 (index*2)'),
    ('w16', 0x34B4, 0x343C, 'indexed site 0x34b4 add r3,r4 (EA = 0xffff762c + 2*int8)'),
]

LINE_RE = re.compile(r'^([0-9a-f]{8})\s+([0-9a-f]{4})\s+(.*)$')
MOVL_RE = re.compile(r'mov\.l @\(0x([0-9a-f]+),pc\),r(\d+)')
MOVW_RE = re.compile(r'mov\.w @\(0x([0-9a-f]+),pc\),r(\d+)')


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from('>H', b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from('>I', b, o)[0]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ram_literal_refs(asm: Path, rom: bytes):
    """Resolve every mov.l/mov.w pc-literal in a committed disassembly to the
    RAM cell it loads; returns {cell: [(instr_addr, form), ...]}."""
    refs: dict[int, list[tuple[int, str]]] = {}
    for line in asm.read_text(errors='replace').splitlines():
        m = LINE_RE.match(line)
        if not m:
            continue
        addr = int(m.group(1), 16)
        mn = m.group(3)
        mm = MOVL_RE.search(mn) or MOVW_RE.search(mn)
        if not mm:
            continue
        lit = int(mm.group(1), 16)
        if lit + 4 > len(rom):
            continue
        if 'mov.w' in mn:
            v = u16(rom, lit)
            if v >= 0x8000:
                v |= 0xFFFF0000
        else:
            v = u32(rom, lit)
        if RAM_LO <= v < RAM_HI:
            refs.setdefault(v, []).append((addr, 'mov.w' if 'mov.w' in mn else 'mov.l'))
    return refs


def corpus_u32_census(rom: bytes):
    """4-aligned big-endian u32 literal census (Method B of the resource report)."""
    in_pool, errno, bases = [], [], {}
    for o in range(0, len(rom) - 4, 4):
        v = u32(rom, o)
        if POOL_LO <= v <= POOL_HI:
            in_pool.append((o, v))
        if v == ERRNO:
            errno.append(o)
        for name, val in (('810c', 0xFFFF810C), ('8130', 0xFFFF8130),
                          ('8962', 0xFFFF8962), ('8108', BASE_A), ('8908', BASE_B)):
            if v == val:
                bases.setdefault(name, []).append(o)
    return in_pool, errno, bases


def render() -> tuple[str, int]:
    """Run every check; returns (log text, failure count)."""
    lines: list[str] = []
    fails = 0
    rom_n3j1e = ROM_N3J1E.read_bytes()

    def emit(s: str = ''):
        lines.append(s)

    def check(kind, addr, expected, desc):
        nonlocal fails
        if kind == 'sha':
            got = sha256(Path(addr))
            ok = got == expected
            emit(f"{'PASS' if ok else 'FAIL'} {desc}: {got[:12]}… (want {str(expected)[:12]}…)")
        else:
            got = u16(rom_n3j1e, addr) if kind == 'w16' else u32(rom_n3j1e, addr)
            ok = got == expected
            width = 4 if kind == 'w16' else 8
            emit(f"{'PASS' if ok else 'FAIL'} {desc} @0x{addr:05x} "
                 f"(want 0x{expected:0{width}x}, got 0x{got:0{width}x})")
        if not ok:
            fails += 1

    emit('# free-resources RAM static re-verification log')
    emit('# produced by utilities/scripts/rx8-pcm-pipeline/verify_free_resources_ram.py')
    emit('# reference ROM 60E15120_N3J1E + corpus literal census + committed disassemblies')
    emit('')
    emit('## raw ROM word checks (N3J1E)')
    for kind, addr, expected, desc in CHECKS:
        check(kind, addr, expected, desc)

    emit('')
    emit('## corpus u32-literal census (4-aligned BE, Method B)')
    roms = sorted(STOCK.glob('*.bin')) + [ROM_N3ZHEC]
    for p in roms:
        rom = p.read_bytes()
        in_pool, errno, bases = corpus_u32_census(rom)
        pool_desc = ', '.join(f'0x{v:08x}@0x{o:05x}' for o, v in in_pool) or 'none'
        ok = len(in_pool) == 2 and all(v == 0xFFFF7FFF for _, v in in_pool)
        emit(f"{'PASS' if ok else 'FAIL'} {p.name}: u32 literals in pool "
             f"0xffff7690..0xffff7fff = {len(in_pool)} ({pool_desc}) (want 2, both 0xffff7fff)")
        if not ok:
            fails += 1
        emit(f"     errno 0xffff768c literal offsets: "
             f"{[hex(o) for o in errno] or 'none'}; island bases: "
             f"{ {k: [hex(o) for o in v] for k, v in bases.items()} or 'none'}")

    emit('')
    emit('## disassembly-level RAM literal references (mov.l + mov.w resolved)')
    for name, asm, romp in (('N3J1E', ASM_N3J1E, ROM_N3J1E), ('N3ZHEC', ASM_N3ZHEC, ROM_N3ZHEC)):
        rom = romp.read_bytes()
        refs = ram_literal_refs(asm, rom)
        emit(f'-- {name}: {len(refs)} distinct RAM cells referenced via pc-literals')
        for label, lo, hi in (('errno cell', ERRNO, ERRNO),
                              ('pool 0xffff7690..0xffff7fff', POOL_LO, POOL_HI),
                              ('island A 0xffff8109..0xffff8547', *ISLAND_A),
                              ('island B 0xffff893b..0xffff8d4b', *ISLAND_B),
                              ('island C 0xffff87bf..0xffff88ff', *ISLAND_C),
                              ('island A base 0xffff8108', BASE_A, BASE_A),
                              ('island B base 0xffff8908', BASE_B, BASE_B)):
            hits = {a: lst for a, lst in refs.items() if lo <= a <= hi}
            if hits:
                detail = '; '.join(
                    f'0x{a:08x} ({len(lst)} refs: '
                    + ', '.join(f'0x{ia:05x}{f[0]}' for ia, f in lst[:4]) + '…)'
                    for a, lst in sorted(hits.items()))
                emit(f'     {label}: {len(hits)} cells: {detail}')
            else:
                emit(f'     {label}: 0 cells')
        # expected pattern assertions
        pool_hits = {a: l for a, l in refs.items() if POOL_LO <= a <= POOL_HI}
        ok = set(pool_hits) == {0xFFFF7FFF}
        emit(f"{'PASS' if ok else 'FAIL'} {name}: pool cells referenced = "
             f"{sorted(hex(a) for a in pool_hits)} (want only ['0xffff7fff'])")
        if not ok:
            fails += 1
        if name == 'N3J1E':
            ok = not any(ISLAND_A[0] <= a <= ISLAND_A[1] for a in refs) and \
                 not any(ISLAND_B[0] <= a <= ISLAND_B[1] for a in refs)
            emit(f"{'PASS' if ok else 'FAIL'} N3J1E: islands A/B have 0 direct literal cells "
                 f"(arrays are base+indexed; bases 0xffff8108/0xffff8908 sit outside)")
            if not ok:
                fails += 1
            errno_sites = sorted(ia for ia, _ in refs.get(ERRNO, []))
            ok = errno_sites == [0x4086, 0x412E, 0x41F6, 0x470E, 0x4716]
            emit(f"{'PASS' if ok else 'FAIL'} N3J1E: errno cell literal-load sites = "
                 f"{[hex(a) for a in errno_sites]} (want 0x4086/0x412e/0x41f6/0x470e/0x4716)")
            if not ok:
                fails += 1
        else:
            isl_a = sorted(a for a in refs if ISLAND_A[0] <= a <= ISLAND_A[1])
            isl_c = sorted(a for a in refs if ISLAND_C[0] <= a <= ISLAND_C[1])
            ok = len(isl_a) == 6 and len(isl_c) == 11
            emit(f"{'PASS' if ok else 'FAIL'} N3ZHEC: island A direct cells = "
                 f"{[hex(a) for a in isl_a]} (want 6), island C = {len(isl_c)} cells "
                 f"(want 11, 0xffff87c0..0xffff87e2)")
            if not ok:
                fails += 1

    emit('')
    emit(f'## result: {"ALL PASS" if fails == 0 else f"{fails} FAILURES"}')
    return '\n'.join(lines) + '\n', fails


def main() -> int:
    text, fails = render()
    print(text)
    if '--write' in sys.argv:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        LOG.write_text(text)
        print(f'wrote {LOG}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
