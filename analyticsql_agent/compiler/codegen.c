#include <stdio.h>
#include <string.h>

extern char detected_intent[50];
extern char metric_column[100];
extern char group_column[100];

void generate_sql() {
    if (strcmp(detected_intent, "AVG") == 0) {
        printf("SELECT %s, AVG(%s) AS value FROM dataset GROUP BY %s;\n", group_column, metric_column, group_column);
    } else if (strcmp(detected_intent, "TOP") == 0) {
        printf("SELECT %s, SUM(%s) AS value FROM dataset GROUP BY %s ORDER BY value DESC LIMIT 5;\n", group_column, metric_column, group_column);
    } else if (strcmp(detected_intent, "BOTTOM") == 0) {
        printf("SELECT %s, SUM(%s) AS value FROM dataset GROUP BY %s ORDER BY value ASC LIMIT 5;\n", group_column, metric_column, group_column);
    } else if (strcmp(detected_intent, "TREND") == 0) {
        printf("SELECT %s, SUM(%s) AS value FROM dataset GROUP BY %s ORDER BY %s;\n", group_column, metric_column, group_column, group_column);
    } else {
        printf("SELECT COUNT(*) AS value FROM dataset;\n");
    }
}
