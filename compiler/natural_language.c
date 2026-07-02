/*
 * natural_language.c — Natural language to AnalyticsQL query converter.
 * Updated with multi-table JOIN support and better schema awareness.
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "compiler.h"

/* ---- Utilities ---- */
static void str_lower(char *dst, const char *src, int max) {
    int i;
    for (i = 0; src[i] && i < max - 1; i++)
        dst[i] = (char)tolower((unsigned char)src[i]);
    dst[i] = '\0';
}

static int contains(const char *haystack, const char *needle) {
    return strstr(haystack, needle) != NULL;
}

static const char *skip_spaces(const char *p) {
    while (p && *p && isspace((unsigned char)*p)) p++;
    return p;
}

static int is_word_boundary_before(const char *q, const char *p) {
    if (p <= q) return 1;
    return !isalnum((unsigned char)*(p - 1)) && *(p - 1) != '_';
}

static int is_word_boundary_after(const char *p, int len) {
    const char c = p[len];
    if (c == 's' || c == 'S') {
        const char c2 = p[len + 1];
        return c2 == '\0' || (!isalnum((unsigned char)c2) && c2 != '_');
    }
    return c == '\0' || (!isalnum((unsigned char)c) && c != '_');
}

static int contains_word(const char *haystack, const char *needle) {
    const char *p = haystack;
    int len = (int)strlen(needle);
    while ((p = strstr(p, needle)) != NULL) {
        if (is_word_boundary_before(haystack, p) && is_word_boundary_after(p, len))
            return 1;
        p++;
    }
    return 0;
}

static int extract_number_after_keyword(const char *q, const char *keyword, int allow_the) {
    const int klen = (int)strlen(keyword);
    const char *p = q;

    while ((p = strstr(p, keyword)) != NULL) {
        if (!is_word_boundary_before(q, p) || !is_word_boundary_after(p, klen)) {
            p++;
            continue;
        }

        p += klen;
        p = skip_spaces(p);

        if (allow_the && strncmp(p, "the", 3) == 0 && is_word_boundary_after(p, 3)) {
            p += 3;
            p = skip_spaces(p);
        }

        if (isdigit((unsigned char)*p)) {
            int value = atoi(p);
            if (value > 0 && value <= 500) return value;
        }
    }

    return 0;
}

static int extract_number_by_phrase(const char *q, const char *phrase) {
    const char *p = strstr(q, phrase);
    if (!p) return 0;
    p += strlen(phrase);
    p = skip_spaces(p);
    if (isdigit((unsigned char)*p)) {
        int value = atoi(p);
        if (value > 0 && value <= 500) return value;
    }
    return 0;
}

static void extract_token_after_by(const char *q, char *out, int out_len) {
    const char *p = strstr(q, " by ");
    out[0] = '\0';
    if (!p) return;

    p += 4;
    p = skip_spaces(p);
    if (!*p) return;

    int i = 0;
    while (*p && (isalnum((unsigned char)*p) || *p == '_') && i < out_len - 1) {
        out[i++] = *p++;
    }
    out[i] = '\0';
}

static int extract_year_filter(const char *q) {
    const char *p_in = strstr(q, " in ");
    if (!p_in) return 0;

    const char *yp = skip_spaces(p_in + 4);
    if (!isdigit((unsigned char)*yp)) return 0;

    int year = atoi(yp);
    return (year > 1900 && year < 2100) ? year : 0;
}

static int table_has_column(Schema *schema, const char *table_name, const char *column_name) {
    if (!table_name || !column_name) return 0;

    for (int t = 0; t < schema->table_count; t++) {
        if (strcasecmp(schema->tables[t].table_name, table_name) != 0) continue;
        for (int c = 0; c < schema->tables[t].column_count; c++) {
            if (strcasecmp(schema->tables[t].columns[c].name, column_name) == 0)
                return 1;
        }
    }
    return 0;
}

