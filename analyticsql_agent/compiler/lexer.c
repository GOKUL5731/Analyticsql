#include <stdio.h>
#include <string.h>

void tokenize(char *query) {
    char copy[500];
    strncpy(copy, query, sizeof(copy) - 1);
    copy[sizeof(copy) - 1] = '\0';

    char *token = strtok(copy, " \n\t");
    while (token != NULL) {
        printf("TOKEN: %s\n", token);
        token = strtok(NULL, " \n\t");
    }
}
