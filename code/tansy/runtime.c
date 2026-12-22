/* The Tansy runtime: the few things compiled programs need at run time. */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

void tansy_show_int(int64_t n)        { printf("%lld", (long long)n); }
void tansy_show_bool(bool b)          { fputs(b ? "true" : "false", stdout); }
void tansy_show_text(const char *s)   { fputs(s, stdout); }
void tansy_show_float(double x) {
    if (isnan(x)) fputs("nan", stdout);   /* C may print "-nan"; Tansy won't */
    else printf("%.10g", x);
}

static _Noreturn void trap(const char *message) {
    fflush(stdout);
    fprintf(stderr, "runtime error: %s\n", message);
    exit(1);
}

_Noreturn void tansy_div_zero(void)   { trap("division by zero"); }

int64_t tansy_pow(int64_t base, int64_t exponent) {
    if (exponent < 0) trap("negative exponent");
    uint64_t result = 1, b = (uint64_t)base;   /* unsigned: overflow is defined */
    for (uint64_t e = (uint64_t)exponent; e; e >>= 1) {
        if (e & 1) result *= b;
        b *= b;
    }
    return (int64_t)result;
}
