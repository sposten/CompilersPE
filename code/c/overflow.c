#include <limits.h>
#include <stdio.h>

int half_of_double(int a) { return (a + a) / 2; }
int grows(int x)          { return x + 1 > x; }

int main(void) {
    volatile int big = INT_MAX;     /* volatile: hide the value from the optimizer */
    printf("half_of_double: %d\n", half_of_double(big));
    printf("grows:          %d\n", grows(big));
    return 0;
}
