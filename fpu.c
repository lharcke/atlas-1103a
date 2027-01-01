#include <stdio.h>
#include <stdint.h>
#include "atlas.h"
#include "fpu.h"

unsigned int s = 0;
int neff = 0;

static void fp_unpack(uint64_t w, int *exp_out, uint64_t *mag_out, int *neg_out) {
    int neg = (w & BIT35) ? 1 : 0;
    if (neg) {
        w ^= WORD_MASK;
    }
    *neg_out = neg;
    *exp_out = (int)((w >> 27) & 0377ULL);
    *mag_out = w & MANT_MASK;
}

static uint64_t fp_pack(int exp, uint64_t mant27, int neg) {
    uint64_t w = (((uint64_t)(exp & 0377)) << 27) | (mant27 & MANT_MASK);
    if (neg) {
        w ^= WORD_MASK;
    }
    return w & WORD_MASK;
}

static int fp_is_zero_word(uint64_t w) {
    return ((w & WORD_MASK) == 0ULL) || ((w & WORD_MASK) == WORD_MASK);
}

static uint64_t fp_signed_72_to_al(uint64_t mag62, int neg) {
    uint64_t top = (mag62 >> 36) & WORD_MASK;
    if (neg && mag62 != 0) {
        top ^= WORD_MASK;
    }
    return top;
}

/* mag62 has binary point between bit 62 and bit 61 of 72-bit A (bit 26 and 25 of AL) */
static void fp_finish(int exp, uint64_t mag62, int neg, int allow_neff) {
    if (mag62 == 0) {
        s = exp & S_MASK;
        cleara();
        x = 0ULL;
        q = 0ULL;
        return;
    }

    if (allow_neff && neff) {
        s = exp & S_MASK;
        al = fp_signed_72_to_al(mag62, neg);
        ar = (neg ? (mag62 ^ ~0ULL) : mag62) & WORD_MASK;
        q = al;
        x = q;
        return;
    }

    /* Pseudo-normalize so MSB reaches bit 61 (Paprotny 1958 pp. 94, 97) */
    const uint64_t bit61 = (1ULL << 61);
    const uint64_t bit62 = (1ULL << 62);
    while (mag62 >= bit62) {
        mag62 >>= 1;
        exp++;
    }
    while ((mag62 & (bit61 | bit62)) == 0) {
        mag62 <<= 1;
        exp--;
    }

    /* Round at A34 (half-LSB of A61..A35, U-1519 2-133d p. 2-54) unless NEFF=1 */
    if (!neff) {
        mag62 += (1ULL << 34);
    }

    /* Final left shift to place MSB at A62 unless rounding carried into A62 */
    if ((mag62 & bit62) == 0) {
        mag62 <<= 1;
    }

    if (exp < 0) {
        s = exp & S_MASK;
        cleara();
        x = 0ULL;
        q = 0ULL;
        return;
    }

    if (exp > 255) {
        s = exp & S_MASK;
        al = fp_signed_72_to_al(mag62, neg);
        ar = 0ULL;
        printf("\aCharacteristic overflow fault: s=%04o al=%012llo\n", s, al);
        fault_flag = 1;
        run_flag = 0;
        return;
    }

    s = exp & S_MASK;
    uint64_t mant27 = (mag62 >> 36) & MANT_MASK;
    uint64_t packed = fp_pack(exp, mant27, neg);
    al = fp_signed_72_to_al(mag62, neg);
    ar = 0ULL;
    x = packed;
    q = packed;
}

