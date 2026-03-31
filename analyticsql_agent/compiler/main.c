#include <stdio.h>

#include "compiler.h"

int main() {
    char query[500];

    printf("Enter Query: ");
    fgets(query, sizeof(query), stdin);

    tokenize(query);
    detect_intent(query);
    semantic_analysis(query);
    generate_sql();

    return 0;
}
