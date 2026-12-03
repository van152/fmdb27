# A2 Match/action candidate disassembly

> Candidates are static evidence-ranked, not proven semantic cores. Function boundaries unavailable in O4 are explicitly bounded decodes.

## 0x204620 score=20
Evidence: [{"kind": "virtual", "type_name": ".?AVLOAN_FOR_ONE_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfbf88", "slot": 1}, {"kind": "virtual", "type_name": ".?AVPLAYER_ATTEND_NEXT_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfde48", "slot": 1}]
Extent: O4 function range
0000000180204620: push     r15
0000000180204622: push     r14
0000000180204624: push     r13
0000000180204626: push     r12
0000000180204628: push     rsi
0000000180204629: push     rdi
000000018020462A: push     rbp
000000018020462B: push     rbx
000000018020462C: sub      rsp, 0x58
0000000180204630: mov      esi, edx
0000000180204632: mov      rax, qword ptr [rip + 0x55a9007]
0000000180204639: xor      rax, rsp
000000018020463C: mov      qword ptr [rsp + 0x50], rax
0000000180204641: cmp      edx, 0x61637470
0000000180204647: jne      0x1802046e9
000000018020464D: mov      rbx, r9
0000000180204650: mov      rdi, r8
0000000180204653: mov      r14, rcx
0000000180204656: mov      rcx, r9
0000000180204659: mov      edx, 0x64627263
000000018020465E: call     0x180a1ce30
0000000180204663: mov      rcx, rax
0000000180204666: call     0x180a130e0
000000018020466B: mov      r15, rax
000000018020466E: mov      rcx, rbx
0000000180204671: mov      edx, 0x4868756d
0000000180204676: xor      r8d, r8d
0000000180204679: call     0x180764900
000000018020467E: mov      r12, rax
0000000180204681: lea      r13, [rsp + 0x38]
0000000180204686: mov      rcx, r13
0000000180204689: call     0x1800c2aa0
000000018020468E: add      r14, 0x10
0000000180204692: mov      rcx, r14
0000000180204695: call     0x1801fbcd0
000000018020469A: mov      ebp, eax
000000018020469C: mov      rcx, qword ptr [rip + 0x560a77d]
00000001802046A3: mov      dword ptr [rsp + 0x28], eax
00000001802046A7: mov      qword ptr [rsp + 0x20], rbx
00000001802046AC: mov      rdx, r15
00000001802046AF: mov      r8, r12
00000001802046B2: mov      r9, r13
00000001802046B5: call     0x181073540
00000001802046BA: mov      rcx, r13
00000001802046BD: mov      edx, ebp
00000001802046BF: call     0x180a1cdc0
00000001802046C4: test     al, al
00000001802046C6: je       0x1802046df
00000001802046C8: lea      rcx, [rsp + 0x38]
00000001802046CD: mov      edx, ebp
00000001802046CF: call     0x180a1ce30
00000001802046D4: mov      rcx, rdi
00000001802046D7: mov      rdx, rax
00000001802046DA: call     0x180a12e80
00000001802046DF: lea      rcx, [rsp + 0x38]
00000001802046E4: call     0x180a1bce0
00000001802046E9: cmp      esi, 0x61637470
00000001802046EF: sete     al
00000001802046F2: mov      rcx, qword ptr [rsp + 0x50]
00000001802046F7: xor      rcx, rsp
00000001802046FA: cmp      rcx, qword ptr [rip + 0x55a8f3f]
0000000180204701: jne      0x180204714
0000000180204703: add      rsp, 0x58
0000000180204707: pop      rbx
0000000180204708: pop      rbp
0000000180204709: pop      rdi
000000018020470A: pop      rsi
000000018020470B: pop      r12

## 0x204720 score=20
Evidence: [{"kind": "virtual", "type_name": ".?AVLOAN_FOR_ONE_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfbf88", "slot": 2}, {"kind": "virtual", "type_name": ".?AVPLAYER_ATTEND_NEXT_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfde48", "slot": 2}]
Extent: O4 function range
0000000180204720: push     r15
0000000180204722: push     r14
0000000180204724: push     rsi
0000000180204725: push     rdi
0000000180204726: push     rbp
0000000180204727: push     rbx
0000000180204728: sub      rsp, 0x28
000000018020472C: mov      rdi, r9
000000018020472F: mov      rbx, r8
0000000180204732: mov      ebp, edx
0000000180204734: mov      rsi, rcx
0000000180204737: mov      rcx, r8
000000018020473A: call     0x180a13100
000000018020473F: mov      r15, rax
0000000180204742: mov      rcx, rax
0000000180204745: mov      edx, 0x4868756d
000000018020474A: xor      r8d, r8d
000000018020474D: call     0x180764900
0000000180204752: test     rax, rax
0000000180204755: je       0x180204796
0000000180204757: mov      r14, rax
000000018020475A: mov      rax, qword ptr [rsi]
000000018020475D: mov      rcx, rsi
0000000180204760: mov      edx, ebp
0000000180204762: mov      r8, r15
0000000180204765: mov      r9, r14
0000000180204768: call     qword ptr [rax + 0x38]
000000018020476B: test     al, al
000000018020476D: je       0x180204796
000000018020476F: call     0x180a53360
0000000180204774: mov      rcx, rax
0000000180204777: mov      rdx, r14
000000018020477A: call     0x180a84fa0
000000018020477F: mov      rax, qword ptr [rsi]
0000000180204782: mov      rcx, rsi
0000000180204785: call     qword ptr [rax + 0x40]
0000000180204788: test     al, al
000000018020478A: je       0x1802047a8
000000018020478C: mov      rcx, r14
000000018020478F: call     0x1810a9400
0000000180204794: jmp      0x1802047a8
0000000180204796: mov      rax, qword ptr [rsi]
0000000180204799: mov      rcx, rsi
000000018020479C: mov      edx, ebp
000000018020479E: mov      r8, r15
00000001802047A1: call     qword ptr [rax + 0x30]
00000001802047A4: test     al, al
00000001802047A6: je       0x1802047b7
00000001802047A8: mov      al, 1
00000001802047AA: add      rsp, 0x28
00000001802047AE: pop      rbx
00000001802047AF: pop      rbp
00000001802047B0: pop      rdi
00000001802047B1: pop      rsi
00000001802047B2: pop      r14
00000001802047B4: pop      r15
00000001802047B6: ret      
00000001802047B7: mov      rcx, rsi
00000001802047BA: mov      edx, ebp
00000001802047BC: mov      r8, rbx
00000001802047BF: mov      r9, rdi
00000001802047C2: add      rsp, 0x28
00000001802047C6: pop      rbx

