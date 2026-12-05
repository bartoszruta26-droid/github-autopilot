/* SysV AMD64: bounded ASCII forbidden-byte scanner; UTF-8 checked by C++.
 * Return 1 iff no C0, DEL or backslash. Never read past length. SSE2 baseline.
 */
.text
.globl apnc_path_bytes_ok
.type apnc_path_bytes_ok,@function
apnc_path_bytes_ok:
    .cfi_startproc
    pxor %xmm3,%xmm3
    movdqa .L31(%rip),%xmm4
    movdqa .L127(%rip),%xmm5
    movdqa .L92(%rip),%xmm6
.Lvector:
    cmp $16,%rsi
    jb .Ltail
    movdqu (%rdi),%xmm0
    movdqa %xmm0,%xmm1
    psubusb %xmm4,%xmm1
    pcmpeqb %xmm3,%xmm1
    movdqa %xmm0,%xmm2
    pcmpeqb %xmm5,%xmm2
    por %xmm2,%xmm1
    pcmpeqb %xmm6,%xmm0
    por %xmm0,%xmm1
    pmovmskb %xmm1,%eax
    test %eax,%eax
    jnz .Lbad
    add $16,%rdi
    sub $16,%rsi
    jmp .Lvector
.Ltail:
    test %rsi,%rsi
    jz .Lgood
    movzbl (%rdi),%eax
    cmp $32,%eax
    jb .Lbad
    cmp $127,%eax
    je .Lbad
    cmp $92,%eax
    je .Lbad
    inc %rdi
    dec %rsi
    jmp .Ltail
.Lgood:
    mov $1,%eax
    ret
.Lbad:
    xor %eax,%eax
    ret
    .cfi_endproc
.size apnc_path_bytes_ok,.-apnc_path_bytes_ok
.section .rodata
.p2align 4
.L31: .fill 16,1,31
.L127: .fill 16,1,127
.L92: .fill 16,1,92
.section .note.GNU-stack,"",@progbits