static void fp_add_values(int ec1, uint64_t m1, int n1,
                          int ec2, uint64_t m2, int n2,
                          int *exp_out, uint64_t *mag62_out, int *neg_out) {
    /* Align 27-bit mantissas into 62-bit fixed point (MSB at bit 61 -> shift 35) */
    if (m1 == 0 && m2 == 0) {
        *exp_out = (ec1 >= ec2) ? ec1 : ec2;
        *mag62_out = 0;
        *neg_out = 0;
        return;
    }
    if (m1 == 0) {
        *exp_out = ec2;
        *mag62_out = m2 << 35;
        *neg_out = n2;
        return;
    }
    if (m2 == 0) {
        *exp_out = ec1;
        *mag62_out = m1 << 35;
        *neg_out = n1;
        return;
    }

    int diff = ec1 - ec2;
    if (diff > 34) {
        *exp_out = ec1;
        *mag62_out = m1 << 35;
        *neg_out = n1;
        return;
    }
    if (diff < -34) {
        *exp_out = ec2;
        *mag62_out = m2 << 35;
        *neg_out = n2;
        return;
    }

    int exp;
    uint64_t a62, b62;
    int na, nb;
    if (diff >= 0) {
        exp = ec1;
        a62 = m1 << 35;
        b62 = (m2 << 35) >> diff;
        na = n1;
        nb = n2;
    } else {
        exp = ec2;
        a62 = m2 << 35;
        b62 = (m1 << 35) >> (-diff);
        na = n2;
        nb = n1;
    }

    if (na == nb) {
        uint64_t sum = a62 + b62;
        if (sum >= (1ULL << 62)) {
            sum >>= 1;
            exp++;
        }
        *exp_out = exp;
        *mag62_out = sum;
        *neg_out = na;
    } else if (a62 >= b62) {
        *exp_out = exp;
        *mag62_out = a62 - b62;
        *neg_out = na;
    } else {
        *exp_out = exp;
        *mag62_out = b62 - a62;
        *neg_out = nb;
    }
}