## 0x116c40 score=13
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_STATS@simatchshared@@", "vftable_rva": "0x4dba578", "slot": 0}, {"kind": "constructor", "type_name": ".?AVMATCH_PLAYER_STATS@simatchshared@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x4DBA578; instruction RVA 0x116C57"}]
Extent: O4 function range
0000000180116C40: push     r15
0000000180116C42: push     r14
0000000180116C44: push     r12
0000000180116C46: push     rsi
0000000180116C47: push     rdi
0000000180116C48: push     rbx
0000000180116C49: sub      rsp, 0x38
0000000180116C4D: movaps   xmmword ptr [rsp + 0x20], xmm6
0000000180116C52: mov      edi, edx
0000000180116C54: mov      rsi, rcx
0000000180116C57: lea      rax, [rip + 0x4ca391a]
0000000180116C5E: mov      qword ptr [rcx], rax
0000000180116C61: mov      rbx, qword ptr [rcx + 0x38]
0000000180116C65: test     rbx, rbx
0000000180116C68: je       0x180116d15
0000000180116C6E: lea      r14, [rsi + 0x38]
0000000180116C72: mov      r15, qword ptr [rsi + 0x40]
0000000180116C76: cmp      rbx, r15
0000000180116C79: je       0x180116cd6
0000000180116C7B: xorps    xmm6, xmm6
0000000180116C7E: jmp      0x180116ca0
0000000180116C80: lea      r12, [rbx + 8]
0000000180116C84: call     0x184940d80
0000000180116C89: movups   xmmword ptr [r12], xmm6
0000000180116C8E: mov      qword ptr [r12 + 0x10], 0
0000000180116C97: add      rbx, 0x20
0000000180116C9B: cmp      rbx, r15
0000000180116C9E: je       0x180116cd3
0000000180116CA0: mov      rcx, qword ptr [rbx + 8]
0000000180116CA4: test     rcx, rcx
0000000180116CA7: je       0x180116c97
0000000180116CA9: mov      rdx, qword ptr [rbx + 0x18]
0000000180116CAD: sub      rdx, rcx
0000000180116CB0: cmp      rdx, 0x1000
0000000180116CB7: jb       0x180116c80
0000000180116CB9: mov      rax, qword ptr [rcx - 8]
0000000180116CBD: add      rcx, -8
0000000180116CC1: sub      rcx, rax
0000000180116CC4: cmp      rcx, 0x20
0000000180116CC8: jae      0x180116d37
0000000180116CCA: add      rdx, 0x27
0000000180116CCE: mov      rcx, rax
0000000180116CD1: jmp      0x180116c80
0000000180116CD3: mov      rbx, qword ptr [r14]
0000000180116CD6: mov      rdx, qword ptr [rsi + 0x48]
0000000180116CDA: sub      rdx, rbx
0000000180116CDD: cmp      rdx, 0x1000
0000000180116CE4: jb       0x180116cfe
0000000180116CE6: mov      rax, qword ptr [rbx - 8]
0000000180116CEA: add      rbx, -8
0000000180116CEE: sub      rbx, rax
0000000180116CF1: cmp      rbx, 0x20
0000000180116CF5: jae      0x180116d37
0000000180116CF7: add      rdx, 0x27
0000000180116CFB: mov      rbx, rax
0000000180116CFE: mov      rcx, rbx
0000000180116D01: call     0x184940d80
0000000180116D06: xorps    xmm0, xmm0
0000000180116D09: movups   xmmword ptr [r14], xmm0
0000000180116D0D: mov      qword ptr [r14 + 0x10], 0
0000000180116D15: test     edi, edi
0000000180116D17: je       0x180116d21
0000000180116D19: mov      rcx, rsi
0000000180116D1C: call     0x180e170a0
0000000180116D21: mov      rax, rsi
0000000180116D24: movaps   xmm6, xmmword ptr [rsp + 0x20]
0000000180116D29: add      rsp, 0x38
0000000180116D2D: pop      rbx

