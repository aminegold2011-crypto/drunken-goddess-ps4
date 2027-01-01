
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe:     file format pei-x86-64


Disassembly of section .text:

0000000144df26b0 <.text+0x4df16b0>:
   144df26b0:	48 89 5c 24 08       	mov    %rbx,0x8(%rsp)
   144df26b5:	48 89 74 24 10       	mov    %rsi,0x10(%rsp)
   144df26ba:	57                   	push   %rdi
   144df26bb:	48 83 ec 20          	sub    $0x20,%rsp
   144df26bf:	48 8b 99 b8 00 00 00 	mov    0xb8(%rcx),%rbx
   144df26c6:	33 f6                	xor    %esi,%esi
   144df26c8:	48 8b f9             	mov    %rcx,%rdi
   144df26cb:	48 85 db             	test   %rbx,%rbx
   144df26ce:	74 2e                	je     0x144df26fe
   144df26d0:	40 38 35 e9 62 b2 03 	cmp    %sil,0x3b262e9(%rip)        # 0x1489189c0
   144df26d7:	48 8b 9b 40 03 00 00 	mov    0x340(%rbx),%rbx
   144df26de:	74 0d                	je     0x144df26ed
   144df26e0:	48 85 db             	test   %rbx,%rbx
   144df26e3:	74 1c                	je     0x144df2701
   144df26e5:	48 8b cb             	mov    %rbx,%rcx
   144df26e8:	e8 b3 7b 62 fc       	call   0x14141a2a0
   144df26ed:	48 85 db             	test   %rbx,%rbx
   144df26f0:	74 0f                	je     0x144df2701
   144df26f2:	48 8b cb             	mov    %rbx,%rcx
   144df26f5:	e8 d6 7d fb ff       	call   0x144daa4d0
   144df26fa:	8b f0                	mov    %eax,%esi
   144df26fc:	eb 03                	jmp    0x144df2701
   144df26fe:	48 8b de             	mov    %rsi,%rbx
   144df2701:	48 8b 87 d0 02 00 00 	mov    0x2d0(%rdi),%rax
   144df2708:	48 85 c0             	test   %rax,%rax
   144df270b:	74 12                	je     0x144df271f
   144df270d:	8b 80 ec 00 00 00    	mov    0xec(%rax),%eax
   144df2713:	b9 01 00 00 00       	mov    $0x1,%ecx
   144df2718:	3b c1                	cmp    %ecx,%eax
   144df271a:	0f 4c c1             	cmovl  %ecx,%eax
   144df271d:	eb 05                	jmp    0x144df2724
   144df271f:	b8 0a 00 00 00       	mov    $0xa,%eax
   144df2724:	48 8b 8f b0 00 00 00 	mov    0xb0(%rdi),%rcx
   144df272b:	48 85 c9             	test   %rcx,%rcx
   144df272e:	74 19                	je     0x144df2749
   144df2730:	48 8b 91 40 03 00 00 	mov    0x340(%rcx),%rdx
   144df2737:	48 85 d2             	test   %rdx,%rdx
   144df273a:	74 0d                	je     0x144df2749
   144df273c:	80 ba 20 01 00 00 00 	cmpb   $0x0,0x120(%rdx)
   144df2743:	74 04                	je     0x144df2749
   144df2745:	b2 01                	mov    $0x1,%dl
   144df2747:	eb 02                	jmp    0x144df274b
   144df2749:	32 d2                	xor    %dl,%dl
   144df274b:	48 85 db             	test   %rbx,%rbx
   144df274e:	74 29                	je     0x144df2779
   144df2750:	48 85 c9             	test   %rcx,%rcx
   144df2753:	74 24                	je     0x144df2779
   144df2755:	48 83 b9 40 03 00 00 	cmpq   $0x0,0x340(%rcx)
   144df275c:	00 
   144df275d:	74 1a                	je     0x144df2779
   144df275f:	3b f0                	cmp    %eax,%esi
   144df2761:	7c 16                	jl     0x144df2779
   144df2763:	84 d2                	test   %dl,%dl
   144df2765:	75 12                	jne    0x144df2779
   144df2767:	b0 01                	mov    $0x1,%al
   144df2769:	48 8b 5c 24 30       	mov    0x30(%rsp),%rbx
   144df276e:	48 8b 74 24 38       	mov    0x38(%rsp),%rsi
   144df2773:	48 83 c4 20          	add    $0x20,%rsp
   144df2777:	5f                   	pop    %rdi
   144df2778:	c3                   	ret
   144df2779:	48 8b 5c 24 30       	mov    0x30(%rsp),%rbx
   144df277e:	32 c0                	xor    %al,%al
   144df2780:	48 8b 74 24 38       	mov    0x38(%rsp),%rsi
   144df2785:	48                   	rex.W
   144df2786:	83                   	.byte 0x83