static int contains_table_reference(const char *q, const char *table_name) {
    if (!table_name || !*table_name) return 0;
    if (contains_word(q, table_name)) return 1;

    int len = (int)strlen(table_name);
    if (len > 3 && table_name[len - 1] == 's') {
        char singular[64];
        if (len >= (int)sizeof(singular)) len = (int)sizeof(singular) - 1;
        memcpy(singular, table_name, len - 1);
        singular[len - 1] = '\0';
        if (contains_word(q, singular)) return 1;
    }
    return 0;
}

static const char *find_requested_table(const char *q, Schema *schema) {
    for (int t = 0; t < schema->table_count; t++) {
        if (contains_table_reference(q, schema->tables[t].table_name))
            return schema->tables[t].table_name;
    }

    if (schema->table_count == 1 &&
        (contains_word(q, "dataset") || contains_word(q, "table") ||
         contains_word(q, "data") || contains_word(q, "rows") ||
         contains_word(q, "records"))) {
        return schema->tables[0].table_name;
    }

    return NULL;
}

/* ---- Synonym dictionary ---- */
typedef struct { const char *word; const char *column; } Synonym;

static Synonym synonyms[] = {
    {"sales",      "amount"},
    {"revenue",    "amount"},
    {"total",      "amount"},
    {"orders",     "amount"},
    {"profit",     "amount"},
    {"spending",   "amount"},
    {"income",     "amount"},
    {"customer",   "customer_name"},
    {"client",     "customer_name"},
    {"buyer",      "customer_name"},
    {"region",     "region"},
    {"area",       "region"},
    {"zone",       "region"},
    {"product",    "product_name"},
    {"item",       "product_name"},
    {"category",   "category"},
    {"month",      "month"},
    {"monthly",    "month"},
    {"year",       "year"},
    {"annual",     "year"},
    {"country",    "country"},
    {"city",       "city"},
    {"segment",    "segment"},
    {NULL, NULL}
};

/* Find the best column name for a natural word */
static const char *resolve_synonym(const char *word, Schema *schema) {
    for (Synonym *s = synonyms; s->word; s++) {
        if (contains(word, s->word)) {
            for (int t = 0; t < schema->table_count; t++) {
                for (int c = 0; c < schema->tables[t].column_count; c++) {
                    if (strcasecmp(schema->tables[t].columns[c].name, s->column) == 0)
                        return schema->tables[t].columns[c].name;
                }
            }
            return s->column;
        }
    }
    for (int t = 0; t < schema->table_count; t++) {
        for (int c = 0; c < schema->tables[t].column_count; c++) {
            const char *col = schema->tables[t].columns[c].name;
            if (contains(col, word) || contains(word, col)) return col;
        }
    }
    return NULL;
}

static const char *find_column_table(const char *col_name, Schema *schema) {
    if (!col_name) return NULL;
    for (int t = 0; t < schema->table_count; t++) {
        for (int c = 0; c < schema->tables[t].column_count; c++) {
            if (strcasecmp(schema->tables[t].columns[c].name, col_name) == 0)
                return schema->tables[t].table_name;
        }
    }
    return NULL;
}

/* Extract limit from "top 10", etc */
static int extract_limit(const char *q) {
    int lim = extract_number_after_keyword(q, "top", 0);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "first", 0);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "last", 0);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "bottom", 0);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "next", 0);
    if (lim > 0) return lim;

    lim = extract_number_by_phrase(q, "limit");
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "show", 1);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "list", 1);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "display", 1);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "give", 1);
    if (lim > 0) return lim;

    lim = extract_number_after_keyword(q, "get", 1);
    if (lim > 0) return lim;

    return 0;
}