## 0xe16ec0 score=13
Evidence: [{"kind": "virtual", "type_name": ".?AVGAME_MATCH_PLAYER_STATS@@", "vftable_rva": "0x4dba4e8", "slot": 0}, {"kind": "constructor", "type_name": ".?AVMATCH_PLAYER_STATS@simatchshared@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x4DBA578; instruction RVA 0xE16ED7"}]
Extent: O4 function range
0000000180E16EC0: push     r15
0000000180E16EC2: push     r14
0000000180E16EC4: push     r12
0000000180E16EC6: push     rsi
0000000180E16EC7: push     rdi
0000000180E16EC8: push     rbx
0000000180E16EC9: sub      rsp, 0x38
0000000180E16ECD: movaps   xmmword ptr [rsp + 0x20], xmm6
0000000180E16ED2: mov      edi, edx
0000000180E16ED4: mov      rsi, rcx
0000000180E16ED7: lea      rax, [rip + 0x3fa369a]
0000000180E16EDE: mov      qword ptr [rcx], rax
0000000180E16EE1: mov      rbx, qword ptr [rcx + 0x38]
0000000180E16EE5: test     rbx, rbx
0000000180E16EE8: je       0x180e16f95
0000000180E16EEE: lea      r14, [rsi + 0x38]
0000000180E16EF2: mov      r15, qword ptr [rsi + 0x40]
0000000180E16EF6: cmp      rbx, r15
0000000180E16EF9: je       0x180e16f56
0000000180E16EFB: xorps    xmm6, xmm6
0000000180E16EFE: jmp      0x180e16f20
0000000180E16F00: lea      r12, [rbx + 8]
0000000180E16F04: call     0x184940d80
0000000180E16F09: movups   xmmword ptr [r12], xmm6
0000000180E16F0E: mov      qword ptr [r12 + 0x10], 0
0000000180E16F17: add      rbx, 0x20
0000000180E16F1B: cmp      rbx, r15
0000000180E16F1E: je       0x180e16f53
0000000180E16F20: mov      rcx, qword ptr [rbx + 8]
0000000180E16F24: test     rcx, rcx
0000000180E16F27: je       0x180e16f17
0000000180E16F29: mov      rdx, qword ptr [rbx + 0x18]
0000000180E16F2D: sub      rdx, rcx
0000000180E16F30: cmp      rdx, 0x1000
0000000180E16F37: jb       0x180e16f00
0000000180E16F39: mov      rax, qword ptr [rcx - 8]
0000000180E16F3D: add      rcx, -8
0000000180E16F41: sub      rcx, rax
0000000180E16F44: cmp      rcx, 0x20
0000000180E16F48: jae      0x180e16fb7
0000000180E16F4A: add      rdx, 0x27
0000000180E16F4E: mov      rcx, rax
0000000180E16F51: jmp      0x180e16f00
0000000180E16F53: mov      rbx, qword ptr [r14]
0000000180E16F56: mov      rdx, qword ptr [rsi + 0x48]
0000000180E16F5A: sub      rdx, rbx
0000000180E16F5D: cmp      rdx, 0x1000
0000000180E16F64: jb       0x180e16f7e
0000000180E16F66: mov      rax, qword ptr [rbx - 8]
0000000180E16F6A: add      rbx, -8
0000000180E16F6E: sub      rbx, rax
0000000180E16F71: cmp      rbx, 0x20
0000000180E16F75: jae      0x180e16fb7
0000000180E16F77: add      rdx, 0x27
0000000180E16F7B: mov      rbx, rax
0000000180E16F7E: mov      rcx, rbx
0000000180E16F81: call     0x184940d80
0000000180E16F86: xorps    xmm0, xmm0
0000000180E16F89: movups   xmmword ptr [r14], xmm0
0000000180E16F8D: mov      qword ptr [r14 + 0x10], 0
0000000180E16F95: test     edi, edi
0000000180E16F97: je       0x180e16fa1
0000000180E16F99: mov      rcx, rsi
0000000180E16F9C: call     0x180e16fc0
0000000180E16FA1: mov      rax, rsi
0000000180E16FA4: movaps   xmm6, xmmword ptr [rsp + 0x20]
0000000180E16FA9: add      rsp, 0x38
0000000180E16FAD: pop      rbx

## 0xe24a70 score=13
Evidence: [{"kind": "virtual", "type_name": ".?AV?$MANUAL_SINGLETON@VMATCH_PLAYER_RATINGS_MANAGER@simatch@@@sicore@@", "vftable_rva": "0x4dbbe50", "slot": 0}, {"kind": "constructor", "type_name": ".?AV?$MANUAL_SINGLETON@VMATCH_PLAYER_RATINGS_MANAGER@simatch@@@sicore@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x4DBBE50; instruction RVA 0xE24A78"}]
Extent: O4 function range
0000000180E24A70: push     rsi
0000000180E24A71: sub      rsp, 0x20
0000000180E24A75: mov      rsi, rcx
0000000180E24A78: lea      rax, [rip + 0x3f973d1]
0000000180E24A7F: mov      qword ptr [rcx], rax
0000000180E24A82: test     edx, edx
0000000180E24A84: je       0x180e24a93
0000000180E24A86: mov      edx, 8
0000000180E24A8B: mov      rcx, rsi
0000000180E24A8E: call     0x184940d80

## 0x2b7a7c0 score=13
Evidence: [{"kind": "virtual", "type_name": ".?AV?$MANUAL_SINGLETON@VMATCH_TEAM_KIT_SYSTEM@simatchshared@@@sicore@@", "vftable_rva": "0x4f60e00", "slot": 0}, {"kind": "constructor", "type_name": ".?AV?$MANUAL_SINGLETON@VMATCH_TEAM_KIT_SYSTEM@simatchshared@@@sicore@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x4F60E00; instruction RVA 0x2B7A7C8"}]
Extent: O4 function range
0000000182B7A7C0: push     rsi
0000000182B7A7C1: sub      rsp, 0x20
0000000182B7A7C5: mov      rsi, rcx
0000000182B7A7C8: lea      rax, [rip + 0x23e6631]
0000000182B7A7CF: mov      qword ptr [rcx], rax
0000000182B7A7D2: test     edx, edx
0000000182B7A7D4: je       0x182b7a7e3
0000000182B7A7D6: mov      edx, 8
0000000182B7A7DB: mov      rcx, rsi
0000000182B7A7DE: call     0x184940d80

