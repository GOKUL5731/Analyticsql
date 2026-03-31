#include <string.h>

char detected_intent[50] = "COUNT";

void detect_intent(char *query) {
    if (strstr(query, "average") || strstr(query, "avg") || strstr(query, "mean")) {
        strcpy(detected_intent, "AVG");
    } else if (strstr(query, "top") || strstr(query, "highest") || strstr(query, "best")) {
        strcpy(detected_intent, "TOP");
    } else if (strstr(query, "bottom") || strstr(query, "lowest") || strstr(query, "worst")) {
        strcpy(detected_intent, "BOTTOM");
    } else if (strstr(query, "trend")) {
        strcpy(detected_intent, "TREND");
    } else {
        strcpy(detected_intent, "COUNT");
    }
}
