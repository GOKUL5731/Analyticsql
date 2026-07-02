#include <stdio.h>
#include <string.h>
#include "compiler.h"

void generate_sql(QueryIntent intent) {

    if (strcmp(intent.intent, "average") == 0) {
        printf(
            "SELECT %s, AVG(%s) AS result "
            "FROM dataset GROUP BY %s;",
            intent.dimension,
            intent.metric,
            intent.dimension
        );
    }

    else if (strcmp(intent.intent, "top") == 0) {
        printf(
            "SELECT %s, SUM(%s) AS result "
            "FROM dataset GROUP BY %s "
            "ORDER BY result DESC LIMIT %d;",
            intent.dimension,
            intent.metric,
            intent.dimension,
            intent.limit
        );
    }

    else if (strcmp(intent.intent, "sum") == 0) {
        printf(
            "SELECT %s, SUM(%s) AS result "
            "FROM dataset GROUP BY %s;",
            intent.dimension,
            intent.metric,
            intent.dimension
        );
    }

    else {
        printf("SELECT * FROM dataset LIMIT 50;");
    }
}