## 0x3a8b7a0 score=13
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_TEAM_TRANSLATABLE@simatch@@", "vftable_rva": "0x5084028", "slot": 0}, {"kind": "constructor", "type_name": ".?AVMATCH_TEAM_TRANSLATABLE@simatch@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x5084028; instruction RVA 0x3A8B7B9"}]
Extent: O4 function range
0000000183A8B7A0: push     rbp
0000000183A8B7A1: push     rsi
0000000183A8B7A2: push     rdi
0000000183A8B7A3: sub      rsp, 0x30
0000000183A8B7A7: lea      rbp, [rsp + 0x30]
0000000183A8B7AC: mov      qword ptr [rbp - 8], 0xfffffffffffffffe
0000000183A8B7B4: mov      edi, edx
0000000183A8B7B6: mov      rsi, rcx
0000000183A8B7B9: lea      rax, [rip + 0x15f8868]
0000000183A8B7C0: mov      qword ptr [rcx], rax
0000000183A8B7C3: mov      rcx, qword ptr [rcx + 0x20]
0000000183A8B7C7: test     rcx, rcx
0000000183A8B7CA: je       0x183a8b7db
0000000183A8B7CC: lock dec dword ptr [rcx - 4]
0000000183A8B7D0: jne      0x183a8b7db
0000000183A8B7D2: add      rcx, -4
0000000183A8B7D6: call     0x1800f18e0
0000000183A8B7DB: mov      rcx, qword ptr [rsi + 0x18]
0000000183A8B7DF: test     rcx, rcx
0000000183A8B7E2: je       0x183a8b7f3
0000000183A8B7E4: lock dec dword ptr [rcx - 4]
0000000183A8B7E8: jne      0x183a8b7f3
0000000183A8B7EA: add      rcx, -4
0000000183A8B7EE: call     0x1800f18e0
0000000183A8B7F3: test     edi, edi
0000000183A8B7F5: je       0x183a8b88e
0000000183A8B7FB: mov      eax, dword ptr [rip + 0x1d9076f]
0000000183A8B801: mov      ecx, dword ptr [rip + 0x1d89ff1]
0000000183A8B807: mov      rdx, qword ptr gs:[0x58]
0000000183A8B810: mov      rcx, qword ptr [rdx + rcx*8]
0000000183A8B814: cmp      eax, dword ptr [rcx + 0x4b4]
0000000183A8B81A: jg       0x183a8b899
0000000183A8B81C: cmp      byte ptr [rip + 0x1d90741], 1
0000000183A8B823: jne      0x183a8b87c
0000000183A8B825: mov      rcx, qword ptr [rip + 0x1d90724]
0000000183A8B82C: mov      rax, qword ptr [rip + 0x1d90715]
0000000183A8B833: sub      rcx, rax
0000000183A8B836: cmp      rcx, 0x181
0000000183A8B83D: jb       0x183a8b87c
0000000183A8B83F: mov      rdi, qword ptr [rax + 0x180]
0000000183A8B846: test     rdi, rdi
0000000183A8B849: je       0x183a8b87c
0000000183A8B84B: mov      eax, dword ptr [rdi + 0x78]
0000000183A8B84E: mov      rdx, rsi
0000000183A8B851: sub      rdx, rax
0000000183A8B854: lea      rcx, [rdi + 0x20]
0000000183A8B858: call     qword ptr [rip + 0x17e703a]
0000000183A8B85E: cmp      byte ptr [rdi + 0x48], 1
0000000183A8B862: jne      0x183a8b86a
0000000183A8B864: lock dec dword ptr [rdi + 0x40]
0000000183A8B868: jne      0x183a8b88e
0000000183A8B86A: cmp      byte ptr [rdi + 0x61], 1
0000000183A8B86E: jne      0x183a8b88e
0000000183A8B870: mov      rcx, rdi
0000000183A8B873: mov      dl, 1
0000000183A8B875: call     0x1800c3700
0000000183A8B87A: jmp      0x183a8b88e
0000000183A8B87C: mov      eax, dword ptr [rip + 0x1d906de]
0000000183A8B882: mov      rcx, rsi
0000000183A8B885: sub      rcx, rax
0000000183A8B888: call     qword ptr [rip + 0x17e7f32]
0000000183A8B88E: mov      rax, rsi
0000000183A8B891: add      rsp, 0x30

## 0x4bd3950 score=13
Evidence: [{"kind": "constructor", "type_name": ".?AV?$MANUAL_SINGLETON@VMATCH_PLAYER_RATINGS_MANAGER@simatch@@@sicore@@", "evidence": "LEA RIP-relative exact destination vftable RVA 0x4DBBE50; instruction RVA 0x4BD3964"}, {"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_RATINGS_MANAGER@simatch@@", "vftable_rva": "0x5086368", "slot": 0}]
Extent: O4 function range
0000000184BD3950: push     rsi
0000000184BD3951: push     rdi
0000000184BD3952: sub      rsp, 0x28
0000000184BD3956: mov      edi, edx
0000000184BD3958: mov      rsi, rcx
0000000184BD395B: add      rcx, 8
0000000184BD395F: call     0x184bbdce0
0000000184BD3964: lea      rax, [rip + 0x1e84e5]
0000000184BD396B: mov      qword ptr [rsi], rax
0000000184BD396E: test     edi, edi
0000000184BD3970: je       0x184bd397f
0000000184BD3972: mov      edx, 0x20
0000000184BD3977: mov      rcx, rsi
0000000184BD397A: call     0x184940d80

## 0x2035a0 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVLOAN_FOR_ONE_MATCH_ACTION_UI_HANDLER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4befef8", "slot": 0}]
Extent: O4 function range
00000001802035A0: push     rsi
00000001802035A1: push     rdi
00000001802035A2: sub      rsp, 0x28
00000001802035A6: mov      edi, edx
00000001802035A8: mov      rsi, rcx
00000001802035AB: call     0x1807a08e0
00000001802035B0: test     edi, edi
00000001802035B2: je       0x1802035c1
00000001802035B4: mov      edx, 0xa0
00000001802035B9: mov      rcx, rsi
00000001802035BC: call     0x184940d80

## 0x204470 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVPLAYER_ATTEND_NEXT_MATCH_ACTION_UI_HANDLER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bf70d8", "slot": 0}]
Extent: O4 function range
0000000180204470: push     rsi
0000000180204471: push     rdi
0000000180204472: sub      rsp, 0x28
0000000180204476: mov      edi, edx
0000000180204478: mov      rsi, rcx
000000018020447B: call     0x1807a08e0
0000000180204480: test     edi, edi
0000000180204482: je       0x180204491
0000000180204484: mov      edx, 0xa0
0000000180204489: mov      rcx, rsi
000000018020448C: call     0x184940d80

