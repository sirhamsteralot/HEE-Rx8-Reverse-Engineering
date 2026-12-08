# RAM map — rev-limit / fuel-cut REQUEST side, ROM 60E15120_N3J1E

Strength: "accepted" = in labeling/source_review/accepted_ram_aliases.tsv;
"ref_/decompile" = existing function label or decompiler name; otherwise
candidate_. Writers/readers verified against callgraph.tsv + decompiled
functions + annotated disassembly (disasm_rev_limit.txt, disasm_e910_decision.txt).

| RAM | accepted label | type | writers | readers | strength |
|---|---|---|---|---|---|
| 0xffffb548 | engine_speed_rpm | float | 0xe274 | 0xeefa, 0xe910, 0xe560, 0x18cfe, 0x188a4, 0x18aea, 0xe454, 0xe48e, ... | accepted |
| 0xffffb55c | (predicted rpm) | float | ? | 0xe910 (a49b/a49d), 0xe560 | decompile |
| 0xffffa98c | inferred_coolant_temperature | float | ? | 0xe910 (3D x-axis), 0xe560, 0x188a4 (105.0 cmp), 0xee82 | decompile/accepted for ee82 |
| 0xffffa448 | (limit base) | float | 0xe560 only | 0xe910 (hyst + limit), 0xe560 | candidate_ (new) |
| 0xffffa44c | (limit adder) | float | 0xe560 only | 0xe910 (limit = a44c+a448) | candidate_ (new) |
| 0xffffa464 | fuel_cut_request_a | u8 | 0xe910 only (0xece2-0xed10) | 0xedc4 (0xedcc), mirror->0xffffa4a2 | accepted |
| 0xffffa465 | fuel_cut_request_b | u8 | 0xe910 only (0xecf6-0xed10) | 0xedc4 (0xedd0), mirror->0xffffa4a3 | accepted |
| 0xffffa4a2 | fuel_cut_request_a_prev | u8 | 0xedc4 (0xee3a) | 0xedc4 (0xee0e) | accepted |
| 0xffffa4a3 | fuel_cut_request_b_prev | u8 | 0xedc4 (0xee3c) | 0xedc4 (0xedf0) | accepted |
| 0xffffa444 | fuel_cut_flag_a | u8 | 0xedc4 | 0xe2d4, 0x12938 (spark), 0x1de6c | accepted |
| 0xffffa445 | fuel_cut_flag_b | u8 | 0xedc4 | 0xe2d4, 0x12938, 0x129c0, 0x1de6c | accepted |
| 0xffffa430 | (cut bitmask word) | u16 | 0xe2d4 (0xe438), also 0x1de6c/0x2ca10/0x4737a/0x34a04 call 0xe2d4 | 0xff04 (returns it), 0xf960 | candidate_ name |
| 0xffffa4a4 | rev_limit_state_a | u8 | 0xee64, 0xeefa, 0x1de6c | 0xe2d4 | accepted |
| 0xffffa4a5 | rev_limit_state_b | u8 | 0xee64, 0xeefa, 0x1de6c | 0xe2d4, 0x129c0? | accepted |
| 0xffffa4a6 | coolant_below_18c_flag | u8 | 0xee82 | 0xeefa | accepted |
| 0xffffa4a8 | rev_limit_state_c | u16 | 0xee64 (clear), 0xeefa (sat+1) | 0xeefa (cmp 275/450) | accepted |
| 0xffffa4aa | rev_limit_countdown_active | u8 | 0xee82 | 0xeefa | accepted |
| 0xffffa4ab | (rpm>=5500 flag) | u8 | 0xeefa | 0xeefa | candidate_ |
| 0xffffa4ac | (rpm>=9000 flag) | u8 | 0xeefa | 0xeefa | candidate_ |
| 0xffffa96a | decel_cut_request_a | u8 | 0x188a4 | 0x18cfe | accepted |
| 0xffffa96c | decel_cut_request_b | u8 | 0x18aea | 0x18cfe, 0x18db8 | accepted |
| 0xffffa964 | fuel_cut_allowed | u8 | 0x18cfe | 0xe910 (clears a465), 0xe2d4, 0x1de6c | accepted |
| 0xffffa56c | (cut applied flag) | u8 | 0xf960 via tail 0xfa06 | ? | candidate_ |
| 0xffffa570 | (phase param latch) | u8 | 0xff0a entry, 0xf4d8 | 0xf4d8, 0xfa0e | candidate_ |
| 0xffffa574 | (0/2 flag) | u8 | 0xff0a entry (0xff2c-0xff30) | 0xff0a readers | candidate_ |
| 0xffffa461 | (gear byte) | u8 | 0xe560 | 0xe910 (3D y-axis decode), 0xe560 | candidate_ |
| 0xffffa450/a49a-a4a0/a460/a462/a468/a46c/a470/a474/a478/a47c/a480/a484/a488/a48c/a48e/a490/a492/a494/a496/a498/a499/a463 | (see disasm_e910_decision.txt) | mixed | 0xe910 / 0xe560 | 0xe910 | candidate_ (decompiler names) |
| 0xffffc99c, cc71, cc72, cc73, bc86, bc87, ca45, cdbe, cdbf, cdc0, cdc1, c1d0 | mostly unlabeled (c1d0 = inferred_ PID 0xc124->0x40) | u8 | 0x1de6c, 0x429dc, 0x470d0, 0x470b8, 0x2c654, 0x2cb08, 0x474b2, 0x433c2, 0x434ac, 0x2bdae, 0x4a924, 0x10b38, 0x34ae2, 0x34e68, ... | 0xe2d4 (bitmask OR), 0xe910 (cc71 clears a465), 0x1de6c (-> b0c8/b0c9/b0ca) | candidate_ / inferred_ (c1d0) |
| 0xffffb2cf | dsc_torque_limit_active | u8 | 0x218c4 | 0xe910 (clears a465) | accepted |
| 0xffffa428 | engine_running | u8 | 0x13210 | 0xe910 (a463), 0xff0a | accepted |
| 0xffffaa62 | cranking_active | u8 | 0x1a564 etc. | 0xe910, 0xe560, 0x18aea | accepted |
| 0xffffb53a | (neutral) | u8 | gear logic | 0xe910, 0xe560, 0xeefa, 0x188a4 | decompile |
| 0xffffb534 | automatic_transmission | u8 | | 0xe910 (a48e select), 0xe560 | accepted |
