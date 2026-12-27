    .text
    .globl mul9
    .p2align 2
#: fn mul9 []
#:   in     x0: int
#:   out    x0: int
#:   stack  0
mul9:
    lsl x1, x0, #3
    add x0, x0, x1
    ret
    .size mul9, .-mul9