## 0x209c90 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVLOAN_FOR_ONE_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfbf88", "slot": 0}]
Extent: O4 function range
0000000180209C90: push     rsi
0000000180209C91: push     rdi
0000000180209C92: push     rbx
0000000180209C93: sub      rsp, 0x20
0000000180209C97: mov      edi, edx
0000000180209C99: mov      rsi, rcx
0000000180209C9C: lea      rax, [rip + 0x49ee2c5]
0000000180209CA3: mov      qword ptr [rcx], rax
0000000180209CA6: mov      rdx, qword ptr [rcx + 0x10]
0000000180209CAA: test     rdx, rdx
0000000180209CAD: je       0x180209cd4
0000000180209CAF: lea      rbx, [rsi + 0x10]
0000000180209CB3: mov      r8, qword ptr [rsi + 0x20]
0000000180209CB7: sub      r8, rdx
0000000180209CBA: mov      rcx, qword ptr [rip + 0x5604e2f]
0000000180209CC1: call     0x180001080
0000000180209CC6: xorps    xmm0, xmm0
0000000180209CC9: movups   xmmword ptr [rbx], xmm0
0000000180209CCC: mov      qword ptr [rbx + 0x10], 0
0000000180209CD4: test     edi, edi
0000000180209CD6: je       0x180209ce5
0000000180209CD8: mov      edx, 0x30
0000000180209CDD: mov      rcx, rsi
0000000180209CE0: call     0x184940d80
0000000180209CE5: mov      rax, rsi

## 0x20ae80 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVPLAYER_ATTEND_NEXT_MATCH_ACTION_UI_HANDLER_SERVER@action_ui_handler_helper@game_plugin@@", "vftable_rva": "0x4bfde48", "slot": 0}]
Extent: O4 function range
000000018020AE80: push     rsi
000000018020AE81: push     rdi
000000018020AE82: push     rbx
000000018020AE83: sub      rsp, 0x20
000000018020AE87: mov      edi, edx
000000018020AE89: mov      rsi, rcx
000000018020AE8C: lea      rax, [rip + 0x49ed0d5]
000000018020AE93: mov      qword ptr [rcx], rax
000000018020AE96: mov      rdx, qword ptr [rcx + 0x10]
000000018020AE9A: test     rdx, rdx
000000018020AE9D: je       0x18020aec4
000000018020AE9F: lea      rbx, [rsi + 0x10]
000000018020AEA3: mov      r8, qword ptr [rsi + 0x20]
000000018020AEA7: sub      r8, rdx
000000018020AEAA: mov      rcx, qword ptr [rip + 0x5603c3f]
000000018020AEB1: call     0x180001080
000000018020AEB6: xorps    xmm0, xmm0
000000018020AEB9: movups   xmmword ptr [rbx], xmm0
000000018020AEBC: mov      qword ptr [rbx + 0x10], 0
000000018020AEC4: test     edi, edi
000000018020AEC6: je       0x18020aed5
000000018020AEC8: mov      edx, 0x30
000000018020AECD: mov      rcx, rsi
000000018020AED0: call     0x184940d80
000000018020AED5: mov      rax, rsi

## 0x3e9290 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_STATS_UI_HANDLER@game_plugin@@", "vftable_rva": "0x4c1a168", "slot": 0}]
Extent: O4 function range
00000001803E9290: push     r14
00000001803E9292: push     rsi
00000001803E9293: push     rdi
00000001803E9294: push     rbx
00000001803E9295: sub      rsp, 0x28
00000001803E9299: mov      edi, edx
00000001803E929B: mov      rsi, rcx
00000001803E929E: mov      rbx, qword ptr [rip + 0x54259bb]
00000001803E92A5: call     0x1809ddcb0
00000001803E92AA: lea      r14, [rsi + 0xa0]
00000001803E92B1: mov      qword ptr [rsp + 0x20], rax
00000001803E92B6: lea      r9, [rip + 0x4830fab]
00000001803E92BD: mov      r8d, 1
00000001803E92C3: mov      rcx, rbx
00000001803E92C6: mov      rdx, r14
00000001803E92C9: call     0x1809fc410
00000001803E92CE: mov      rcx, r14
00000001803E92D1: call     0x180e97330
00000001803E92D6: mov      rcx, rsi
00000001803E92D9: call     0x1807a08e0
00000001803E92DE: test     edi, edi
00000001803E92E0: je       0x1803e92ef
00000001803E92E2: mov      edx, 0xb0
00000001803E92E7: mov      rcx, rsi
00000001803E92EA: call     0x184940d80
00000001803E92EF: mov      rax, rsi

## 0x3e9300 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_STATS_UI_HANDLER@game_plugin@@", "vftable_rva": "0x4c1a258", "slot": 0}]
Extent: O4 function range
00000001803E9300: push     r14
00000001803E9302: push     rsi
00000001803E9303: push     rdi
00000001803E9304: push     rbx
00000001803E9305: sub      rsp, 0x28
00000001803E9309: mov      edi, edx
00000001803E930B: mov      rbx, rcx
00000001803E930E: lea      rsi, [rcx - 0xa0]
00000001803E9315: mov      r14, qword ptr [rip + 0x5425944]
00000001803E931C: call     0x1809ddcb0
00000001803E9321: mov      qword ptr [rsp + 0x20], rax
00000001803E9326: lea      r9, [rip + 0x4830f3b]
00000001803E932D: mov      r8d, 1
00000001803E9333: mov      rcx, r14
00000001803E9336: mov      rdx, rbx
00000001803E9339: call     0x1809fc410
00000001803E933E: mov      rcx, rbx
00000001803E9341: call     0x180e97330
00000001803E9346: mov      rcx, rsi
00000001803E9349: call     0x1807a08e0
00000001803E934E: test     edi, edi
00000001803E9350: je       0x1803e935f
00000001803E9352: mov      edx, 0xb0
00000001803E9357: mov      rcx, rsi
00000001803E935A: call     0x184940d80
00000001803E935F: mov      rax, rsi

