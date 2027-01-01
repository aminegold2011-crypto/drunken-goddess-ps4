
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe:     file format pei-x86-64


Disassembly of section .text:

0000000144ded2b0 <.text+0x4dec2b0>:
   144ded2b0:	48 89 5c 24 08       	mov    %rbx,0x8(%rsp)
   144ded2b5:	48 89 6c 24 10       	mov    %rbp,0x10(%rsp)
   144ded2ba:	48 89 74 24 18       	mov    %rsi,0x18(%rsp)
   144ded2bf:	48 89 7c 24 20       	mov    %rdi,0x20(%rsp)
   144ded2c4:	41 56                	push   %r14
   144ded2c6:	48 83 ec 20          	sub    $0x20,%rsp
   144ded2ca:	48 8b 81 b8 00 00 00 	mov    0xb8(%rcx),%rax
   144ded2d1:	45 33 f6             	xor    %r14d,%r14d
   144ded2d4:	48 8b d9             	mov    %rcx,%rbx
   144ded2d7:	48 85 c0             	test   %rax,%rax
   144ded2da:	74 14                	je     0x144ded2f0
   144ded2dc:	48 8b 80 40 03 00 00 	mov    0x340(%rax),%rax
   144ded2e3:	48 85 c0             	test   %rax,%rax
   144ded2e6:	74 08                	je     0x144ded2f0
   144ded2e8:	8b b0 24 01 00 00    	mov    0x124(%rax),%esi
   144ded2ee:	eb 03                	jmp    0x144ded2f3
   144ded2f0:	41 8b f6             	mov    %r14d,%esi
   144ded2f3:	48 8b 81 b0 00 00 00 	mov    0xb0(%rcx),%rax
   144ded2fa:	48 85 c0             	test   %rax,%rax
   144ded2fd:	74 14                	je     0x144ded313
   144ded2ff:	48 8b 88 40 03 00 00 	mov    0x340(%rax),%rcx
   144ded306:	48 85 c9             	test   %rcx,%rcx
   144ded309:	74 08                	je     0x144ded313
   144ded30b:	8b b9 24 01 00 00    	mov    0x124(%rcx),%edi
   144ded311:	eb 03                	jmp    0x144ded316
   144ded313:	41 8b fe             	mov    %r14d,%edi
   144ded316:	48 8b cb             	mov    %rbx,%rcx
   144ded319:	e8 c2 44 00 00       	call   0x144df17e0
   144ded31e:	48 85 c0             	test   %rax,%rax
   144ded321:	74 12                	je     0x144ded335
   144ded323:	48 8b c8             	mov    %rax,%rcx
   144ded326:	e8 55 d5 01 00       	call   0x144e0a880
   144ded32b:	48 85 c0             	test   %rax,%rax
   144ded32e:	74 05                	je     0x144ded335
   144ded330:	8b 40 54             	mov    0x54(%rax),%eax
   144ded333:	eb 05                	jmp    0x144ded33a
   144ded335:	b8 02 00 00 00       	mov    $0x2,%eax
   144ded33a:	85 c0                	test   %eax,%eax
   144ded33c:	41 0f 48 c6          	cmovs  %r14d,%eax
   144ded340:	48 63 e8             	movslq %eax,%rbp
   144ded343:	8d 04 37             	lea    (%rdi,%rsi,1),%eax
   144ded346:	48 63 c8             	movslq %eax,%rcx
   144ded349:	48 0f af e9          	imul   %rcx,%rbp
   144ded34d:	48 8b cb             	mov    %rbx,%rcx
   144ded350:	e8 5b 53 00 00       	call   0x144df26b0
   144ded355:	84 c0                	test   %al,%al
   144ded357:	74 48                	je     0x144ded3a1
   144ded359:	48 8b 8b b8 00 00 00 	mov    0xb8(%rbx),%rcx
   144ded360:	48 8b 89 40 03 00 00 	mov    0x340(%rcx),%rcx
   144ded367:	e8 64 d1 fb ff       	call   0x144daa4d0
   144ded36c:	48 8b 8b d0 02 00 00 	mov    0x2d0(%rbx),%rcx
   144ded373:	48 85 c9             	test   %rcx,%rcx
   144ded376:	74 0e                	je     0x144ded386
   144ded378:	8b 89 f0 00 00 00    	mov    0xf0(%rcx),%ecx
   144ded37e:	85 c9                	test   %ecx,%ecx
   144ded380:	41 0f 48 ce          	cmovs  %r14d,%ecx
   144ded384:	eb 05                	jmp    0x144ded38b
   144ded386:	b9 05 00 00 00       	mov    $0x5,%ecx
   144ded38b:	48 63 c9             	movslq %ecx,%rcx
   144ded38e:	0f 57 c0             	xorps  %xmm0,%xmm0
   144ded391:	48 98                	cltq
   144ded393:	48 0f af c8          	imul   %rax,%rcx
   144ded397:	48 03 cd             	add    %rbp,%rcx
   144ded39a:	f2 48 0f 2a c1       	cvtsi2sd %rcx,%xmm0
   144ded39f:	eb 08                	jmp    0x144ded3a9
   144ded3a1:	0f 57 c0             	xorps  %xmm0,%xmm0
   144ded3a4:	f2 48 0f 2a c5       	cvtsi2sd %rbp,%xmm0
   144ded3a9:	66 0f 3a 09 d0 01    	roundpd $0x1,%xmm0,%xmm2
   144ded3af:	f2                   	repnz