void fpu_exec(unsigned int op) {
    uint64_t uw, vw;
    int ec1, ec2, n1, n2;
    uint64_t m1, m2;

    switch (op) {
    case 005: /* FRj- / NEJj- */
        neff = (j & 1) ? 1 : 0;
        break;

    case 064: /* FAuv */
    case 065: /* FSuv */
        uw = readaddr(uak);
        vw = readaddr(vak);
        fp_unpack(uw, &ec1, &m1, &n1);
        fp_unpack(vw, &ec2, &m2, &n2);
        if (op == 065 && !fp_is_zero_word(vw)) {
            n2 = !n2;
        }
        {
            int rexp, rneg;
            uint64_t rmag;
            fp_add_values(ec1, m1, n1, ec2, m2, n2, &rexp, &rmag, &rneg);
            fp_finish(rexp, rmag, rneg, 1);
        }
        break;

    case 066: /* FMuv */
        uw = readaddr(uak);
        vw = readaddr(vak);
        fp_unpack(uw, &ec1, &m1, &n1);
        fp_unpack(vw, &ec2, &m2, &n2);
        {
            /* m1, m2 are 27-bit (2^-27 scaled); product is 54-bit (2^-54 scaled) -> << 8 puts point at bit 62 */
            uint64_t prod62 = (m1 * m2) << 8;
            int rexp = ec1 + ec2 - 128;
            fp_finish(rexp, prod62, n1 ^ n2, 1);
        }
        break;

    case 067: /* FDuv */
        uw = readaddr(uak);
        vw = readaddr(vak);
        fp_unpack(uw, &ec1, &m1, &n1);
        fp_unpack(vw, &ec2, &m2, &n2);
        if (m2 == 0) {
            printf("\aFDuv: floating divide by zero\n");
            fault_flag = 1;
            run_flag = 0;
            break;
        }
        {
            /* Scale numerator by 2^61 so quotient = 1.0 (m1 == m2) lands at bit 61 (0.5 * 2^1) */
            uint64_t quot = (uint64_t)((((__uint128_t)m1) << 61) / m2);
            int rexp = ec1 - ec2 + 129;
            if (quot >= (1ULL << 62)) {
                quot >>= 1;
                rexp++;
            }
            fp_finish(rexp, quot, n1 ^ n2, 1);
        }
        break;

    case 001: /* FPuv: (Q_i)*(u) + (v) */
    case 002: /* FIuv: (Q_i) + (u)*(v) */
        {
            uint64_t qi = q;
            if (op == 002) {
                writeaddr(00003, qi, WORD_MASK);
            }
            uw = readaddr(uak);
            vw = readaddr(vak);
            uint64_t mul_a = (op == 001) ? qi : uw;
            uint64_t mul_b = (op == 001) ? uw : vw;
            uint64_t add_w = (op == 001) ? vw : qi;

            fp_unpack(mul_a, &ec1, &m1, &n1);
            fp_unpack(mul_b, &ec2, &m2, &n2);
            uint64_t prod62 = (m1 * m2) << 8;
            int pexp = ec1 + ec2 - 128;
            int pneg = n1 ^ n2;

            /* Normalize product mantissa before chained add */
            int pmant_exp = pexp;
            uint64_t pmant27 = 0;
            if (prod62 != 0) {
                while ((prod62 & (1ULL << 61)) == 0 && (prod62 & (1ULL << 62)) == 0) {
                    prod62 <<= 1;
                    pmant_exp--;
                }
                if ((prod62 & (1ULL << 62)) == 0) {
                    prod62 <<= 1;
                }
                if (pmant_exp > 255) {
                    s = pmant_exp & S_MASK;
                    printf("\aCharacteristic overflow fault: s=%04o\n", s);
                    fault_flag = 1;
                    run_flag = 0;
                    break;
                }
                if (pmant_exp >= 0) {
                    pmant27 = (prod62 >> 36) & MANT_MASK;
                } else {
                    pmant_exp = 0;
                    pmant27 = 0;
                }
            } else {
                pmant_exp = 0;
            }

            int ec3, n3;
            uint64_t m3;
            fp_unpack(add_w, &ec3, &m3, &n3);
            int rexp, rneg;
            uint64_t rmag;
            fp_add_values(pmant_exp, pmant27, pneg, ec3, m3, n3, &rexp, &rmag, &rneg);
            fp_finish(rexp, rmag, rneg, 0);
        }
        break;

    case 003: /* UPuv (Paprotny 1958 p. 96: characteristic in bits 34..27) */
        uw = readaddr(uak);
        {
            int neg = (uw & BIT35) ? 1 : 0;
            uint64_t comp = neg ? (uw ^ WORD_MASK) : uw;
            uint64_t uc_word = comp & ~MANT_MASK & ~BIT35;
            uint64_t um_word = (uw & MANT_MASK) | (neg ? (~MANT_MASK & WORD_MASK) : 0ULL);

            if (is_a(uak)) {
                cleara();
                x = um_word;
                dx();
                add();
            } else {
                writeaddr(uak, um_word, WORD_MASK);
            }
            if (is_a(vak)) {
                cleara();
                x = uc_word;
                dx();
                add();
            } else {
                writeaddr(vak, uc_word, WORD_MASK);
            }
        }
        break;

    case 004: /* NPuv (Paprotny 1958 p. 97 / 1103A manual 2-159 p. 2-69) */
        uw = is_a(uak) ? ar : (is_q(uak) ? q : readaddr(uak));
        vw = is_a(vak) ? ar : (is_q(vak) ? q : readaddr(vak));
        {
            int neg = (uw & BIT35) ? 1 : 0;
            uint64_t mag = (neg ? (uw ^ WORD_MASK) : uw) & 0377777777777ULL;
            int exp = (int)((vw >> 27) & 0377ULL);
            fp_finish(mag ? (exp + 8) : exp, mag << 27, neg, 0);
            if (run_flag) {
                uint64_t packed = q;
                if (is_q(uak)) {
                    q = packed;
                } else if (is_a(uak)) {
                    cleara();
                    x = packed;
                    dx();
                    add();
                } else {
                    writeaddr(uak, packed, WORD_MASK);
                }
            }
        }
        break;

    default:
        break;
    }
}