## 0x3e9900 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_UI_HANDLER@game_plugin@@", "vftable_rva": "0x4c1a3f8", "slot": 1}]
Extent: O4 function range
00000001803E9900: sub      rsp, 0x98
00000001803E9907: mov      rax, rcx
00000001803E990A: mov      rcx, qword ptr [rip + 0x53c3d2f]
00000001803E9911: xor      rcx, rsp
00000001803E9914: mov      qword ptr [rsp + 0x90], rcx
00000001803E991C: lea      rcx, [rax - 0xa0]
00000001803E9923: mov      r8d, dword ptr [rdx + 0xc]
00000001803E9927: cmp      r8d, 0x626c4368
00000001803E992E: je       0x1803e9a22
00000001803E9934: cmp      r8d, 0x73685072
00000001803E993B: je       0x1803e99d5
00000001803E9941: cmp      r8d, 0x6d747570
00000001803E9948: jne      0x1803e9a69
00000001803E994E: mov      edx, dword ptr [rdx + 0x10]
00000001803E9951: mov      r8d, dword ptr [rax + 0x28]
00000001803E9955: cmp      r8d, -1
00000001803E9959: sete     r9b
00000001803E995D: mov      r10d, edx
00000001803E9960: sub      r10d, r8d
00000001803E9963: setl     r8b
00000001803E9967: or       r8b, r9b
00000001803E996A: cmp      r10d, 0xf0
00000001803E9971: setge    r9b
00000001803E9975: or       r9b, r8b
00000001803E9978: cmp      r9b, 1
00000001803E997C: jne      0x1803e9a69
00000001803E9982: mov      dword ptr [rax + 0x28], edx
00000001803E9985: movaps   xmm0, xmmword ptr [rip + 0x4830ac4]
00000001803E998C: movaps   xmmword ptr [rsp + 0x80], xmm0
00000001803E9994: movaps   xmm0, xmmword ptr [rip + 0x4830aa5]
00000001803E999B: movaps   xmmword ptr [rsp + 0x70], xmm0
00000001803E99A0: movaps   xmm0, xmmword ptr [rip + 0x4830a89]
00000001803E99A7: movaps   xmmword ptr [rsp + 0x60], xmm0
00000001803E99AC: movaps   xmm0, xmmword ptr [rip + 0x4830a6d]
00000001803E99B3: movaps   xmmword ptr [rsp + 0x50], xmm0
00000001803E99B8: lea      rax, [rsp + 0x50]
00000001803E99BD: mov      qword ptr [rsp + 0x40], rax
00000001803E99C2: mov      qword ptr [rsp + 0x48], 0x10
00000001803E99CB: lea      rdx, [rsp + 0x40]
00000001803E99D0: jmp      0x1803e9a64
00000001803E99D5: mov      r8, qword ptr [rax + 0x18]
00000001803E99D9: test     r8, r8
00000001803E99DC: je       0x1803e9a69
00000001803E99E2: mov      r8d, dword ptr [r8 + 0x50]
00000001803E99E6: cmp      r8d, dword ptr [rip + 0x4b4b7af]
00000001803E99ED: mov      r9d, 0xffffffff
00000001803E99F3: cmovne   r9d, r8d

## 0x3ebbd0 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_UI_HANDLER@game_plugin@@", "vftable_rva": "0x4c1a308", "slot": 0}]
Extent: O4 function range
00000001803EBBD0: push     r14
00000001803EBBD2: push     rsi
00000001803EBBD3: push     rdi
00000001803EBBD4: push     rbx
00000001803EBBD5: sub      rsp, 0x28
00000001803EBBD9: mov      edi, edx
00000001803EBBDB: mov      rsi, rcx
00000001803EBBDE: mov      r14, qword ptr [rip + 0x542307b]
00000001803EBBE5: call     0x1809ddcb0
00000001803EBBEA: lea      rbx, [rsi + 0xa0]
00000001803EBBF1: mov      qword ptr [rsp + 0x20], rax
00000001803EBBF6: lea      r9, [rip + 0x482e80b]
00000001803EBBFD: mov      r8d, 3
00000001803EBC03: mov      rcx, r14
00000001803EBC06: mov      rdx, rbx
00000001803EBC09: call     0x1809fc410
00000001803EBC0E: mov      rcx, qword ptr [rsi + 0xb0]
00000001803EBC15: test     rcx, rcx
00000001803EBC18: je       0x1803ebc26
00000001803EBC1A: lock dec dword ptr [rcx + 0xc]
00000001803EBC1E: jne      0x1803ebc26
00000001803EBC20: mov      rax, qword ptr [rcx]
00000001803EBC23: call     qword ptr [rax + 8]
00000001803EBC26: mov      rcx, rbx
00000001803EBC29: call     0x180e97330
00000001803EBC2E: mov      rcx, rsi
00000001803EBC31: call     0x1807a08e0
00000001803EBC36: test     edi, edi
00000001803EBC38: je       0x1803ebc47
00000001803EBC3A: mov      edx, 0xd0
00000001803EBC3F: mov      rcx, rsi
00000001803EBC42: call     0x184940d80
00000001803EBC47: mov      rax, rsi

## 0x3ebc60 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVMATCH_PLAYER_UI_HANDLER@game_plugin@@", "vftable_rva": "0x4c1a3f8", "slot": 0}]
Extent: O4 function range
00000001803EBC60: push     r14
00000001803EBC62: push     rsi
00000001803EBC63: push     rdi
00000001803EBC64: push     rbx
00000001803EBC65: sub      rsp, 0x28
00000001803EBC69: mov      edi, edx
00000001803EBC6B: mov      rbx, rcx
00000001803EBC6E: lea      rsi, [rcx - 0xa0]
00000001803EBC75: mov      r14, qword ptr [rip + 0x5422fe4]
00000001803EBC7C: call     0x1809ddcb0
00000001803EBC81: mov      qword ptr [rsp + 0x20], rax
00000001803EBC86: lea      r9, [rip + 0x482e77b]
00000001803EBC8D: mov      r8d, 3
00000001803EBC93: mov      rcx, r14
00000001803EBC96: mov      rdx, rbx
00000001803EBC99: call     0x1809fc410
00000001803EBC9E: mov      rcx, qword ptr [rbx + 0x10]
00000001803EBCA2: test     rcx, rcx
00000001803EBCA5: je       0x1803ebcb3
00000001803EBCA7: lock dec dword ptr [rcx + 0xc]
00000001803EBCAB: jne      0x1803ebcb3
00000001803EBCAD: mov      rax, qword ptr [rcx]
00000001803EBCB0: call     qword ptr [rax + 8]
00000001803EBCB3: mov      rcx, rbx
00000001803EBCB6: call     0x180e97330
00000001803EBCBB: mov      rcx, rsi
00000001803EBCBE: call     0x1807a08e0
00000001803EBCC3: test     edi, edi
00000001803EBCC5: je       0x1803ebcd4
00000001803EBCC7: mov      edx, 0xd0
00000001803EBCCC: mov      rcx, rsi
00000001803EBCCF: call     0x184940d80
00000001803EBCD4: mov      rax, rsi