/* Main NL to Query Converter */
void nl_to_query(const char *input, Schema *schema, char *out_query, int max_len) {
    char q[1024];
    str_lower(q, input, sizeof(q));
    out_query[0] = '\0';
    int year = 0;

    if (schema->table_count == 0) {
        snprintf(out_query, max_len, "SELECT * FROM dataset;");
        return;
    }

    /* 1. Keyword detection for SPECIAL modes (FORECAST/ANOMALY) */
    if (contains(q, "forecast") || contains(q, "predict")) {
        const char *metric = resolve_synonym(q, schema);
        if (!metric) metric = "amount";
        const char *tbl = find_column_table(metric, schema);
        if (!tbl) tbl = schema->tables[0].table_name;
        int periods = extract_limit(q);
        if (periods <= 0) periods = 6;
        snprintf(out_query, max_len, "FORECAST SUM(%s) FROM %s BY month FOR NEXT %d MONTHS;", metric, tbl, periods);
        return;
    }

    if (contains(q, "anomal") || contains(q, "outlier")) {
        const char *metric = resolve_synonym(q, schema);
        if (!metric) metric = "amount";
        const char *tbl = find_column_table(metric, schema);
        if (!tbl) tbl = schema->tables[0].table_name;
        snprintf(out_query, max_len, "ANOMALY DETECT %s FROM %s;", metric, tbl);
        return;
    }

    {
        const char *requested_tbl = find_requested_table(q, schema);
        int has_dataset_hint =
            contains_word(q, "dataset") || contains_word(q, "table") ||
            contains_word(q, "data")    || contains_word(q, "rows")  ||
            contains_word(q, "records") || contains_word(q, "full")  ||
            contains_word(q, "complete")|| contains_word(q, "entire")||
            contains_word(q, "all");
        int has_analytic_hint =
            strstr(q, " by ") != NULL ||
            contains(q, "trend") || contains(q, "kpi") || contains(q, "join") ||
            contains_word(q, "average") || contains_word(q, "avg") ||
            contains_word(q, "count")   || contains_word(q, "sum") ||
            contains_word(q, "max")     || contains_word(q, "min") ||
            contains_word(q, "highest") || contains_word(q, "lowest") ||
            contains_word(q, "top")     || contains_word(q, "bottom") ||
            contains_word(q, "total");

        if (requested_tbl && has_dataset_hint && !has_analytic_hint) {
            char where_clause[64] = "";
            int lim = extract_limit(q);
            year = extract_year_filter(q);

            if (year > 0 && table_has_column(schema, requested_tbl, "year")) {
                snprintf(where_clause, sizeof(where_clause), "\nWHERE year = %d", year);
            }

            if (lim > 0) {
                snprintf(out_query, max_len, "SELECT *\nFROM %s%s\nLIMIT %d;", requested_tbl, where_clause, lim);
            } else {
                snprintf(out_query, max_len, "SELECT *\nFROM %s%s;", requested_tbl, where_clause);
            }
            return;
        }
    }

    /* 2. DML detection (SELECT) */
    char agg_fn[16] = "SUM";
    int is_agg = 0;
    if (contains(q, "average") || contains(q, "avg")) { strcpy(agg_fn, "AVG"); is_agg = 1; }
    else if (contains(q, "count")) { strcpy(agg_fn, "COUNT"); is_agg = 1; }
    else if (contains(q, "max") || contains(q, "highest")) { strcpy(agg_fn, "MAX"); is_agg = 1; }
    else if (contains(q, "min") || contains(q, "lowest")) { strcpy(agg_fn, "MIN"); is_agg = 1; }

    const char *dim = NULL;
    const char *dim_words[] = {"product", "customer", "region", "category", "month", "year", "city", "country", "name", "email", "status", NULL};
    for (int i = 0; dim_words[i]; i++) {
        if (contains_word(q, dim_words[i])) {
            dim = resolve_synonym(dim_words[i], schema);
            if (dim) break;
        }
    }

    /* If still no dim, try to find ANY column from schema in the query */
    if (!dim) {
        for (int t = 0; t < schema->table_count; t++) {
            for (int c = 0; c < schema->tables[t].column_count; c++) {
                if (contains_word(q, schema->tables[t].columns[c].name)) {
                    dim = schema->tables[t].columns[c].name;
                    break;
                }
            }
            if (dim) break;
        }
    }

    const char *metric = NULL;
    const char *met_words[] = {"sales", "revenue", "amount", "profit", "price", "income", "quantity", "cost", NULL};
    for (int i = 0; met_words[i]; i++) {
        if (contains_word(q, met_words[i])) {
            metric = resolve_synonym(met_words[i], schema);
            if (metric) { is_agg = 1; break; }
        }
    }
    if (!metric && is_agg) {
        if (contains(q, "customer") || contains(q, "client") || contains(q, "user")) metric = "customer_name";
        else metric = "amount";
    }

    year = extract_year_filter(q);
    char where_clause[64] = "";
    if (year > 0) {
        snprintf(where_clause, sizeof(where_clause), "\nWHERE year = %d", year);
    }

    /* Table resolution and JOIN detection */
    const char *dim_tbl = find_column_table(dim, schema);
    const char *met_tbl = find_column_table(metric, schema);
    const char *main_tbl = met_tbl ? met_tbl : (dim_tbl ? dim_tbl : schema->tables[0].table_name);

    char join_clause[256] = "";
    if (dim_tbl && met_tbl && strcmp(dim_tbl, met_tbl) != 0) {
        /* Standard Join Logic: sales -> products/customers */
        if (strcmp(met_tbl, "sales") == 0) {
            if (strcmp(dim_tbl, "products") == 0)
                snprintf(join_clause, sizeof(join_clause), "\nJOIN products ON sales.product_id = products.id");
            else if (strcmp(dim_tbl, "customers") == 0)
                snprintf(join_clause, sizeof(join_clause), "\nJOIN customers ON sales.customer_id = customers.id");
        }
    }

    char by_token[64];
    extract_token_after_by(q, by_token, sizeof(by_token));

    const char *order_col = NULL;
    if (by_token[0]) {
        order_col = resolve_synonym(by_token, schema);
    }

    int lim = extract_limit(q);
    if (lim == 0 && contains(q, "top")) lim = 10;

    int prefer_desc = contains(q, "desc") || contains(q, "descending") || contains(q, "top") || contains(q, "highest");
    int prefer_asc  = contains(q, "asc")  || contains(q, "ascending")  || contains(q, "lowest") || contains(q, "bottom");
    const char *order_dir = (prefer_desc && !prefer_asc) ? "DESC" : "ASC";

    char limit_str[32] = "";
    if (lim > 0) snprintf(limit_str, sizeof(limit_str), "\nLIMIT %d", lim);

    if (dim && metric) {
        snprintf(out_query, max_len, "SELECT %s, %s(%s) AS result\nFROM %s%s%s\nGROUP BY %s\nORDER BY %s(%s) %s%s;",
                 dim, agg_fn, metric, main_tbl, join_clause, where_clause, dim, agg_fn, metric, order_dir, limit_str);
    } else if (dim) {
        char order_clause[128] = "";
        const char *dim_order = NULL;
        if (order_col && strcasecmp(order_col, dim) != 0) dim_order = order_col;
        else if (contains(dim, "name")) dim_order = "id";
        else dim_order = dim;

        if (dim_order) {
            snprintf(order_clause, sizeof(order_clause), "\nORDER BY %s %s", dim_order, order_dir);
        }
        if (lim <= 0) lim = 50;

        snprintf(out_query, max_len, "SELECT %s\nFROM %s%s%s\nLIMIT %d;",
                 dim, dim_tbl ? dim_tbl : main_tbl, where_clause, order_clause, lim);
    } else if (metric) {
        snprintf(out_query, max_len, "SELECT %s(%s) AS total\nFROM %s%s%s;", agg_fn, metric, main_tbl, join_clause, where_clause);
    } else {
        snprintf(out_query, max_len, "SELECT * FROM %s LIMIT 50;", main_tbl);
    }
}
