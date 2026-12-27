    .text
    .globl mul8
    .p2align 2
#: fn mul8 []
#:   in     a0: int
#:   out    a0: int
#:   stack  0
mul8:
    li t0, 8
    mul a0, a0, t0
    ret
    .size mul8, .-mul8