## 0xe16390 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVGAME_MATCH_PLAYER_STATS@@", "vftable_rva": "0x4dba4e8", "slot": 1}]
Extent: O4 function range
0000000180E16390: sub      rsp, 0x38
0000000180E16394: mov      r8, rcx
0000000180E16397: mov      rax, qword ptr [rip + 0x49972a2]
0000000180E1639E: xor      rax, rsp
0000000180E163A1: mov      qword ptr [rsp + 0x30], rax
0000000180E163A6: mov      eax, dword ptr [rcx + 0x18]
0000000180E163A9: mov      ecx, 0xffffffff
0000000180E163AE: cmp      rax, rcx
0000000180E163B1: je       0x180e16453
0000000180E163B7: mov      rcx, qword ptr [rip + 0x4a0a3b2]
0000000180E163BE: test     rcx, rcx
0000000180E163C1: je       0x180e1640e
0000000180E163C3: mov      rcx, qword ptr [rcx + 0x80]
0000000180E163CA: mov      rdx, qword ptr [rcx]
0000000180E163CD: cmp      rdx, qword ptr [rcx + 8]
0000000180E163D1: je       0x180e1640e
0000000180E163D3: mov      rcx, qword ptr [rip + 0x4a0a39e]
0000000180E163DA: test     eax, eax
0000000180E163DC: sets     dl
0000000180E163DF: test     rcx, rcx
0000000180E163E2: sete     r8b
0000000180E163E6: or       r8b, dl
0000000180E163E9: jne      0x180e16453
0000000180E163EB: cmp      byte ptr [rip + 0x4a0aa2e], 0
0000000180E163F2: jne      0x180e16431
0000000180E163F4: mov      rdx, qword ptr [rcx + 0x60]
0000000180E163F8: mov      r8, qword ptr [rcx + 0x68]
0000000180E163FC: sub      r8, rdx
0000000180E163FF: sar      r8, 3
0000000180E16403: cmp      r8, rax
0000000180E16406: jbe      0x180e16431
0000000180E16408: mov      rax, qword ptr [rdx + rax*8]
0000000180E1640C: jmp      0x180e16455
0000000180E1640E: add      r8, 0x18
0000000180E16412: mov      rcx, qword ptr [rip + 0x4a06697]
0000000180E16419: mov      rax, qword ptr [rcx]
0000000180E1641C: lea      rdx, [rsp + 0x28]
0000000180E16421: xor      r9d, r9d
0000000180E16424: call     qword ptr [rax + 0xf8]
0000000180E1642A: mov      rax, qword ptr [rsp + 0x28]
0000000180E1642F: jmp      0x180e16455
0000000180E16431: mov      rdx, qword ptr [rcx + 0x80]
0000000180E16438: mov      rcx, qword ptr [rdx]
0000000180E1643B: mov      rdx, qword ptr [rdx + 8]
0000000180E1643F: sub      rdx, rcx
0000000180E16442: je       0x180e16453
0000000180E16444: sar      rdx, 3
0000000180E16448: cmp      rdx, rax
0000000180E1644B: jbe      0x180e16453
0000000180E1644D: mov      rax, qword ptr [rcx + rax*8]
0000000180E16451: jmp      0x180e16455
0000000180E16453: xor      eax, eax
0000000180E16455: mov      rcx, qword ptr [rsp + 0x30]
0000000180E1645A: xor      rcx, rsp
0000000180E1645D: cmp      rcx, qword ptr [rip + 0x49971dc]
0000000180E16464: jne      0x180e1646b

