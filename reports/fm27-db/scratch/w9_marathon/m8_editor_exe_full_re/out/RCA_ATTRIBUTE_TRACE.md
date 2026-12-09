# M8 第2轮：CA/RCA、位置权重与属性 dispatcher 静态追踪

- Binary: `<game-root>\FootballManager27Pre-GameEditor_0.9.58.0\editor.exe`
- SHA-256: `20b00d9a52281ef4eeb28af70450d00043578d516280b28a4f4c1a2c1f239002`
- Atlas: `<fm27-db>\scratch\w9_marathon\m8_editor_exe_full_re\out\editor_atlas.sqlite`

## 精确入口 / 反汇编

### attribute_get_dispatcher: `0x140fd9b90` – `0x140fd9fc5` (1077 B, 289 decoded instructions)

```asm
0x140fd9b90: push rsi ; 56
0x140fd9b91: push rdi ; 57
0x140fd9b92: push rbp ; 55
0x140fd9b93: push rbx ; 53
0x140fd9b94: sub rsp, 0x28 ; 4883EC28
0x140fd9b98: mov rdi, r8 ; 4C89C7
0x140fd9b9b: mov rsi, rcx ; 4889CE
0x140fd9b9e: xor eax, eax ; 31C0
0x140fd9ba0: cmp edx, 0x50446a6c ; 81FA6C6A4450
0x140fd9ba6: jg 0x140fd9be2 ; 7F3A
0x140fd9ba8: cmp edx, 0x50446462 ; 81FA62644450
0x140fd9bae: jg 0x140fd9c28 ; 7F78
0x140fd9bb0: cmp edx, 0x50446360 ; 81FA60634450
0x140fd9bb6: jg 0x140fd9ca4 ; 0F8FE8000000
0x140fd9bbc: lea ecx, [rdx - 0x50446163] ; 8D8A9D9EBBAF
0x140fd9bc2: cmp ecx, 0xb ; 83F90B
0x140fd9bc5: ja 0x140fd9df9 ; 0F872E020000
0x140fd9bcb: lea rdx, [rip + 0xd73f2e] ; 488D152E3FD700
0x140fd9bd2: movsxd rcx, dword ptr [rdx + rcx*4] ; 48630C8A
0x140fd9bd6: add rcx, rdx ; 4801D1
0x140fd9bd9: jmp rcx ; FFE1
0x140fd9bdb: mov bl, 0x31 ; B331
0x140fd9bdd: jmp 0x140fd9f1a ; E938030000
0x140fd9be2: cmp edx, 0x50447265 ; 81FA65724450
0x140fd9be8: jg 0x140fd9c66 ; 7F7C
0x140fd9bea: cmp edx, 0x50446d75 ; 81FA756D4450
0x140fd9bf0: jg 0x140fd9cca ; 0F8FD4000000
0x140fd9bf6: cmp edx, 0x50446c63 ; 81FA636C4450
0x140fd9bfc: jle 0x140fd9e18 ; 0F8E16020000
0x140fd9c02: lea ecx, [rdx - 0x50446c64] ; 8D8A9C93BBAF
0x140fd9c08: cmp ecx, 0x10 ; 83F910
0x140fd9c0b: ja 0x140fd9e69 ; 0F8758020000
0x140fd9c11: lea rdx, [rip + 0xd73fec] ; 488D15EC3FD700
0x140fd9c18: movsxd rcx, dword ptr [rdx + rcx*4] ; 48630C8A
0x140fd9c1c: add rcx, rdx ; 4801D1
0x140fd9c1f: jmp rcx ; FFE1
0x140fd9c21: mov bl, 0x37 ; B337
0x140fd9c23: jmp 0x140fd9f1a ; E9F2020000
0x140fd9c28: cmp edx, 0x5044666a ; 81FA6A664450
0x140fd9c2e: jle 0x140fd9cfc ; 0F8EC8000000
0x140fd9c34: cmp edx, 0x50446863 ; 81FA63684450
0x140fd9c3a: jg 0x140fd9d59 ; 0F8F19010000
0x140fd9c40: add edx, 0xafbb9995 ; 81C29599BBAF
0x140fd9c46: cmp edx, 9 ; 83FA09
0x140fd9c49: ja 0x140fd9fbc ; 0F876D030000
0x140fd9c4f: lea rcx, [rip + 0xd73f86] ; 488D0D863FD700
0x140fd9c56: movsxd rdx, dword ptr [rcx + rdx*4] ; 48631491
0x140fd9c5a: add rdx, rcx ; 4801CA
0x140fd9c5d: jmp rdx ; FFE2
0x140fd9c5f: mov bl, 0x32 ; B332
0x140fd9c61: jmp 0x140fd9f1a ; E9B4020000
0x140fd9c66: cmp edx, 0x50447462 ; 81FA62744450
0x140fd9c6c: jle 0x140fd9d22 ; 0F8EB0000000
0x140fd9c72: cmp edx, 0x50447672 ; 81FA72764450
0x140fd9c78: jg 0x140fd9d84 ; 0F8F06010000
0x140fd9c7e: add edx, 0xafbb8b9d ; 81C29D8BBBAF
0x140fd9c84: cmp edx, 0xd ; 83FA0D
0x140fd9c87: ja 0x140fd9fbc ; 0F872F030000
0x140fd9c8d: lea rcx, [rip + 0xd73ffc] ; 488D0DFC3FD700
0x140fd9c94: movsxd rdx, dword ptr [rcx + rdx*4] ; 48631491
0x140fd9c98: add rdx, rcx ; 4801CA
0x140fd9c9b: jmp rdx ; FFE2
0x140fd9c9d: mov bl, 0x26 ; B326
0x140fd9c9f: jmp 0x140fd9f1a ; E976020000
0x140fd9ca4: add edx, 0xafbb9c9f ; 81C29F9CBBAF
0x140fd9caa: cmp edx, 0x18 ; 83FA18
0x140fd9cad: ja 0x140fd9fbc ; 0F8709030000
0x140fd9cb3: lea rcx, [rip + 0xd73e76] ; 488D0D763ED700
0x140fd9cba: movsxd rdx, dword ptr [rcx + rdx*4] ; 48631491
0x140fd9cbe: add rdx, rcx ; 4801CA
0x140fd9cc1: jmp rdx ; FFE2
0x140fd9cc3: mov bl, 0x1c ; B31C
0x140fd9cc5: jmp 0x140fd9f1a ; E950020000
0x140fd9cca: cmp edx, 0x50447062 ; 81FA62704450
0x140fd9cd0: jle 0x140fd9daf ; 0F8ED9000000
0x140fd9cd6: add edx, 0xafbb8f9d ; 81C29D8FBBAF
0x140fd9cdc: cmp edx, 0x11 ; 83FA11
0x140fd9cdf: ja 0x140fd9fbc ; 0F87D7020000
0x140fd9ce5: lea rcx, [rip + 0xd73f5c] ; 488D0D5C3FD700
0x140fd9cec: movsxd rdx, dword ptr [rcx + rdx*4] ; 48631491
0x140fd9cf0: add rdx, rcx ; 4801CA
0x140fd9cf3: jmp rdx ; FFE2
0x140fd9cf5: mov bl, 0x35 ; B335
0x140fd9cf7: jmp 0x140fd9f1a ; E91E020000
0x140fd9cfc: lea ecx, [rdx - 0x50446463] ; 8D8A9D9BBBAF
0x140fd9d02: cmp ecx, 0x11 ; 83F911
0x140fd9d05: ja 0x140fd9e56 ; 0F874B010000
0x140fd9d0b: lea rdx, [rip + 0xd73e82] ; 488D15823ED700
0x140fd9d12: movsxd rcx, dword ptr [rdx + rcx*4] ; 48630C8A
0x140fd9d16: add rcx, rdx ; 4801D1
0x140fd9d19: jmp rcx ; FFE1
0x140fd9d1b: mov bl, 0x21 ; B321
0x140fd9d1d: jmp 0x140fd9f1a ; E9F8010000
0x140fd9d22: cmp edx, 0x5044726e ; 81FA6E724450
0x140fd9d28: jle 0x140fd9dda ; 0F8EAC000000
0x140fd9d2e: cmp edx, 0x5044726f ; 81FA6F724450
0x140fd9d34: je 0x140fd9f10 ; 0F84D6010000
0x140fd9d3a: cmp edx, 0x5044736d ; 81FA6D734450
0x140fd9d40: je 0x140fd9f08 ; 0F84C2010000
0x140fd9d46: cmp edx, 0x50447374 ; 81FA74734450
0x140fd9d4c: jne 0x140fd9fbc ; 0F856A020000
0x140fd9d52: mov bl, 0x33 ; B333
0x140fd9d54: jmp 0x140fd9f1a ; E9C1010000
0x140fd9d59: cmp edx, 0x50446969 ; 81FA69694450
0x140fd9d5f: jg 0x140fd9e37 ; 0F8FD2000000
0x140fd9d65: cmp edx, 0x50446864 ; 81FA64684450
0x140fd9d6b: je 0x140fd9efc ; 0F848B010000
0x140fd9d71: cmp edx, 0x5044686e ; 81FA6E684450
0x140fd9d77: jne 0x140fd9fbc ; 0F853F020000
0x140fd9d7d: mov bl, 0x1a ; B31A
0x140fd9d7f: jmp 0x140fd9f1a ; E996010000
0x140fd9d84: cmp edx, 0x50447673 ; 81FA73764450
0x140fd9d8a: je 0x140fd9ef8 ; 0F8468010000
0x140fd9d90: cmp edx, 0x50447674 ; 81FA74764450
0x140fd9d96: je 0x140fd9ef0 ; 0F8454010000
0x140fd9d9c: cmp edx, 0x50447772 ; 81FA72774450
0x140fd9da2: jne 0x140fd9fbc ; 0F8514020000
0x140fd9da8: mov bl, 0x2c ; B32C
0x140fd9daa: jmp 0x140fd9f1a ; E96B010000
0x140fd9daf: cmp edx, 0x50446d76 ; 81FA766D4450
0x140fd9db5: je 0x140fd9f0c ; 0F8451010000
0x140fd9dbb: cmp edx, 0x50446e66 ; 81FA666E4450
0x140fd9dc1: je 0x140fd9f04 ; 0F843D010000
0x140fd9dc7: cmp edx, 0x50446f6f ; 81FA6F6F4450
0x140fd9dcd: jne 0x140fd9fbc ; 0F85E9010000
0x140fd9dd3: mov bl, 0x22 ; B322
0x140fd9dd5: jmp 0x140fd9f1a ; E940010000
0x140fd9dda: cmp edx, 0x50447266 ; 81FA66724450
0x140fd9de0: je 0x140fd9ef4 ; 0F840E010000
0x140fd9de6: cmp edx, 0x50447269 ; 81FA69724450
0x140fd9dec: jne 0x140fd9fbc ; 0F85CA010000
0x140fd9df2: mov bl, 0x28 ; B328
0x140fd9df4: jmp 0x140fd9f1a ; E921010000
0x140fd9df9: cmp edx, 0x5044626c ; 81FA6C624450
0x140fd9dff: je 0x140fd9f18 ; 0F8413010000
0x140fd9e05: cmp edx, 0x50446272 ; 81FA72624450
0x140fd9e0b: jne 0x140fd9fbc ; 0F85AB010000
0x140fd9e11: mov bl, 0x3a ; B33A
0x140fd9e13: jmp 0x140fd9f1a ; E902010000
0x140fd9e18: cmp edx, 0x50446a6d ; 81FA6D6A4450
0x140fd9e1e: je 0x140fd9f14 ; 0F84F0000000
0x140fd9e24: cmp edx, 0x50446b63 ; 81FA636B4450
0x140fd9e2a: jne 0x140fd9fbc ; 0F858C010000
0x140fd9e30: mov bl, 0x1e ; B31E
0x140fd9e32: jmp 0x140fd9f1a ; E9E3000000
0x140fd9e37: cmp edx, 0x5044696a ; 81FA6A694450
0x140fd9e3d: je 0x140fd9f00 ; 0F84BD000000
0x140fd9e43: cmp edx, 0x5044696d ; 81FA6D694450
0x140fd9e49: jne 0x140fd9fbc ; 0F856D010000
0x140fd9e4f: mov bl, 0x3e ; B33E
0x140fd9e51: jmp 0x140fd9f1a ; E9C4000000
0x140fd9e56: cmp edx, 0x50446563 ; 81FA63654450
0x140fd9e5c: jne 0x140fd9fbc ; 0F855A010000
0x140fd9e62: mov bl, 0x2e ; B32E
0x140fd9e64: jmp 0x140fd9f1a ; E9B1000000
0x140fd9e69: cmp edx, 0x50446d72 ; 81FA726D4450
0x140fd9e6f: jne 0x140fd9fbc ; 0F8547010000
0x140fd9e75: mov bl, 0x14 ; B314
0x140fd9e77: jmp 0x140fd9f1a ; E99E000000
0x140fd9e7c: mov bl, 0x42 ; B342
0x140fd9e7e: jmp 0x140fd9f1a ; E997000000
0x140fd9e83: mov bl, 0x10 ; B310
0x140fd9e85: jmp 0x140fd9f1a ; E990000000
0x140fd9e8a: mov bl, 0x38 ; B338
0x140fd9e8c: jmp 0x140fd9f1a ; E989000000
0x140fd9e91: mov bl, 0x20 ; B320
0x140fd9e93: jmp 0x140fd9f1a ; E982000000
0x140fd9e98: mov bl, 0x1b ; B31B
0x140fd9e9a: jmp 0x140fd9f1a ; EB7E
0x140fd9e9c: mov bl, 0x3c ; B33C
0x140fd9e9e: jmp 0x140fd9f1a ; EB7A
0x140fd9ea0: mov bl, 0x3d ; B33D
0x140fd9ea2: jmp 0x140fd9f1a ; EB76
0x140fd9ea4: mov bl, 0xf ; B30F
0x140fd9ea6: jmp 0x140fd9f1a ; EB72
0x140fd9ea8: mov bl, 0x44 ; B344
0x140fd9eaa: jmp 0x140fd9f1a ; EB6E
0x140fd9eac: mov bl, 0x43 ; B343
0x140fd9eae: jmp 0x140fd9f1a ; EB6A
0x140fd9eb0: mov bl, 0x2a ; B32A
0x140fd9eb2: jmp 0x140fd9f1a ; EB66
0x140fd9eb4: mov bl, 0x1d ; B31D
0x140fd9eb6: jmp 0x140fd9f1a ; EB62
0x140fd9eb8: mov bl, 0x3b ; B33B
0x140fd9eba: jmp 0x140fd9f1a ; EB5E
0x140fd9ebc: mov bl, 0x11 ; B311
0x140fd9ebe: jmp 0x140fd9f1a ; EB5A
0x140fd9ec0: mov bl, 0x13 ; B313
0x140fd9ec2: jmp 0x140fd9f1a ; EB56
0x140fd9ec4: mov bl, 0x29 ; B329
0x140fd9ec6: jmp 0x140fd9f1a ; EB52
0x140fd9ec8: mov bl, 0x16 ; B316
0x140fd9eca: jmp 0x140fd9f1a ; EB4E
0x140fd9ecc: mov bl, 0x25 ; B325
0x140fd9ece: jmp 0x140fd9f1a ; EB4A
0x140fd9ed0: mov bl, 0x27 ; B327
0x140fd9ed2: jmp 0x140fd9f1a ; EB46
0x140fd9ed4: mov bl, 0x17 ; B317
0x140fd9ed6: jmp 0x140fd9f1a ; EB42
0x140fd9ed8: mov bl, 0x2d ; B32D
0x140fd9eda: jmp 0x140fd9f1a ; EB3E
0x140fd9edc: mov bl, 0x23 ; B323
0x140fd9ede: jmp 0x140fd9f1a ; EB3A
0x140fd9ee0: mov bl, 0x18 ; B318
0x140fd9ee2: jmp 0x140fd9f1a ; EB36
0x140fd9ee4: mov bl, 0x1f ; B31F
0x140fd9ee6: jmp 0x140fd9f1a ; EB32
0x140fd9ee8: mov bl, 0x2b ; B32B
0x140fd9eea: jmp 0x140fd9f1a ; EB2E
0x140fd9eec: mov bl, 0x30 ; B330
0x140fd9eee: jmp 0x140fd9f1a ; EB2A
0x140fd9ef0: mov bl, 0x40 ; B340
0x140fd9ef2: jmp 0x140fd9f1a ; EB26
0x140fd9ef4: mov bl, 0x24 ; B324
0x140fd9ef6: jmp 0x140fd9f1a ; EB22
0x140fd9ef8: mov bl, 0x19 ; B319
0x140fd9efa: jmp 0x140fd9f1a ; EB1E
0x140fd9efc: mov bl, 0x12 ; B312
0x140fd9efe: jmp 0x140fd9f1a ; EB1A
0x140fd9f00: mov bl, 0x3f ; B33F
0x140fd9f02: jmp 0x140fd9f1a ; EB16
0x140fd9f04: mov bl, 0x41 ; B341
0x140fd9f06: jmp 0x140fd9f1a ; EB12
0x140fd9f08: mov bl, 0x34 ; B334
0x140fd9f0a: jmp 0x140fd9f1a ; EB0E
0x140fd9f0c: mov bl, 0x15 ; B315
0x140fd9f0e: jmp 0x140fd9f1a ; EB0A
0x140fd9f10: mov bl, 0x2f ; B32F
0x140fd9f12: jmp 0x140fd9f1a ; EB06
0x140fd9f14: mov bl, 0x36 ; B336
0x140fd9f16: jmp 0x140fd9f1a ; EB02
0x140fd9f18: mov bl, 0x39 ; B339
0x140fd9f1a: mov rdx, qword ptr [rip + 0x10f154f] ; 488B154F150F01
0x140fd9f21: mov rax, qword ptr [rip + 0x10f1540] ; 488B0540150F01
0x140fd9f28: cmp rax, rdx ; 4839D0
0x140fd9f2b: je 0x140fd9f43 ; 7416
0x140fd9f2d: xor ecx, ecx ; 31C9
0x140fd9f2f: nop  ; 90
0x140fd9f30: cmp dword ptr [rax], 0x694d6563 ; 813863654D69
0x140fd9f36: je 0x140fd9f43 ; 740B
0x140fd9f38: add rax, 0x10 ; 4883C010
0x140fd9f3c: cmp rax, rdx ; 4839D0
0x140fd9f3f: jne 0x140fd9f30 ; 75EF
0x140fd9f41: jmp 0x140fd9f50 ; EB0D
0x140fd9f43: cmp rax, rdx ; 4839D0
0x140fd9f46: je 0x140fd9f4e ; 7406
0x140fd9f48: mov rcx, qword ptr [rax + 8] ; 488B4808
0x140fd9f4c: jmp 0x140fd9f50 ; EB02
0x140fd9f4e: xor ecx, ecx ; 31C9
0x140fd9f50: test rcx, rcx ; 4885C9
0x140fd9f53: lea rdx, [rip + 0x10f1226] ; 488D1526120F01
0x140fd9f5a: cmovne rdx, rcx ; 480F45D1
0x140fd9f5e: mov rcx, qword ptr [rdx] ; 488B0A
0x140fd9f61: mov rax, qword ptr [rcx] ; 488B01
0x140fd9f64: call qword ptr [rax + 0x30] ; FF5030
0x140fd9f67: mov ebp, eax ; 89C5
0x140fd9f69: mov rcx, qword ptr [rdi] ; 488B0F
0x140fd9f6c: mov rax, qword ptr [rcx] ; 488B01
0x140fd9f6f: mov rdx, rdi ; 4889FA
0x140fd9f72: call qword ptr [rax + 0x40] ; FF5040
0x140fd9f75: mov rdi, rax ; 4889C7
0x140fd9f78: test bpl, bpl ; 4084ED
0x140fd9f7b: jne 0x140fd9fb2 ; 7535
0x140fd9f7d: mov ecx, ebx ; 89D9
0x140fd9f7f: call 0x140ca1dc0 ; E83C7ECCFF
0x140fd9f84: shl al, 2 ; C0E002
0x140fd9f87: add al, 0xfc ; 04FC
0x140fd9f89: cmp al, dil ; 4038F8
0x140fd9f8c: setle cl ; 0F9EC1
0x140fd9f8f: cmp dil, 0x15 ; 4080FF15
0x140fd9f93: setl dl ; 0F9CC2
0x140fd9f96: test dl, cl ; 84CA
0x140fd9f98: jne 0x140fd9fb2 ; 7518
0x140fd9f9a: movzx ecx, dil ; 400FB6CF
0x140fd9f9e: movzx edx, al ; 0FB6D0
0x140fd9fa1: cmp dil, al ; 4038C7
0x140fd9fa4: cmovg edx, ecx ; 0F4FD1
0x140fd9fa7: cmp dl, 0x14 ; 80FA14
0x140fd9faa: mov edi, 0x14 ; BF14000000
0x140fd9faf: cmovl edi, edx ; 0F4CFA
0x140fd9fb2: movzx eax, bl ; 0FB6C3
0x140fd9fb5: mov byte ptr [rsi + rax + 8], dil ; 40887C0608
0x140fd9fba: mov al, 1 ; B001
0x140fd9fbc: add rsp, 0x28 ; 4883C428
0x140fd9fc0: pop rbx ; 5B
0x140fd9fc1: pop rbp ; 5D
0x140fd9fc2: pop rdi ; 5F
0x140fd9fc3: pop rsi ; 5E
0x140fd9fc4: ret  ; C3
```

