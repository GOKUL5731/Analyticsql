#include <string.h>

char metric_column[100] = "order_value_eur";
char group_column[100] = "country";

void semantic_analysis(char *query) {
    if (strstr(query, "sales") || strstr(query, "revenue")) {
        strcpy(metric_column, "order_value_eur");
    }
    if (strstr(query, "profit")) {
        strcpy(metric_column, "profit");
    }

    if (strstr(query, "country") || strstr(query, "region")) {
        strcpy(group_column, "country");
    } else if (strstr(query, "device")) {
        strcpy(group_column, "device_type");
    } else if (strstr(query, "month")) {
        strcpy(group_column, "month");
    }
}
