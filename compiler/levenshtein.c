#include <string.h>
#include <stdlib.h>
#include "compiler.h"

/* Compute minimum edit distance between strings a and b. */
int levenshtein(const char *a, const char *b) {
    int la = (int)strlen(a);
    int lb = (int)strlen(b);

    /* Use a flat 2D array on stack — strings are short. */
    int dp[MAX_LEXEME + 1][MAX_LEXEME + 1];
    if (la > MAX_LEXEME) la = MAX_LEXEME;
    if (lb > MAX_LEXEME) lb = MAX_LEXEME;

    for (int i = 0; i <= la; i++) dp[i][0] = i;
    for (int j = 0; j <= lb; j++) dp[0][j] = j;

    for (int i = 1; i <= la; i++) {
        for (int j = 1; j <= lb; j++) {
            int cost = (tolower((unsigned char)a[i-1]) ==
                        tolower((unsigned char)b[j-1])) ? 0 : 1;
            int del  = dp[i-1][j]   + 1;
            int ins  = dp[i][j-1]   + 1;
            int sub  = dp[i-1][j-1] + cost;
            dp[i][j] = del < ins ? (del < sub ? del : sub)
                                  : (ins < sub ? ins : sub);
        }
    }
    return dp[la][lb];
}

/*
 * Find the best matching candidate (lowest edit distance).
 * 'out' receives the best matching string or "" if nothing is close.
 */
void best_match(const char *word, char candidates[][64], int n, char *out) {
    int best_dist = 999;
    out[0] = '\0';

    for (int i = 0; i < n; i++) {
        int d = levenshtein(word, candidates[i]);
        if (d < best_dist) {
            best_dist = d;
            strcpy(out, candidates[i]);
        }
    }

    /* Only suggest if within reasonable edit distance (≤ 3) */
    if (best_dist > 3)
        out[0] = '\0';
}