### attribute_set_dispatcher: `0x140fd78e0` – `0x140fd8e05` (5413 B, 1372 decoded instructions)

```asm
0x140fd78e0: push rbp ; 55
0x140fd78e1: push rsi ; 56
0x140fd78e2: push rdi ; 57
0x140fd78e3: sub rsp, 0x40 ; 4883EC40
0x140fd78e7: lea rbp, [rsp + 0x40] ; 488D6C2440
0x140fd78ec: mov qword ptr [rbp - 8], 0xfffffffffffffffe ; 48C745F8FEFFFFFF
0x140fd78f4: mov rsi, r8 ; 4C89C6
0x140fd78f7: xor eax, eax ; 31C0
0x140fd78f9: cmp edx, 0x50446a6c ; 81FA6C6A4450
0x140fd78ff: jg 0x140fd7997 ; 0F8F92000000
0x140fd7905: cmp edx, 0x50446462 ; 81FA62644450
0x140fd790b: jg 0x140fd7a35 ; 0F8F24010000
0x140fd7911: cmp edx, 0x50446360 ; 81FA60634450
0x140fd7917: jg 0x140fd7b53 ; 0F8F36020000
0x140fd791d: lea r8d, [rdx - 0x50446163] ; 448D829D9EBBAF
0x140fd7924: cmp r8d, 0xb ; 4183F80B
0x140fd7928: ja 0x140fd7f33 ; 0F8705060000
0x140fd792e: lea rdx, [rip + 0xd76003] ; 488D150360D700
0x140fd7935: movsxd r8, dword ptr [rdx + r8*4] ; 4E630482
0x140fd7939: add r8, rdx ; 4901D0
0x140fd793c: jmp r8 ; 41FFE0
0x140fd793f: movsx edi, byte ptr [rcx + 0x39] ; 0FBE7939
0x140fd7943: call 0x140001ec0 ; E878A502FF
0x140fd7948: add rax, 0x28 ; 4883C028
0x140fd794c: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd794f: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7953: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7957: cmp rsi, rcx ; 4839CE
0x140fd795a: je 0x140fd7984 ; 7428
0x140fd795c: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd795f: mov rax, qword ptr [rcx] ; 488B01
0x140fd7962: mov rdx, rsi ; 4889F2
0x140fd7965: call qword ptr [rax + 0x10] ; FF5010
0x140fd7968: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd796c: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd796f: call 0x140001ec0 ; E84CA502FF
0x140fd7974: add rax, 8 ; 4883C008
0x140fd7978: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7980: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7984: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7987: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd798b: mov rcx, rax ; 4889C1
0x140fd798e: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7992: jmp 0x140fd8dfb ; E964140000
0x140fd7997: cmp edx, 0x50447265 ; 81FA65724450
0x140fd799d: jg 0x140fd7ac4 ; 0F8F21010000
0x140fd79a3: cmp edx, 0x50446d75 ; 81FA756D4450
0x140fd79a9: jg 0x140fd7bca ; 0F8F1B020000
0x140fd79af: cmp edx, 0x50446c63 ; 81FA636C4450
0x140fd79b5: jle 0x140fd7fa3 ; 0F8EE8050000
0x140fd79bb: lea r8d, [rdx - 0x50446c64] ; 448D829C93BBAF
0x140fd79c2: cmp r8d, 0x10 ; 4183F810
0x140fd79c6: ja 0x140fd80e7 ; 0F871B070000
0x140fd79cc: lea rdx, [rip + 0xd76069] ; 488D156960D700
0x140fd79d3: movsxd r8, dword ptr [rdx + r8*4] ; 4E630482
0x140fd79d7: add r8, rdx ; 4901D0
0x140fd79da: jmp r8 ; 41FFE0
0x140fd79dd: movsx edi, byte ptr [rcx + 0x3f] ; 0FBE793F
0x140fd79e1: call 0x140001ec0 ; E8DAA402FF
0x140fd79e6: add rax, 0x28 ; 4883C028
0x140fd79ea: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd79ed: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd79f1: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd79f5: cmp rsi, rcx ; 4839CE
0x140fd79f8: je 0x140fd7a22 ; 7428
0x140fd79fa: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd79fd: mov rax, qword ptr [rcx] ; 488B01
0x140fd7a00: mov rdx, rsi ; 4889F2
0x140fd7a03: call qword ptr [rax + 0x10] ; FF5010
0x140fd7a06: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7a0a: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7a0d: call 0x140001ec0 ; E8AEA402FF
0x140fd7a12: add rax, 8 ; 4883C008
0x140fd7a16: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7a1e: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7a22: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7a25: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7a29: mov rcx, rax ; 4889C1
0x140fd7a2c: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7a30: jmp 0x140fd8dfb ; E9C6130000
0x140fd7a35: cmp edx, 0x5044666a ; 81FA6A664450
0x140fd7a3b: jle 0x140fd7c4d ; 0F8E0C020000
0x140fd7a41: cmp edx, 0x50446863 ; 81FA63684450
0x140fd7a47: jg 0x140fd7d4f ; 0F8F02030000
0x140fd7a4d: add edx, 0xafbb9995 ; 81C29599BBAF
0x140fd7a53: cmp edx, 9 ; 83FA09
0x140fd7a56: ja 0x140fd8dfd ; 0F87A1130000
0x140fd7a5c: lea r8, [rip + 0xd75fb1] ; 4C8D05B15FD700
0x140fd7a63: movsxd rdx, dword ptr [r8 + rdx*4] ; 49631490
0x140fd7a67: add rdx, r8 ; 4C01C2
0x140fd7a6a: jmp rdx ; FFE2
0x140fd7a6c: movsx edi, byte ptr [rcx + 0x3a] ; 0FBE793A
0x140fd7a70: call 0x140001ec0 ; E84BA402FF
0x140fd7a75: add rax, 0x28 ; 4883C028
0x140fd7a79: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7a7c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7a80: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7a84: cmp rsi, rcx ; 4839CE
0x140fd7a87: je 0x140fd7ab1 ; 7428
0x140fd7a89: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7a8c: mov rax, qword ptr [rcx] ; 488B01
0x140fd7a8f: mov rdx, rsi ; 4889F2
0x140fd7a92: call qword ptr [rax + 0x10] ; FF5010
0x140fd7a95: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7a99: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7a9c: call 0x140001ec0 ; E81FA402FF
0x140fd7aa1: add rax, 8 ; 4883C008
0x140fd7aa5: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7aad: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7ab1: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7ab4: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7ab8: mov rcx, rax ; 4889C1
0x140fd7abb: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7abf: jmp 0x140fd8dfb ; E937130000
0x140fd7ac4: cmp edx, 0x50447462 ; 81FA62744450
0x140fd7aca: jle 0x140fd7cc7 ; 0F8EF7010000
0x140fd7ad0: cmp edx, 0x50447672 ; 81FA72764450
0x140fd7ad6: jg 0x140fd7dcb ; 0F8FEF020000
0x140fd7adc: add edx, 0xafbb8b9d ; 81C29D8BBBAF
0x140fd7ae2: cmp edx, 0xd ; 83FA0D
0x140fd7ae5: ja 0x140fd8dfd ; 0F8712130000
0x140fd7aeb: lea r8, [rip + 0xd75fd6] ; 4C8D05D65FD700
0x140fd7af2: movsxd rdx, dword ptr [r8 + rdx*4] ; 49631490
0x140fd7af6: add rdx, r8 ; 4C01C2
0x140fd7af9: jmp rdx ; FFE2
0x140fd7afb: movsx edi, byte ptr [rcx + 0x2e] ; 0FBE792E
0x140fd7aff: call 0x140001ec0 ; E8BCA302FF
0x140fd7b04: add rax, 0x28 ; 4883C028
0x140fd7b08: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7b0b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7b0f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7b13: cmp rsi, rcx ; 4839CE
0x140fd7b16: je 0x140fd7b40 ; 7428
0x140fd7b18: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7b1b: mov rax, qword ptr [rcx] ; 488B01
0x140fd7b1e: mov rdx, rsi ; 4889F2
0x140fd7b21: call qword ptr [rax + 0x10] ; FF5010
0x140fd7b24: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7b28: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7b2b: call 0x140001ec0 ; E890A302FF
0x140fd7b30: add rax, 8 ; 4883C008
0x140fd7b34: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7b3c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7b40: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7b43: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7b47: mov rcx, rax ; 4889C1
0x140fd7b4a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7b4e: jmp 0x140fd8dfb ; E9A8120000
0x140fd7b53: add edx, 0xafbb9c9f ; 81C29F9CBBAF
0x140fd7b59: cmp edx, 0x18 ; 83FA18
0x140fd7b5c: ja 0x140fd8dfd ; 0F879B120000
0x140fd7b62: lea r8, [rip + 0xd75dff] ; 4C8D05FF5DD700
0x140fd7b69: movsxd rdx, dword ptr [r8 + rdx*4] ; 49631490
0x140fd7b6d: add rdx, r8 ; 4C01C2
0x140fd7b70: jmp rdx ; FFE2
0x140fd7b72: movsx edi, byte ptr [rcx + 0x24] ; 0FBE7924
0x140fd7b76: call 0x140001ec0 ; E845A302FF
0x140fd7b7b: add rax, 0x28 ; 4883C028
0x140fd7b7f: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7b82: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7b86: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7b8a: cmp rsi, rcx ; 4839CE
0x140fd7b8d: je 0x140fd7bb7 ; 7428
0x140fd7b8f: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7b92: mov rax, qword ptr [rcx] ; 488B01
0x140fd7b95: mov rdx, rsi ; 4889F2
0x140fd7b98: call qword ptr [rax + 0x10] ; FF5010
0x140fd7b9b: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7b9f: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7ba2: call 0x140001ec0 ; E819A302FF
0x140fd7ba7: add rax, 8 ; 4883C008
0x140fd7bab: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7bb3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7bb7: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7bba: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7bbe: mov rcx, rax ; 4889C1
0x140fd7bc1: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7bc5: jmp 0x140fd8dfb ; E931120000
0x140fd7bca: cmp edx, 0x50447062 ; 81FA62704450
0x140fd7bd0: jle 0x140fd7e47 ; 0F8E71020000
0x140fd7bd6: add edx, 0xafbb8f9d ; 81C29D8FBBAF
0x140fd7bdc: cmp edx, 0x11 ; 83FA11
0x140fd7bdf: ja 0x140fd8dfd ; 0F8718120000
0x140fd7be5: lea r8, [rip + 0xd75e94] ; 4C8D05945ED700
0x140fd7bec: movsxd rdx, dword ptr [r8 + rdx*4] ; 49631490
0x140fd7bf0: add rdx, r8 ; 4C01C2
0x140fd7bf3: jmp rdx ; FFE2
0x140fd7bf5: movsx edi, byte ptr [rcx + 0x3d] ; 0FBE793D
0x140fd7bf9: call 0x140001ec0 ; E8C2A202FF
0x140fd7bfe: add rax, 0x28 ; 4883C028
0x140fd7c02: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7c05: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7c09: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7c0d: cmp rsi, rcx ; 4839CE
0x140fd7c10: je 0x140fd7c3a ; 7428
0x140fd7c12: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7c15: mov rax, qword ptr [rcx] ; 488B01
0x140fd7c18: mov rdx, rsi ; 4889F2
0x140fd7c1b: call qword ptr [rax + 0x10] ; FF5010
0x140fd7c1e: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7c22: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7c25: call 0x140001ec0 ; E896A202FF
0x140fd7c2a: add rax, 8 ; 4883C008
0x140fd7c2e: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7c36: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7c3a: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7c3d: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7c41: mov rcx, rax ; 4889C1
0x140fd7c44: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7c48: jmp 0x140fd8dfb ; E9AE110000
0x140fd7c4d: lea r8d, [rdx - 0x50446463] ; 448D829D9BBBAF
0x140fd7c54: cmp r8d, 0x11 ; 4183F811
0x140fd7c58: ja 0x140fd8083 ; 0F8725040000
0x140fd7c5e: lea rdx, [rip + 0xd75d67] ; 488D15675DD700
0x140fd7c65: movsxd r8, dword ptr [rdx + r8*4] ; 4E630482
0x140fd7c69: add r8, rdx ; 4901D0
0x140fd7c6c: jmp r8 ; 41FFE0
0x140fd7c6f: movsx edi, byte ptr [rcx + 0x29] ; 0FBE7929
0x140fd7c73: call 0x140001ec0 ; E848A202FF
0x140fd7c78: add rax, 0x28 ; 4883C028
0x140fd7c7c: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7c7f: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7c83: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7c87: cmp rsi, rcx ; 4839CE
0x140fd7c8a: je 0x140fd7cb4 ; 7428
0x140fd7c8c: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7c8f: mov rax, qword ptr [rcx] ; 488B01
0x140fd7c92: mov rdx, rsi ; 4889F2
0x140fd7c95: call qword ptr [rax + 0x10] ; FF5010
0x140fd7c98: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7c9c: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7c9f: call 0x140001ec0 ; E81CA202FF
0x140fd7ca4: add rax, 8 ; 4883C008
0x140fd7ca8: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7cb0: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7cb4: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7cb7: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7cbb: mov rcx, rax ; 4889C1
0x140fd7cbe: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7cc2: jmp 0x140fd8dfb ; E934110000
0x140fd7cc7: cmp edx, 0x5044726e ; 81FA6E724450
0x140fd7ccd: jle 0x140fd7ec3 ; 0F8EF0010000
0x140fd7cd3: cmp edx, 0x5044726f ; 81FA6F724450
0x140fd7cd9: je 0x140fd8cfb ; 0F841C100000
0x140fd7cdf: cmp edx, 0x5044736d ; 81FA6D734450
0x140fd7ce5: je 0x140fd8c4b ; 0F84600F0000
0x140fd7ceb: cmp edx, 0x50447374 ; 81FA74734450
0x140fd7cf1: jne 0x140fd8dfd ; 0F8506110000
0x140fd7cf7: movsx edi, byte ptr [rcx + 0x3b] ; 0FBE793B
0x140fd7cfb: call 0x140001ec0 ; E8C0A102FF
0x140fd7d00: add rax, 0x28 ; 4883C028
0x140fd7d04: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7d07: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7d0b: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7d0f: cmp rsi, rcx ; 4839CE
0x140fd7d12: je 0x140fd7d3c ; 7428
0x140fd7d14: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7d17: mov rax, qword ptr [rcx] ; 488B01
0x140fd7d1a: mov rdx, rsi ; 4889F2
0x140fd7d1d: call qword ptr [rax + 0x10] ; FF5010
0x140fd7d20: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7d24: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7d27: call 0x140001ec0 ; E894A102FF
0x140fd7d2c: add rax, 8 ; 4883C008
0x140fd7d30: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7d38: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7d3c: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7d3f: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7d43: mov rcx, rax ; 4889C1
0x140fd7d46: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7d4a: jmp 0x140fd8dfb ; E9AC100000
0x140fd7d4f: cmp edx, 0x50446969 ; 81FA69694450
0x140fd7d55: jg 0x140fd8013 ; 0F8FB8020000
0x140fd7d5b: cmp edx, 0x50446864 ; 81FA64684450
0x140fd7d61: je 0x140fd8b43 ; 0F84DC0D0000
0x140fd7d67: cmp edx, 0x5044686e ; 81FA6E684450
0x140fd7d6d: jne 0x140fd8dfd ; 0F858A100000
0x140fd7d73: movsx edi, byte ptr [rcx + 0x22] ; 0FBE7922
0x140fd7d77: call 0x140001ec0 ; E844A102FF
0x140fd7d7c: add rax, 0x28 ; 4883C028
0x140fd7d80: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7d83: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7d87: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7d8b: cmp rsi, rcx ; 4839CE
0x140fd7d8e: je 0x140fd7db8 ; 7428
0x140fd7d90: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7d93: mov rax, qword ptr [rcx] ; 488B01
0x140fd7d96: mov rdx, rsi ; 4889F2
0x140fd7d99: call qword ptr [rax + 0x10] ; FF5010
0x140fd7d9c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7da0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7da3: call 0x140001ec0 ; E818A102FF
0x140fd7da8: add rax, 8 ; 4883C008
0x140fd7dac: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7db4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7db8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7dbb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7dbf: mov rcx, rax ; 4889C1
0x140fd7dc2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7dc6: jmp 0x140fd8dfb ; E930100000
0x140fd7dcb: cmp edx, 0x50447673 ; 81FA73764450
0x140fd7dd1: je 0x140fd8aeb ; 0F84140D0000
0x140fd7dd7: cmp edx, 0x50447674 ; 81FA74764450
0x140fd7ddd: je 0x140fd8a3b ; 0F84580C0000
0x140fd7de3: cmp edx, 0x50447772 ; 81FA72774450
0x140fd7de9: jne 0x140fd8dfd ; 0F850E100000
0x140fd7def: movsx edi, byte ptr [rcx + 0x34] ; 0FBE7934
0x140fd7df3: call 0x140001ec0 ; E8C8A002FF
0x140fd7df8: add rax, 0x28 ; 4883C028
0x140fd7dfc: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7dff: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7e03: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7e07: cmp rsi, rcx ; 4839CE
0x140fd7e0a: je 0x140fd7e34 ; 7428
0x140fd7e0c: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7e0f: mov rax, qword ptr [rcx] ; 488B01
0x140fd7e12: mov rdx, rsi ; 4889F2
0x140fd7e15: call qword ptr [rax + 0x10] ; FF5010
0x140fd7e18: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7e1c: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7e1f: call 0x140001ec0 ; E89CA002FF
0x140fd7e24: add rax, 8 ; 4883C008
0x140fd7e28: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7e30: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7e34: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7e37: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7e3b: mov rcx, rax ; 4889C1
0x140fd7e3e: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7e42: jmp 0x140fd8dfb ; E9B40F0000
0x140fd7e47: cmp edx, 0x50446d76 ; 81FA766D4450
0x140fd7e4d: je 0x140fd8ca3 ; 0F84500E0000
0x140fd7e53: cmp edx, 0x50446e66 ; 81FA666E4450
0x140fd7e59: je 0x140fd8bf3 ; 0F84940D0000
0x140fd7e5f: cmp edx, 0x50446f6f ; 81FA6F6F4450
0x140fd7e65: jne 0x140fd8dfd ; 0F85920F0000
0x140fd7e6b: movsx edi, byte ptr [rcx + 0x2a] ; 0FBE792A
0x140fd7e6f: call 0x140001ec0 ; E84CA002FF
0x140fd7e74: add rax, 0x28 ; 4883C028
0x140fd7e78: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7e7b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7e7f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7e83: cmp rsi, rcx ; 4839CE
0x140fd7e86: je 0x140fd7eb0 ; 7428
0x140fd7e88: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7e8b: mov rax, qword ptr [rcx] ; 488B01
0x140fd7e8e: mov rdx, rsi ; 4889F2
0x140fd7e91: call qword ptr [rax + 0x10] ; FF5010
0x140fd7e94: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7e98: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7e9b: call 0x140001ec0 ; E820A002FF
0x140fd7ea0: add rax, 8 ; 4883C008
0x140fd7ea4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7eac: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7eb0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7eb3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7eb7: mov rcx, rax ; 4889C1
0x140fd7eba: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7ebe: jmp 0x140fd8dfb ; E9380F0000
0x140fd7ec3: cmp edx, 0x50447266 ; 81FA66724450
0x140fd7ec9: je 0x140fd8a93 ; 0F84C40B0000
0x140fd7ecf: cmp edx, 0x50447269 ; 81FA69724450
0x140fd7ed5: jne 0x140fd8dfd ; 0F85220F0000
0x140fd7edb: movsx edi, byte ptr [rcx + 0x30] ; 0FBE7930
0x140fd7edf: call 0x140001ec0 ; E8DC9F02FF
0x140fd7ee4: add rax, 0x28 ; 4883C028
0x140fd7ee8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7eeb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7eef: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7ef3: cmp rsi, rcx ; 4839CE
0x140fd7ef6: je 0x140fd7f20 ; 7428
0x140fd7ef8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7efb: mov rax, qword ptr [rcx] ; 488B01
0x140fd7efe: mov rdx, rsi ; 4889F2
0x140fd7f01: call qword ptr [rax + 0x10] ; FF5010
0x140fd7f04: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7f08: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7f0b: call 0x140001ec0 ; E8B09F02FF
0x140fd7f10: add rax, 8 ; 4883C008
0x140fd7f14: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7f1c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7f20: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7f23: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7f27: mov rcx, rax ; 4889C1
0x140fd7f2a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7f2e: jmp 0x140fd8dfb ; E9C80E0000
0x140fd7f33: cmp edx, 0x5044626c ; 81FA6C624450
0x140fd7f39: je 0x140fd8da8 ; 0F84690E0000
0x140fd7f3f: cmp edx, 0x50446272 ; 81FA72624450
0x140fd7f45: jne 0x140fd8dfd ; 0F85B20E0000
0x140fd7f4b: movsx edi, byte ptr [rcx + 0x42] ; 0FBE7942
0x140fd7f4f: call 0x140001ec0 ; E86C9F02FF
0x140fd7f54: add rax, 0x28 ; 4883C028
0x140fd7f58: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7f5b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7f5f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7f63: cmp rsi, rcx ; 4839CE
0x140fd7f66: je 0x140fd7f90 ; 7428
0x140fd7f68: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7f6b: mov rax, qword ptr [rcx] ; 488B01
0x140fd7f6e: mov rdx, rsi ; 4889F2
0x140fd7f71: call qword ptr [rax + 0x10] ; FF5010
0x140fd7f74: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7f78: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7f7b: call 0x140001ec0 ; E8409F02FF
0x140fd7f80: add rax, 8 ; 4883C008
0x140fd7f84: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7f8c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7f90: mov r8, qword ptr [rax] ; 4C8B00
0x140fd7f93: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd7f97: mov rcx, rax ; 4889C1
0x140fd7f9a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd7f9e: jmp 0x140fd8dfb ; E9580E0000
0x140fd7fa3: cmp edx, 0x50446a6d ; 81FA6D6A4450
0x140fd7fa9: je 0x140fd8d53 ; 0F84A40D0000
0x140fd7faf: cmp edx, 0x50446b63 ; 81FA636B4450
0x140fd7fb5: jne 0x140fd8dfd ; 0F85420E0000
0x140fd7fbb: movsx edi, byte ptr [rcx + 0x26] ; 0FBE7926
0x140fd7fbf: call 0x140001ec0 ; E8FC9E02FF
0x140fd7fc4: add rax, 0x28 ; 4883C028
0x140fd7fc8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd7fcb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd7fcf: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd7fd3: cmp rsi, rcx ; 4839CE
0x140fd7fd6: je 0x140fd8000 ; 7428
0x140fd7fd8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd7fdb: mov rax, qword ptr [rcx] ; 488B01
0x140fd7fde: mov rdx, rsi ; 4889F2
0x140fd7fe1: call qword ptr [rax + 0x10] ; FF5010
0x140fd7fe4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd7fe8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd7feb: call 0x140001ec0 ; E8D09E02FF
0x140fd7ff0: add rax, 8 ; 4883C008
0x140fd7ff4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd7ffc: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8000: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8003: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8007: mov rcx, rax ; 4889C1
0x140fd800a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd800e: jmp 0x140fd8dfb ; E9E80D0000
0x140fd8013: cmp edx, 0x5044696a ; 81FA6A694450
0x140fd8019: je 0x140fd8b9b ; 0F847C0B0000
0x140fd801f: cmp edx, 0x5044696d ; 81FA6D694450
0x140fd8025: jne 0x140fd8dfd ; 0F85D20D0000
0x140fd802b: movsx edi, byte ptr [rcx + 0x46] ; 0FBE7946
0x140fd802f: call 0x140001ec0 ; E88C9E02FF
0x140fd8034: add rax, 0x28 ; 4883C028
0x140fd8038: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd803b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd803f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8043: cmp rsi, rcx ; 4839CE
0x140fd8046: je 0x140fd8070 ; 7428
0x140fd8048: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd804b: mov rax, qword ptr [rcx] ; 488B01
0x140fd804e: mov rdx, rsi ; 4889F2
0x140fd8051: call qword ptr [rax + 0x10] ; FF5010
0x140fd8054: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8058: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd805b: call 0x140001ec0 ; E8609E02FF
0x140fd8060: add rax, 8 ; 4883C008
0x140fd8064: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd806c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8070: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8073: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8077: mov rcx, rax ; 4889C1
0x140fd807a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd807e: jmp 0x140fd8dfb ; E9780D0000
0x140fd8083: cmp edx, 0x50446563 ; 81FA63654450
0x140fd8089: jne 0x140fd8dfd ; 0F856E0D0000
0x140fd808f: movsx edi, byte ptr [rcx + 0x36] ; 0FBE7936
0x140fd8093: call 0x140001ec0 ; E8289E02FF
0x140fd8098: add rax, 0x28 ; 4883C028
0x140fd809c: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd809f: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd80a3: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd80a7: cmp rsi, rcx ; 4839CE
0x140fd80aa: je 0x140fd80d4 ; 7428
0x140fd80ac: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd80af: mov rax, qword ptr [rcx] ; 488B01
0x140fd80b2: mov rdx, rsi ; 4889F2
0x140fd80b5: call qword ptr [rax + 0x10] ; FF5010
0x140fd80b8: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd80bc: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd80bf: call 0x140001ec0 ; E8FC9D02FF
0x140fd80c4: add rax, 8 ; 4883C008
0x140fd80c8: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd80d0: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd80d4: mov r8, qword ptr [rax] ; 4C8B00
0x140fd80d7: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd80db: mov rcx, rax ; 4889C1
0x140fd80de: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd80e2: jmp 0x140fd8dfb ; E9140D0000
0x140fd80e7: cmp edx, 0x50446d72 ; 81FA726D4450
0x140fd80ed: jne 0x140fd8dfd ; 0F850A0D0000
0x140fd80f3: movsx edi, byte ptr [rcx + 0x1c] ; 0FBE791C
0x140fd80f7: call 0x140001ec0 ; E8C49D02FF
0x140fd80fc: add rax, 0x28 ; 4883C028
0x140fd8100: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8103: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8107: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd810b: cmp rsi, rcx ; 4839CE
0x140fd810e: je 0x140fd8138 ; 7428
0x140fd8110: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8113: mov rax, qword ptr [rcx] ; 488B01
0x140fd8116: mov rdx, rsi ; 4889F2
0x140fd8119: call qword ptr [rax + 0x10] ; FF5010
0x140fd811c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8120: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8123: call 0x140001ec0 ; E8989D02FF
0x140fd8128: add rax, 8 ; 4883C008
0x140fd812c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8134: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8138: mov r8, qword ptr [rax] ; 4C8B00
0x140fd813b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd813f: mov rcx, rax ; 4889C1
0x140fd8142: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8146: jmp 0x140fd8dfb ; E9B00C0000
0x140fd814b: movsx edi, byte ptr [rcx + 0x4a] ; 0FBE794A
0x140fd814f: call 0x140001ec0 ; E86C9D02FF
0x140fd8154: add rax, 0x28 ; 4883C028
0x140fd8158: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd815b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd815f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8163: cmp rsi, rcx ; 4839CE
0x140fd8166: je 0x140fd8190 ; 7428
0x140fd8168: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd816b: mov rax, qword ptr [rcx] ; 488B01
0x140fd816e: mov rdx, rsi ; 4889F2
0x140fd8171: call qword ptr [rax + 0x10] ; FF5010
0x140fd8174: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8178: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd817b: call 0x140001ec0 ; E8409D02FF
0x140fd8180: add rax, 8 ; 4883C008
0x140fd8184: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd818c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8190: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8193: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8197: mov rcx, rax ; 4889C1
0x140fd819a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd819e: jmp 0x140fd8dfb ; E9580C0000
0x140fd81a3: movsx edi, byte ptr [rcx + 0x18] ; 0FBE7918
0x140fd81a7: call 0x140001ec0 ; E8149D02FF
0x140fd81ac: add rax, 0x28 ; 4883C028
0x140fd81b0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd81b3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd81b7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd81bb: cmp rsi, rcx ; 4839CE
0x140fd81be: je 0x140fd81e8 ; 7428
0x140fd81c0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd81c3: mov rax, qword ptr [rcx] ; 488B01
0x140fd81c6: mov rdx, rsi ; 4889F2
0x140fd81c9: call qword ptr [rax + 0x10] ; FF5010
0x140fd81cc: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd81d0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd81d3: call 0x140001ec0 ; E8E89C02FF
0x140fd81d8: add rax, 8 ; 4883C008
0x140fd81dc: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd81e4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd81e8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd81eb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd81ef: mov rcx, rax ; 4889C1
0x140fd81f2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd81f6: jmp 0x140fd8dfb ; E9000C0000
0x140fd81fb: movsx edi, byte ptr [rcx + 0x40] ; 0FBE7940
0x140fd81ff: call 0x140001ec0 ; E8BC9C02FF
0x140fd8204: add rax, 0x28 ; 4883C028
0x140fd8208: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd820b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd820f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8213: cmp rsi, rcx ; 4839CE
0x140fd8216: je 0x140fd8240 ; 7428
0x140fd8218: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd821b: mov rax, qword ptr [rcx] ; 488B01
0x140fd821e: mov rdx, rsi ; 4889F2
0x140fd8221: call qword ptr [rax + 0x10] ; FF5010
0x140fd8224: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8228: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd822b: call 0x140001ec0 ; E8909C02FF
0x140fd8230: add rax, 8 ; 4883C008
0x140fd8234: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd823c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8240: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8243: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8247: mov rcx, rax ; 4889C1
0x140fd824a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd824e: jmp 0x140fd8dfb ; E9A80B0000
0x140fd8253: movsx edi, byte ptr [rcx + 0x28] ; 0FBE7928
0x140fd8257: call 0x140001ec0 ; E8649C02FF
0x140fd825c: add rax, 0x28 ; 4883C028
0x140fd8260: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8263: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8267: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd826b: cmp rsi, rcx ; 4839CE
0x140fd826e: je 0x140fd8298 ; 7428
0x140fd8270: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8273: mov rax, qword ptr [rcx] ; 488B01
0x140fd8276: mov rdx, rsi ; 4889F2
0x140fd8279: call qword ptr [rax + 0x10] ; FF5010
0x140fd827c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8280: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8283: call 0x140001ec0 ; E8389C02FF
0x140fd8288: add rax, 8 ; 4883C008
0x140fd828c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8294: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8298: mov r8, qword ptr [rax] ; 4C8B00
0x140fd829b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd829f: mov rcx, rax ; 4889C1
0x140fd82a2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd82a6: jmp 0x140fd8dfb ; E9500B0000
0x140fd82ab: movsx edi, byte ptr [rcx + 0x23] ; 0FBE7923
0x140fd82af: call 0x140001ec0 ; E80C9C02FF
0x140fd82b4: add rax, 0x28 ; 4883C028
0x140fd82b8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd82bb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd82bf: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd82c3: cmp rsi, rcx ; 4839CE
0x140fd82c6: je 0x140fd82f0 ; 7428
0x140fd82c8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd82cb: mov rax, qword ptr [rcx] ; 488B01
0x140fd82ce: mov rdx, rsi ; 4889F2
0x140fd82d1: call qword ptr [rax + 0x10] ; FF5010
0x140fd82d4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd82d8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd82db: call 0x140001ec0 ; E8E09B02FF
0x140fd82e0: add rax, 8 ; 4883C008
0x140fd82e4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd82ec: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd82f0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd82f3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd82f7: mov rcx, rax ; 4889C1
0x140fd82fa: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd82fe: jmp 0x140fd8dfb ; E9F80A0000
0x140fd8303: movsx edi, byte ptr [rcx + 0x44] ; 0FBE7944
0x140fd8307: call 0x140001ec0 ; E8B49B02FF
0x140fd830c: add rax, 0x28 ; 4883C028
0x140fd8310: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8313: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8317: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd831b: cmp rsi, rcx ; 4839CE
0x140fd831e: je 0x140fd8348 ; 7428
0x140fd8320: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8323: mov rax, qword ptr [rcx] ; 488B01
0x140fd8326: mov rdx, rsi ; 4889F2
0x140fd8329: call qword ptr [rax + 0x10] ; FF5010
0x140fd832c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8330: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8333: call 0x140001ec0 ; E8889B02FF
0x140fd8338: add rax, 8 ; 4883C008
0x140fd833c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8344: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8348: mov r8, qword ptr [rax] ; 4C8B00
0x140fd834b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd834f: mov rcx, rax ; 4889C1
0x140fd8352: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8356: jmp 0x140fd8dfb ; E9A00A0000
0x140fd835b: movsx edi, byte ptr [rcx + 0x45] ; 0FBE7945
0x140fd835f: call 0x140001ec0 ; E85C9B02FF
0x140fd8364: add rax, 0x28 ; 4883C028
0x140fd8368: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd836b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd836f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8373: cmp rsi, rcx ; 4839CE
0x140fd8376: je 0x140fd83a0 ; 7428
0x140fd8378: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd837b: mov rax, qword ptr [rcx] ; 488B01
0x140fd837e: mov rdx, rsi ; 4889F2
0x140fd8381: call qword ptr [rax + 0x10] ; FF5010
0x140fd8384: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8388: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd838b: call 0x140001ec0 ; E8309B02FF
0x140fd8390: add rax, 8 ; 4883C008
0x140fd8394: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd839c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd83a0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd83a3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd83a7: mov rcx, rax ; 4889C1
0x140fd83aa: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd83ae: jmp 0x140fd8dfb ; E9480A0000
0x140fd83b3: movsx edi, byte ptr [rcx + 0x17] ; 0FBE7917
0x140fd83b7: call 0x140001ec0 ; E8049B02FF
0x140fd83bc: add rax, 0x28 ; 4883C028
0x140fd83c0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd83c3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd83c7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd83cb: cmp rsi, rcx ; 4839CE
0x140fd83ce: je 0x140fd83f8 ; 7428
0x140fd83d0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd83d3: mov rax, qword ptr [rcx] ; 488B01
0x140fd83d6: mov rdx, rsi ; 4889F2
0x140fd83d9: call qword ptr [rax + 0x10] ; FF5010
0x140fd83dc: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd83e0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd83e3: call 0x140001ec0 ; E8D89A02FF
0x140fd83e8: add rax, 8 ; 4883C008
0x140fd83ec: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd83f4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd83f8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd83fb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd83ff: mov rcx, rax ; 4889C1
0x140fd8402: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8406: jmp 0x140fd8dfb ; E9F0090000
0x140fd840b: movsx edi, byte ptr [rcx + 0x4c] ; 0FBE794C
0x140fd840f: call 0x140001ec0 ; E8AC9A02FF
0x140fd8414: add rax, 0x28 ; 4883C028
0x140fd8418: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd841b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd841f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8423: cmp rsi, rcx ; 4839CE
0x140fd8426: je 0x140fd8450 ; 7428
0x140fd8428: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd842b: mov rax, qword ptr [rcx] ; 488B01
0x140fd842e: mov rdx, rsi ; 4889F2
0x140fd8431: call qword ptr [rax + 0x10] ; FF5010
0x140fd8434: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8438: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd843b: call 0x140001ec0 ; E8809A02FF
0x140fd8440: add rax, 8 ; 4883C008
0x140fd8444: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd844c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8450: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8453: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8457: mov rcx, rax ; 4889C1
0x140fd845a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd845e: jmp 0x140fd8dfb ; E998090000
0x140fd8463: movsx edi, byte ptr [rcx + 0x4b] ; 0FBE794B
0x140fd8467: call 0x140001ec0 ; E8549A02FF
0x140fd846c: add rax, 0x28 ; 4883C028
0x140fd8470: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8473: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8477: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd847b: cmp rsi, rcx ; 4839CE
0x140fd847e: je 0x140fd84a8 ; 7428
0x140fd8480: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8483: mov rax, qword ptr [rcx] ; 488B01
0x140fd8486: mov rdx, rsi ; 4889F2
0x140fd8489: call qword ptr [rax + 0x10] ; FF5010
0x140fd848c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8490: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8493: call 0x140001ec0 ; E8289A02FF
0x140fd8498: add rax, 8 ; 4883C008
0x140fd849c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd84a4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd84a8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd84ab: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd84af: mov rcx, rax ; 4889C1
0x140fd84b2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd84b6: jmp 0x140fd8dfb ; E940090000
0x140fd84bb: movsx edi, byte ptr [rcx + 0x32] ; 0FBE7932
0x140fd84bf: call 0x140001ec0 ; E8FC9902FF
0x140fd84c4: add rax, 0x28 ; 4883C028
0x140fd84c8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd84cb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd84cf: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd84d3: cmp rsi, rcx ; 4839CE
0x140fd84d6: je 0x140fd8500 ; 7428
0x140fd84d8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd84db: mov rax, qword ptr [rcx] ; 488B01
0x140fd84de: mov rdx, rsi ; 4889F2
0x140fd84e1: call qword ptr [rax + 0x10] ; FF5010
0x140fd84e4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd84e8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd84eb: call 0x140001ec0 ; E8D09902FF
0x140fd84f0: add rax, 8 ; 4883C008
0x140fd84f4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd84fc: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8500: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8503: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8507: mov rcx, rax ; 4889C1
0x140fd850a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd850e: jmp 0x140fd8dfb ; E9E8080000
0x140fd8513: movsx edi, byte ptr [rcx + 0x25] ; 0FBE7925
0x140fd8517: call 0x140001ec0 ; E8A49902FF
0x140fd851c: add rax, 0x28 ; 4883C028
0x140fd8520: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8523: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8527: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd852b: cmp rsi, rcx ; 4839CE
0x140fd852e: je 0x140fd8558 ; 7428
0x140fd8530: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8533: mov rax, qword ptr [rcx] ; 488B01
0x140fd8536: mov rdx, rsi ; 4889F2
0x140fd8539: call qword ptr [rax + 0x10] ; FF5010
0x140fd853c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8540: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8543: call 0x140001ec0 ; E8789902FF
0x140fd8548: add rax, 8 ; 4883C008
0x140fd854c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8554: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8558: mov r8, qword ptr [rax] ; 4C8B00
0x140fd855b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd855f: mov rcx, rax ; 4889C1
0x140fd8562: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8566: jmp 0x140fd8dfb ; E990080000
0x140fd856b: movsx edi, byte ptr [rcx + 0x43] ; 0FBE7943
0x140fd856f: call 0x140001ec0 ; E84C9902FF
0x140fd8574: add rax, 0x28 ; 4883C028
0x140fd8578: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd857b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd857f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8583: cmp rsi, rcx ; 4839CE
0x140fd8586: je 0x140fd85b0 ; 7428
0x140fd8588: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd858b: mov rax, qword ptr [rcx] ; 488B01
0x140fd858e: mov rdx, rsi ; 4889F2
0x140fd8591: call qword ptr [rax + 0x10] ; FF5010
0x140fd8594: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8598: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd859b: call 0x140001ec0 ; E8209902FF
0x140fd85a0: add rax, 8 ; 4883C008
0x140fd85a4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd85ac: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd85b0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd85b3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd85b7: mov rcx, rax ; 4889C1
0x140fd85ba: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd85be: jmp 0x140fd8dfb ; E938080000
0x140fd85c3: movsx edi, byte ptr [rcx + 0x19] ; 0FBE7919
0x140fd85c7: call 0x140001ec0 ; E8F49802FF
0x140fd85cc: add rax, 0x28 ; 4883C028
0x140fd85d0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd85d3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd85d7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd85db: cmp rsi, rcx ; 4839CE
0x140fd85de: je 0x140fd8608 ; 7428
0x140fd85e0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd85e3: mov rax, qword ptr [rcx] ; 488B01
0x140fd85e6: mov rdx, rsi ; 4889F2
0x140fd85e9: call qword ptr [rax + 0x10] ; FF5010
0x140fd85ec: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd85f0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd85f3: call 0x140001ec0 ; E8C89802FF
0x140fd85f8: add rax, 8 ; 4883C008
0x140fd85fc: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8604: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8608: mov r8, qword ptr [rax] ; 4C8B00
0x140fd860b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd860f: mov rcx, rax ; 4889C1
0x140fd8612: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8616: jmp 0x140fd8dfb ; E9E0070000
0x140fd861b: movsx edi, byte ptr [rcx + 0x1b] ; 0FBE791B
0x140fd861f: call 0x140001ec0 ; E89C9802FF
0x140fd8624: add rax, 0x28 ; 4883C028
0x140fd8628: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd862b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd862f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8633: cmp rsi, rcx ; 4839CE
0x140fd8636: je 0x140fd8660 ; 7428
0x140fd8638: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd863b: mov rax, qword ptr [rcx] ; 488B01
0x140fd863e: mov rdx, rsi ; 4889F2
0x140fd8641: call qword ptr [rax + 0x10] ; FF5010
0x140fd8644: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8648: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd864b: call 0x140001ec0 ; E8709802FF
0x140fd8650: add rax, 8 ; 4883C008
0x140fd8654: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd865c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8660: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8663: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8667: mov rcx, rax ; 4889C1
0x140fd866a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd866e: jmp 0x140fd8dfb ; E988070000
0x140fd8673: movsx edi, byte ptr [rcx + 0x31] ; 0FBE7931
0x140fd8677: call 0x140001ec0 ; E8449802FF
0x140fd867c: add rax, 0x28 ; 4883C028
0x140fd8680: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8683: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8687: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd868b: cmp rsi, rcx ; 4839CE
0x140fd868e: je 0x140fd86b8 ; 7428
0x140fd8690: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8693: mov rax, qword ptr [rcx] ; 488B01
0x140fd8696: mov rdx, rsi ; 4889F2
0x140fd8699: call qword ptr [rax + 0x10] ; FF5010
0x140fd869c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd86a0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd86a3: call 0x140001ec0 ; E8189802FF
0x140fd86a8: add rax, 8 ; 4883C008
0x140fd86ac: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd86b4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd86b8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd86bb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd86bf: mov rcx, rax ; 4889C1
0x140fd86c2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd86c6: jmp 0x140fd8dfb ; E930070000
0x140fd86cb: movsx edi, byte ptr [rcx + 0x1e] ; 0FBE791E
0x140fd86cf: call 0x140001ec0 ; E8EC9702FF
0x140fd86d4: add rax, 0x28 ; 4883C028
0x140fd86d8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd86db: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd86df: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd86e3: cmp rsi, rcx ; 4839CE
0x140fd86e6: je 0x140fd8710 ; 7428
0x140fd86e8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd86eb: mov rax, qword ptr [rcx] ; 488B01
0x140fd86ee: mov rdx, rsi ; 4889F2
0x140fd86f1: call qword ptr [rax + 0x10] ; FF5010
0x140fd86f4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd86f8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd86fb: call 0x140001ec0 ; E8C09702FF
0x140fd8700: add rax, 8 ; 4883C008
0x140fd8704: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd870c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8710: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8713: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8717: mov rcx, rax ; 4889C1
0x140fd871a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd871e: jmp 0x140fd8dfb ; E9D8060000
0x140fd8723: movsx edi, byte ptr [rcx + 0x2d] ; 0FBE792D
0x140fd8727: call 0x140001ec0 ; E8949702FF
0x140fd872c: add rax, 0x28 ; 4883C028
0x140fd8730: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8733: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8737: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd873b: cmp rsi, rcx ; 4839CE
0x140fd873e: je 0x140fd8768 ; 7428
0x140fd8740: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8743: mov rax, qword ptr [rcx] ; 488B01
0x140fd8746: mov rdx, rsi ; 4889F2
0x140fd8749: call qword ptr [rax + 0x10] ; FF5010
0x140fd874c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8750: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8753: call 0x140001ec0 ; E8689702FF
0x140fd8758: add rax, 8 ; 4883C008
0x140fd875c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8764: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8768: mov r8, qword ptr [rax] ; 4C8B00
0x140fd876b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd876f: mov rcx, rax ; 4889C1
0x140fd8772: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8776: jmp 0x140fd8dfb ; E980060000
0x140fd877b: movsx edi, byte ptr [rcx + 0x2f] ; 0FBE792F
0x140fd877f: call 0x140001ec0 ; E83C9702FF
0x140fd8784: add rax, 0x28 ; 4883C028
0x140fd8788: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd878b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd878f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8793: cmp rsi, rcx ; 4839CE
0x140fd8796: je 0x140fd87c0 ; 7428
0x140fd8798: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd879b: mov rax, qword ptr [rcx] ; 488B01
0x140fd879e: mov rdx, rsi ; 4889F2
0x140fd87a1: call qword ptr [rax + 0x10] ; FF5010
0x140fd87a4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd87a8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd87ab: call 0x140001ec0 ; E8109702FF
0x140fd87b0: add rax, 8 ; 4883C008
0x140fd87b4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd87bc: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd87c0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd87c3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd87c7: mov rcx, rax ; 4889C1
0x140fd87ca: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd87ce: jmp 0x140fd8dfb ; E928060000
0x140fd87d3: movsx edi, byte ptr [rcx + 0x1f] ; 0FBE791F
0x140fd87d7: call 0x140001ec0 ; E8E49602FF
0x140fd87dc: add rax, 0x28 ; 4883C028
0x140fd87e0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd87e3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd87e7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd87eb: cmp rsi, rcx ; 4839CE
0x140fd87ee: je 0x140fd8818 ; 7428
0x140fd87f0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd87f3: mov rax, qword ptr [rcx] ; 488B01
0x140fd87f6: mov rdx, rsi ; 4889F2
0x140fd87f9: call qword ptr [rax + 0x10] ; FF5010
0x140fd87fc: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8800: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8803: call 0x140001ec0 ; E8B89602FF
0x140fd8808: add rax, 8 ; 4883C008
0x140fd880c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8814: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8818: mov r8, qword ptr [rax] ; 4C8B00
0x140fd881b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd881f: mov rcx, rax ; 4889C1
0x140fd8822: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8826: jmp 0x140fd8dfb ; E9D0050000
0x140fd882b: movsx edi, byte ptr [rcx + 0x35] ; 0FBE7935
0x140fd882f: call 0x140001ec0 ; E88C9602FF
0x140fd8834: add rax, 0x28 ; 4883C028
0x140fd8838: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd883b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd883f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8843: cmp rsi, rcx ; 4839CE
0x140fd8846: je 0x140fd8870 ; 7428
0x140fd8848: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd884b: mov rax, qword ptr [rcx] ; 488B01
0x140fd884e: mov rdx, rsi ; 4889F2
0x140fd8851: call qword ptr [rax + 0x10] ; FF5010
0x140fd8854: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8858: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd885b: call 0x140001ec0 ; E8609602FF
0x140fd8860: add rax, 8 ; 4883C008
0x140fd8864: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd886c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8870: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8873: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8877: mov rcx, rax ; 4889C1
0x140fd887a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd887e: jmp 0x140fd8dfb ; E978050000
0x140fd8883: movsx edi, byte ptr [rcx + 0x2b] ; 0FBE792B
0x140fd8887: call 0x140001ec0 ; E8349602FF
0x140fd888c: add rax, 0x28 ; 4883C028
0x140fd8890: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8893: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8897: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd889b: cmp rsi, rcx ; 4839CE
0x140fd889e: je 0x140fd88c8 ; 7428
0x140fd88a0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd88a3: mov rax, qword ptr [rcx] ; 488B01
0x140fd88a6: mov rdx, rsi ; 4889F2
0x140fd88a9: call qword ptr [rax + 0x10] ; FF5010
0x140fd88ac: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd88b0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd88b3: call 0x140001ec0 ; E8089602FF
0x140fd88b8: add rax, 8 ; 4883C008
0x140fd88bc: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd88c4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd88c8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd88cb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd88cf: mov rcx, rax ; 4889C1
0x140fd88d2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd88d6: jmp 0x140fd8dfb ; E920050000
0x140fd88db: movsx edi, byte ptr [rcx + 0x20] ; 0FBE7920
0x140fd88df: call 0x140001ec0 ; E8DC9502FF
0x140fd88e4: add rax, 0x28 ; 4883C028
0x140fd88e8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd88eb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd88ef: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd88f3: cmp rsi, rcx ; 4839CE
0x140fd88f6: je 0x140fd8920 ; 7428
0x140fd88f8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd88fb: mov rax, qword ptr [rcx] ; 488B01
0x140fd88fe: mov rdx, rsi ; 4889F2
0x140fd8901: call qword ptr [rax + 0x10] ; FF5010
0x140fd8904: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8908: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd890b: call 0x140001ec0 ; E8B09502FF
0x140fd8910: add rax, 8 ; 4883C008
0x140fd8914: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd891c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8920: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8923: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8927: mov rcx, rax ; 4889C1
0x140fd892a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd892e: jmp 0x140fd8dfb ; E9C8040000
0x140fd8933: movsx edi, byte ptr [rcx + 0x27] ; 0FBE7927
0x140fd8937: call 0x140001ec0 ; E8849502FF
0x140fd893c: add rax, 0x28 ; 4883C028
0x140fd8940: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8943: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8947: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd894b: cmp rsi, rcx ; 4839CE
0x140fd894e: je 0x140fd8978 ; 7428
0x140fd8950: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8953: mov rax, qword ptr [rcx] ; 488B01
0x140fd8956: mov rdx, rsi ; 4889F2
0x140fd8959: call qword ptr [rax + 0x10] ; FF5010
0x140fd895c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8960: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8963: call 0x140001ec0 ; E8589502FF
0x140fd8968: add rax, 8 ; 4883C008
0x140fd896c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8974: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8978: mov r8, qword ptr [rax] ; 4C8B00
0x140fd897b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd897f: mov rcx, rax ; 4889C1
0x140fd8982: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8986: jmp 0x140fd8dfb ; E970040000
0x140fd898b: movsx edi, byte ptr [rcx + 0x33] ; 0FBE7933
0x140fd898f: call 0x140001ec0 ; E82C9502FF
0x140fd8994: add rax, 0x28 ; 4883C028
0x140fd8998: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd899b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd899f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd89a3: cmp rsi, rcx ; 4839CE
0x140fd89a6: je 0x140fd89d0 ; 7428
0x140fd89a8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd89ab: mov rax, qword ptr [rcx] ; 488B01
0x140fd89ae: mov rdx, rsi ; 4889F2
0x140fd89b1: call qword ptr [rax + 0x10] ; FF5010
0x140fd89b4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd89b8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd89bb: call 0x140001ec0 ; E8009502FF
0x140fd89c0: add rax, 8 ; 4883C008
0x140fd89c4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd89cc: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd89d0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd89d3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd89d7: mov rcx, rax ; 4889C1
0x140fd89da: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd89de: jmp 0x140fd8dfb ; E918040000
0x140fd89e3: movsx edi, byte ptr [rcx + 0x38] ; 0FBE7938
0x140fd89e7: call 0x140001ec0 ; E8D49402FF
0x140fd89ec: add rax, 0x28 ; 4883C028
0x140fd89f0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd89f3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd89f7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd89fb: cmp rsi, rcx ; 4839CE
0x140fd89fe: je 0x140fd8a28 ; 7428
0x140fd8a00: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8a03: mov rax, qword ptr [rcx] ; 488B01
0x140fd8a06: mov rdx, rsi ; 4889F2
0x140fd8a09: call qword ptr [rax + 0x10] ; FF5010
0x140fd8a0c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8a10: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8a13: call 0x140001ec0 ; E8A89402FF
0x140fd8a18: add rax, 8 ; 4883C008
0x140fd8a1c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8a24: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8a28: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8a2b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8a2f: mov rcx, rax ; 4889C1
0x140fd8a32: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8a36: jmp 0x140fd8dfb ; E9C0030000
0x140fd8a3b: movsx edi, byte ptr [rcx + 0x48] ; 0FBE7948
0x140fd8a3f: call 0x140001ec0 ; E87C9402FF
0x140fd8a44: add rax, 0x28 ; 4883C028
0x140fd8a48: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8a4b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8a4f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8a53: cmp rsi, rcx ; 4839CE
0x140fd8a56: je 0x140fd8a80 ; 7428
0x140fd8a58: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8a5b: mov rax, qword ptr [rcx] ; 488B01
0x140fd8a5e: mov rdx, rsi ; 4889F2
0x140fd8a61: call qword ptr [rax + 0x10] ; FF5010
0x140fd8a64: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8a68: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8a6b: call 0x140001ec0 ; E8509402FF
0x140fd8a70: add rax, 8 ; 4883C008
0x140fd8a74: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8a7c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8a80: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8a83: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8a87: mov rcx, rax ; 4889C1
0x140fd8a8a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8a8e: jmp 0x140fd8dfb ; E968030000
0x140fd8a93: movsx edi, byte ptr [rcx + 0x2c] ; 0FBE792C
0x140fd8a97: call 0x140001ec0 ; E8249402FF
0x140fd8a9c: add rax, 0x28 ; 4883C028
0x140fd8aa0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8aa3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8aa7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8aab: cmp rsi, rcx ; 4839CE
0x140fd8aae: je 0x140fd8ad8 ; 7428
0x140fd8ab0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8ab3: mov rax, qword ptr [rcx] ; 488B01
0x140fd8ab6: mov rdx, rsi ; 4889F2
0x140fd8ab9: call qword ptr [rax + 0x10] ; FF5010
0x140fd8abc: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8ac0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8ac3: call 0x140001ec0 ; E8F89302FF
0x140fd8ac8: add rax, 8 ; 4883C008
0x140fd8acc: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8ad4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8ad8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8adb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8adf: mov rcx, rax ; 4889C1
0x140fd8ae2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8ae6: jmp 0x140fd8dfb ; E910030000
0x140fd8aeb: movsx edi, byte ptr [rcx + 0x21] ; 0FBE7921
0x140fd8aef: call 0x140001ec0 ; E8CC9302FF
0x140fd8af4: add rax, 0x28 ; 4883C028
0x140fd8af8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8afb: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8aff: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8b03: cmp rsi, rcx ; 4839CE
0x140fd8b06: je 0x140fd8b30 ; 7428
0x140fd8b08: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8b0b: mov rax, qword ptr [rcx] ; 488B01
0x140fd8b0e: mov rdx, rsi ; 4889F2
0x140fd8b11: call qword ptr [rax + 0x10] ; FF5010
0x140fd8b14: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8b18: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8b1b: call 0x140001ec0 ; E8A09302FF
0x140fd8b20: add rax, 8 ; 4883C008
0x140fd8b24: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8b2c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8b30: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8b33: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8b37: mov rcx, rax ; 4889C1
0x140fd8b3a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8b3e: jmp 0x140fd8dfb ; E9B8020000
0x140fd8b43: movsx edi, byte ptr [rcx + 0x1a] ; 0FBE791A
0x140fd8b47: call 0x140001ec0 ; E8749302FF
0x140fd8b4c: add rax, 0x28 ; 4883C028
0x140fd8b50: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8b53: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8b57: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8b5b: cmp rsi, rcx ; 4839CE
0x140fd8b5e: je 0x140fd8b88 ; 7428
0x140fd8b60: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8b63: mov rax, qword ptr [rcx] ; 488B01
0x140fd8b66: mov rdx, rsi ; 4889F2
0x140fd8b69: call qword ptr [rax + 0x10] ; FF5010
0x140fd8b6c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8b70: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8b73: call 0x140001ec0 ; E8489302FF
0x140fd8b78: add rax, 8 ; 4883C008
0x140fd8b7c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8b84: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8b88: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8b8b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8b8f: mov rcx, rax ; 4889C1
0x140fd8b92: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8b96: jmp 0x140fd8dfb ; E960020000
0x140fd8b9b: movsx edi, byte ptr [rcx + 0x47] ; 0FBE7947
0x140fd8b9f: call 0x140001ec0 ; E81C9302FF
0x140fd8ba4: add rax, 0x28 ; 4883C028
0x140fd8ba8: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8bab: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8baf: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8bb3: cmp rsi, rcx ; 4839CE
0x140fd8bb6: je 0x140fd8be0 ; 7428
0x140fd8bb8: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8bbb: mov rax, qword ptr [rcx] ; 488B01
0x140fd8bbe: mov rdx, rsi ; 4889F2
0x140fd8bc1: call qword ptr [rax + 0x10] ; FF5010
0x140fd8bc4: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8bc8: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8bcb: call 0x140001ec0 ; E8F09202FF
0x140fd8bd0: add rax, 8 ; 4883C008
0x140fd8bd4: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8bdc: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8be0: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8be3: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8be7: mov rcx, rax ; 4889C1
0x140fd8bea: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8bee: jmp 0x140fd8dfb ; E908020000
0x140fd8bf3: movsx edi, byte ptr [rcx + 0x49] ; 0FBE7949
0x140fd8bf7: call 0x140001ec0 ; E8C49202FF
0x140fd8bfc: add rax, 0x28 ; 4883C028
0x140fd8c00: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8c03: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8c07: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8c0b: cmp rsi, rcx ; 4839CE
0x140fd8c0e: je 0x140fd8c38 ; 7428
0x140fd8c10: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8c13: mov rax, qword ptr [rcx] ; 488B01
0x140fd8c16: mov rdx, rsi ; 4889F2
0x140fd8c19: call qword ptr [rax + 0x10] ; FF5010
0x140fd8c1c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8c20: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8c23: call 0x140001ec0 ; E8989202FF
0x140fd8c28: add rax, 8 ; 4883C008
0x140fd8c2c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8c34: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8c38: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8c3b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8c3f: mov rcx, rax ; 4889C1
0x140fd8c42: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8c46: jmp 0x140fd8dfb ; E9B0010000
0x140fd8c4b: movsx edi, byte ptr [rcx + 0x3c] ; 0FBE793C
0x140fd8c4f: call 0x140001ec0 ; E86C9202FF
0x140fd8c54: add rax, 0x28 ; 4883C028
0x140fd8c58: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8c5b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8c5f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8c63: cmp rsi, rcx ; 4839CE
0x140fd8c66: je 0x140fd8c90 ; 7428
0x140fd8c68: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8c6b: mov rax, qword ptr [rcx] ; 488B01
0x140fd8c6e: mov rdx, rsi ; 4889F2
0x140fd8c71: call qword ptr [rax + 0x10] ; FF5010
0x140fd8c74: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8c78: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8c7b: call 0x140001ec0 ; E8409202FF
0x140fd8c80: add rax, 8 ; 4883C008
0x140fd8c84: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8c8c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8c90: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8c93: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8c97: mov rcx, rax ; 4889C1
0x140fd8c9a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8c9e: jmp 0x140fd8dfb ; E958010000
0x140fd8ca3: movsx edi, byte ptr [rcx + 0x1d] ; 0FBE791D
0x140fd8ca7: call 0x140001ec0 ; E8149202FF
0x140fd8cac: add rax, 0x28 ; 4883C028
0x140fd8cb0: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8cb3: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8cb7: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8cbb: cmp rsi, rcx ; 4839CE
0x140fd8cbe: je 0x140fd8ce8 ; 7428
0x140fd8cc0: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8cc3: mov rax, qword ptr [rcx] ; 488B01
0x140fd8cc6: mov rdx, rsi ; 4889F2
0x140fd8cc9: call qword ptr [rax + 0x10] ; FF5010
0x140fd8ccc: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8cd0: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8cd3: call 0x140001ec0 ; E8E89102FF
0x140fd8cd8: add rax, 8 ; 4883C008
0x140fd8cdc: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8ce4: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8ce8: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8ceb: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8cef: mov rcx, rax ; 4889C1
0x140fd8cf2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8cf6: jmp 0x140fd8dfb ; E900010000
0x140fd8cfb: movsx edi, byte ptr [rcx + 0x37] ; 0FBE7937
0x140fd8cff: call 0x140001ec0 ; E8BC9102FF
0x140fd8d04: add rax, 0x28 ; 4883C028
0x140fd8d08: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8d0b: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8d0f: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8d13: cmp rsi, rcx ; 4839CE
0x140fd8d16: je 0x140fd8d40 ; 7428
0x140fd8d18: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8d1b: mov rax, qword ptr [rcx] ; 488B01
0x140fd8d1e: mov rdx, rsi ; 4889F2
0x140fd8d21: call qword ptr [rax + 0x10] ; FF5010
0x140fd8d24: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8d28: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8d2b: call 0x140001ec0 ; E8909102FF
0x140fd8d30: add rax, 8 ; 4883C008
0x140fd8d34: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8d3c: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8d40: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8d43: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8d47: mov rcx, rax ; 4889C1
0x140fd8d4a: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8d4e: jmp 0x140fd8dfb ; E9A8000000
0x140fd8d53: movsx edi, byte ptr [rcx + 0x3e] ; 0FBE793E
0x140fd8d57: call 0x140001ec0 ; E8649102FF
0x140fd8d5c: add rax, 0x28 ; 4883C028
0x140fd8d60: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8d63: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8d67: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8d6b: cmp rsi, rcx ; 4839CE
0x140fd8d6e: je 0x140fd8d98 ; 7428
0x140fd8d70: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8d73: mov rax, qword ptr [rcx] ; 488B01
0x140fd8d76: mov rdx, rsi ; 4889F2
0x140fd8d79: call qword ptr [rax + 0x10] ; FF5010
0x140fd8d7c: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8d80: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8d83: call 0x140001ec0 ; E8389102FF
0x140fd8d88: add rax, 8 ; 4883C008
0x140fd8d8c: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8d94: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8d98: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8d9b: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8d9f: mov rcx, rax ; 4889C1
0x140fd8da2: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8da6: jmp 0x140fd8dfb ; EB53
0x140fd8da8: movsx edi, byte ptr [rcx + 0x41] ; 0FBE7941
0x140fd8dac: call 0x140001ec0 ; E80F9102FF
0x140fd8db1: add rax, 0x28 ; 4883C028
0x140fd8db5: mov dword ptr [rbp - 0x10], edi ; 897DF0
0x140fd8db8: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8dbc: lea rcx, [rbp - 0x18] ; 488D4DE8
0x140fd8dc0: cmp rsi, rcx ; 4839CE
0x140fd8dc3: je 0x140fd8ded ; 7428
0x140fd8dc5: mov rcx, qword ptr [rsi] ; 488B0E
0x140fd8dc8: mov rax, qword ptr [rcx] ; 488B01
0x140fd8dcb: mov rdx, rsi ; 4889F2
0x140fd8dce: call qword ptr [rax + 0x10] ; FF5010
0x140fd8dd1: movups xmm0, xmmword ptr [rbp - 0x18] ; 0F1045E8
0x140fd8dd5: movups xmmword ptr [rsi], xmm0 ; 0F1106
0x140fd8dd8: call 0x140001ec0 ; E8E39002FF
0x140fd8ddd: add rax, 8 ; 4883C008
0x140fd8de1: mov qword ptr [rbp - 0x10], 0 ; 48C745F000000000
0x140fd8de9: mov qword ptr [rbp - 0x18], rax ; 488945E8
0x140fd8ded: mov r8, qword ptr [rax] ; 4C8B00
0x140fd8df0: lea rdx, [rbp - 0x18] ; 488D55E8
0x140fd8df4: mov rcx, rax ; 4889C1
0x140fd8df7: call qword ptr [r8 + 0x10] ; 41FF5010
0x140fd8dfb: mov al, 1 ; B001
0x140fd8dfd: add rsp, 0x40 ; 4883C440
0x140fd8e01: pop rdi ; 5F
0x140fd8e02: pop rsi ; 5E
0x140fd8e03: pop rbp ; 5D
0x140fd8e04: ret  ; C3
```

