/* Look at these with: clang -O1 -fno-vectorize -S -o - loops.c */
long scale_sum(const long *a, long n, long k) {
    long total = 0;
    for (long i = 0; i < n; i++)
        total += a[i] * (k * k + 7);     /* k*k+7 never changes in the loop */
    return total;
}
long times_eight(long x) { return x * 8; }
long mod_ten(long x)     { return x % 10; }
int  collatz_like(int n) { return n % 2 == 0 ? n / 2 : 3 * n + 1; }