## 0xe16480 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVGAME_MATCH_PLAYER_STATS@@", "vftable_rva": "0x4dba4e8", "slot": 2}]
Extent: O4 function range
0000000180E16480: push     rsi
0000000180E16481: push     rdi
0000000180E16482: push     rbx
0000000180E16483: sub      rsp, 0x40
0000000180E16487: mov      rsi, rdx
0000000180E1648A: mov      rdi, rcx
0000000180E1648D: mov      rax, qword ptr [rip + 0x49971ac]
0000000180E16494: xor      rax, rsp
0000000180E16497: mov      qword ptr [rsp + 0x38], rax
0000000180E1649C: mov      rax, qword ptr [rdx]
0000000180E1649F: test     byte ptr [rax + 0xc], 2
0000000180E164A3: jne      0x180e16519
0000000180E164A5: movsxd   rax, dword ptr [rdi + 0x18]
0000000180E164A9: test     rax, rax
0000000180E164AC: sets     dl
0000000180E164AF: mov      rcx, qword ptr [rip + 0x4a0a2c2]
0000000180E164B6: test     rcx, rcx
0000000180E164B9: sete     r8b
0000000180E164BD: or       r8b, dl
0000000180E164C0: jne      0x180e16507
0000000180E164C2: cmp      byte ptr [rip + 0x4a0a957], 0
0000000180E164C9: jne      0x180e164e5
0000000180E164CB: mov      rdx, qword ptr [rcx + 0x60]
0000000180E164CF: mov      r8, qword ptr [rcx + 0x68]
0000000180E164D3: sub      r8, rdx
0000000180E164D6: sar      r8, 3
0000000180E164DA: cmp      r8, rax
0000000180E164DD: jbe      0x180e164e5
0000000180E164DF: mov      rcx, qword ptr [rdx + rax*8]
0000000180E164E3: jmp      0x180e16509
0000000180E164E5: mov      rdx, qword ptr [rcx + 0x80]
0000000180E164EC: mov      rcx, qword ptr [rdx]
0000000180E164EF: mov      rdx, qword ptr [rdx + 8]
0000000180E164F3: sub      rdx, rcx
0000000180E164F6: je       0x180e16507
0000000180E164F8: sar      rdx, 3
0000000180E164FC: cmp      rdx, rax
0000000180E164FF: jbe      0x180e16507
0000000180E16501: mov      rcx, qword ptr [rcx + rax*8]
0000000180E16505: jmp      0x180e16509
0000000180E16507: xor      ecx, ecx
0000000180E16509: mov      rdx, rsi
0000000180E1650C: call     0x180d8c8a0
0000000180E16511: test     al, al
0000000180E16513: je       0x180e16611
0000000180E16519: mov      rcx, rdi
0000000180E1651C: mov      rdx, rsi
0000000180E1651F: call     0x18263c620
0000000180E16524: test     al, al
0000000180E16526: je       0x180e16611
0000000180E1652C: mov      byte ptr [rsp + 0x37], 0
0000000180E16531: cmp      byte ptr [rip + 0x4a0a8e8], 1
0000000180E16538: jne      0x180e165f0
0000000180E1653E: mov      eax, dword ptr [rip + 0x49ff2b4]
0000000180E16544: mov      rcx, qword ptr gs:[0x58]
0000000180E1654D: mov      rax, qword ptr [rcx + rax*8]
0000000180E16551: cmp      byte ptr [rax + 0x4b8], 0
0000000180E16558: jne      0x180e1655f
0000000180E1655A: call     0x184941140
0000000180E1655F: mov      eax, dword ptr [rip + 0x49ff293]
0000000180E16565: mov      rcx, qword ptr gs:[0x58]
0000000180E1656E: mov      rax, qword ptr [rcx + rax*8]
0000000180E16572: mov      rax, qword ptr [rax + 0x838]

## 0xe166e0 score=10
Evidence: [{"kind": "virtual", "type_name": ".?AVGAME_MATCH_PLAYER_STATS@@", "vftable_rva": "0x4dba4e8", "slot": 3}]
Extent: O4 function range
0000000180E166E0: push     rsi
0000000180E166E1: push     rdi
0000000180E166E2: push     rbx
0000000180E166E3: sub      rsp, 0x40
0000000180E166E7: mov      rbx, rdx
0000000180E166EA: mov      rdi, rcx
0000000180E166ED: mov      rax, qword ptr [rip + 0x4996f4c]
0000000180E166F4: xor      rax, rsp
0000000180E166F7: mov      qword ptr [rsp + 0x38], rax
0000000180E166FC: mov      rax, qword ptr [rdx]
0000000180E166FF: test     byte ptr [rax + 0xc], 2
0000000180E16703: jne      0x180e1671c
0000000180E16705: lea      rcx, [rsp + 0x28]
0000000180E1670A: mov      rdx, rbx
0000000180E1670D: mov      esi, r8d
0000000180E16710: call     0x180d8d3b0
0000000180E16715: mov      r8d, esi
0000000180E16718: test     al, al
0000000180E1671A: je       0x180e16748
0000000180E1671C: mov      rcx, rdi
0000000180E1671F: mov      rdx, rbx
0000000180E16722: call     0x18263d150
0000000180E16727: test     al, al
0000000180E16729: je       0x180e16748
0000000180E1672B: mov      rsi, qword ptr [rbx]
0000000180E1672E: mov      rax, qword ptr [rsi]
0000000180E16731: lea      rdx, [rsp + 0x37]
0000000180E16736: mov      r8d, 1
0000000180E1673C: mov      rcx, rsi
0000000180E1673F: call     qword ptr [rax + 0x28]
0000000180E16742: cmp      dword ptr [rsi + 0x10], 0
0000000180E16746: je       0x180e1676b
0000000180E16748: xor      esi, esi
0000000180E1674A: mov      rcx, qword ptr [rsp + 0x38]
0000000180E1674F: xor      rcx, rsp
0000000180E16752: cmp      rcx, qword ptr [rip + 0x4996ee7]
0000000180E16759: jne      0x180e16765
0000000180E1675B: mov      eax, esi
0000000180E1675D: add      rsp, 0x40
0000000180E16761: pop      rbx
0000000180E16762: pop      rdi
0000000180E16763: pop      rsi
0000000180E16764: ret      
0000000180E16765: call     0x1849411c0
0000000180E1676A: int3     
0000000180E1676B: mov      sil, 1
0000000180E1676E: cmp      byte ptr [rsp + 0x37], 1
0000000180E16773: jne      0x180e1674a
0000000180E16775: mov      eax, 0xffffffff
0000000180E1677A: mov      qword ptr [rsp + 0x28], rax
0000000180E1677F: mov      word ptr [rsp + 0x30], 0x64
0000000180E16786: lea      rcx, [rsp + 0x28]
0000000180E1678B: mov      rdx, rbx
0000000180E1678E: call     0x183a40100
0000000180E16793: mov      esi, eax
0000000180E16795: test     al, al
0000000180E16797: je       0x180e1674a
0000000180E16799: cmp      byte ptr [rip + 0x4a0a680], 1
0000000180E167A0: jne      0x180e1674a
0000000180E167A2: mov      eax, dword ptr [rip + 0x49ff050]
0000000180E167A8: mov      rcx, qword ptr gs:[0x58]
0000000180E167B1: mov      rax, qword ptr [rcx + rax*8]
0000000180E167B5: cmp      byte ptr [rax + 0x4b8], 0
0000000180E167BC: jne      0x180e167c3
0000000180E167BE: call     0x184941140
0000000180E167C3: mov      eax, dword ptr [rip + 0x49ff02f]
0000000180E167C9: mov      rcx, qword ptr gs:[0x58]
0000000180E167D2: mov      rax, qword ptr [rcx + rax*8]