## ACTUAL_PLAYER vtable 对照

- Address point: `0x141d2dff8`; COL `0x141d2e8b0`; RTTI `.?AVACTUAL_PLAYER@db@@`; atlas slots `1`.
- Slot 0 target `0x140d8d3f0`; instructions `87`.

## 54 属性 FourCC dispatcher cases

- `attribute_get_dispatcher`: 37 literal `PD..` immediates; among them 24/54 expected FourCCs appear as direct immediates. This is not a complete case inventory because jump-table/arithmetic switch cases are not enumerated by literal scan.
- `attribute_set_dispatcher`: 37 literal `PD..` immediates; among them 24/54 expected FourCCs appear as direct immediates. This is not a complete case inventory because jump-table/arithmetic switch cases are not enumerated by literal scan.

## Position-coded methods

Exact position FourCC immediates: 42 across 3 functions.
- `0x1415ceef0`–`0x1415cf82f`: 2367 B / 581 instructions; direct calls=44, callers=1. Full listing + call/ref detail in JSON.
- `0x1415d0290`–`0x1415d281a`: 9610 B / 2430 instructions; direct calls=101, callers=0. Full listing + call/ref detail in JSON.
- `0x1415d2820`–`0x1415d2be0`: 960 B / 245 instructions; direct calls=42, callers=1. Full listing + call/ref detail in JSON.
Candidate-name string hits: 58; direct string xrefs in range: 370.
These are position-code dispatch/descriptor-access candidates, not yet a proven numerical position-weight table or RCA formula. No scalar floating-point arithmetic is present in these three position-code functions. `PDlf`/`PDri` identifiers in attribute accessors establish the respective fields are addressable, not their coefficients in a recommendation score. See JSON for exact scans and caveats.

## Evidence conclusion

- The two supplied addresses are exact runtime function starts and decode as FourCC switch dispatchers. Their concrete access semantics must be confirmed from call-site/argument use; do not assume validation merely from accessor naming.
- No evidenced RCA/recommended-ability computation has been established by these facts. No position-weight fourcc immediate match is proof of an absent table; possible indexed numeric tables, indirection, initialization or referenced non-string data remain unresolved.
- No direct static weight table is certified in this round. WeGK..WeST exact encoded-immediate scan and string scan are evidence only, not exhaustive proof of no weights.
- No dedicated left/right-foot weighting calculation proven; attribute dispatch entries include PDlf/PDri identifiers if present, which only demonstrates attribute accessors handle those codes.
- No separate player-attribute validator has been identified from the dispatcher entry points alone; invalid FourCC/switch default paths appear in the asm and require semantic validation.

All addresses are PE VAs derived from atlas RVA plus ImageBase 0x140000000. Full code bodies and instruction bytes are in `rca_attribute_trace.json`; the atlas is opened read-only. This report does not claim absence of indirect or data-driven behavior.
