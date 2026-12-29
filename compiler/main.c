/*
 * main.c — AnalyticsQL Compiler entry point.
 *
 * Modes:
 *   --mode query  (default) Parse analytics query → output JSON result
 *   --mode nl               Convert NL → query → compile → JSON result
 *   --mode ast              Output Graphviz DOT only
 *
 * Schema arguments (appended after mode and query):
 *   <table_count> <table1_name> <col_count> <col1_name> <col1_type> ...
 *
 * Output: JSON to stdout, suitable for subprocess.run() capture.
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "compiler.h"

/* ---- JSON string escape ---- */
static void json_escape(const char *src, char *dst, int max) {
    int j = 0;
    for (int i = 0; src[i] && j < max - 2; i++) {
        unsigned char c = (unsigned char)src[i];
        if (c == '"')       { dst[j++] = '\\'; if(j<max-1) dst[j++] = '"';  }
        else if (c == '\\') { dst[j++] = '\\'; if(j<max-1) dst[j++] = '\\'; }
        else if (c == '\n') { dst[j++] = '\\'; if(j<max-1) dst[j++] = 'n';  }
        else if (c == '\r') { dst[j++] = '\\'; if(j<max-1) dst[j++] = 'r';  }
        else if (c == '\t') { dst[j++] = '\\'; if(j<max-1) dst[j++] = 't';  }
        else dst[j++] = (char)c;
    }
    dst[j] = '\0';
}

/* ---- Schema loader from CLI args ---- */
/*
 * Arg format after query string:
 *   <table_count>
 *   For each table:
 *     <table_name> <col_count> <col1_name> <col1_type> ...
 */
void schema_from_args(int argc, char *argv[], int start, int col_count_legacy, Schema *schema) {
    schema->table_count = 0;

    if (start < 0 || start >= argc) return;
    if (col_count_legacy > 0) {
        /* Legacy single-table format: col_count name type name type ... */
        if (col_count_legacy > MAX_COLUMNS || argc - start != 2 * col_count_legacy) return;
        TableSchema *tbl = &schema->tables[0];
        strcpy(tbl->table_name, "dataset");
        tbl->column_count = 0;
        schema->table_count = 1;

        int idx = start;
        for (int i = 0; i < col_count_legacy && idx + 1 < argc; i++) {
            strncpy(tbl->columns[i].name, argv[idx++], 63);
            strncpy(tbl->columns[i].type, argv[idx++], 31);
            tbl->column_count++;
        }
        return;
    }

    int table_count = atoi(argv[start++]);
    if (table_count <= 0 || table_count > MAX_TABLES) return;

    schema->table_count = table_count;
    for (int t = 0; t < table_count && start < argc; t++) {
        TableSchema *tbl = &schema->tables[t];
        strncpy(tbl->table_name, argv[start++], 63);
        tbl->column_count = 0;

        if (start >= argc) break;
        int ncols = atoi(argv[start++]);
        if (ncols > MAX_COLUMNS) ncols = MAX_COLUMNS;

        for (int c = 0; c < ncols && start + 1 < argc; c++) {
            strncpy(tbl->columns[c].name, argv[start++], 63);
            strncpy(tbl->columns[c].type, argv[start++], 31);
            tbl->column_count++;
        }
    }
}

/* ---- Output full JSON result ---- */
static void print_result_json(CompilerResult *res) {
    /* Allocate escape buffers on heap to avoid stack overflow */
    char *esql  = (char *)malloc(MAX_SQL_LEN  * 2 + 4);
    char *edot  = (char *)malloc(MAX_DOT_LEN  * 2 + 4);
    char *etxt  = (char *)malloc(MAX_DOT_LEN  * 2 + 4);
    char *eexpl = (char *)malloc(MAX_EXPL_LEN * 2 + 4);

    if (!esql || !edot || !etxt || !eexpl) {
        printf("{\"error\":\"OOM\"}\n");
        free(esql); free(edot); free(etxt); free(eexpl);
        return;
    }

    json_escape(res->sql,         esql,  MAX_SQL_LEN  * 2);
    json_escape(res->ast_dot,     edot,  MAX_DOT_LEN  * 2);
    json_escape(res->ast_text,    etxt,  MAX_DOT_LEN  * 2);
    json_escape(res->explanation, eexpl, MAX_EXPL_LEN * 2);

    printf("{\n");
    printf("  \"sql\": \"%s\",\n",         esql);
    printf("  \"ast_dot\": \"%s\",\n",     edot);
    printf("  \"ast_text\": \"%s\",\n",    etxt);
    printf("  \"explanation\": \"%s\",\n", eexpl);
    printf("  \"chart_type\": \"%s\",\n",  res->chart_type);
    printf("  \"has_error\": %s,\n",       res->has_error ? "true" : "false");

    /* errors */
    printf("  \"errors\": [");
    for (int i = 0; i < res->error_count; i++) {
        char ebuf[1024];
        json_escape(res->errors[i], ebuf, sizeof(ebuf));
        printf("%s\"%s\"", i > 0 ? ", " : "", ebuf);
    }
    printf("],\n");

    /* corrections */
    printf("  \"corrections\": [");
    for (int i = 0; i < res->correction_count; i++) {
        char ew[MAX_LEXEME*2], ec[MAX_LEXEME*2], er[512];
        json_escape(res->corrections[i].wrong,     ew, sizeof(ew));
        json_escape(res->corrections[i].corrected, ec, sizeof(ec));
        json_escape(res->corrections[i].reason,    er, sizeof(er));
        printf("%s{\"wrong\":\"%s\",\"corrected\":\"%s\",\"reason\":\"%s\"}",
               i > 0 ? ", " : "", ew, ec, er);
    }
    printf("],\n");

    /* optimization tips */
    printf("  \"opt_tips\": [");
    for (int i = 0; i < res->opt_count; i++) {
        char em[512];
        json_escape(res->opt_tips[i].message, em, sizeof(em));
        printf("%s{\"priority\":%d,\"message\":\"%s\"}",
               i > 0 ? ", " : "", res->opt_tips[i].priority, em);
    }
    printf("]\n}\n");

    free(esql); free(edot); free(etxt); free(eexpl);
}

/* ---- main ---- */
int main(int argc, char *argv[]) {
    if (argc < 2) {
        /* No args: safe default */
        printf("{\"sql\":\"SELECT * FROM dataset LIMIT 50;\",\"ast_dot\":\"\",\"ast_text\":\"\","
               "\"explanation\":\"\",\"chart_type\":\"table\","
               "\"has_error\":false,\"errors\":[],\"corrections\":[],\"opt_tips\":[]}\n");
        return 0;
    }

    /* ---- Parse CLI ---- */
    const char *mode  = "query";
    const char *query = NULL;
    int schema_start  = -1;
    int legacy_cols   = 0;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--mode") == 0 && i + 1 < argc) {
            mode = argv[++i];
        } else if (strcmp(argv[i], "--schema-start") == 0 && i + 1 < argc) {
            schema_start = atoi(argv[++i]);
        } else if (query == NULL) {
            query = argv[i];
            if (schema_start == -1) {
                schema_start = i + 1;
                /* Legacy pairs have a type in position 3. A table schema has
                   a numeric column count there, even for a single table. */
                if (i + 3 < argc && atoi(argv[i+1]) > 0 && atoi(argv[i+1]) <= MAX_COLUMNS &&
                    argc - i - 2 == 2 * atoi(argv[i+1]) && !isdigit((unsigned char)argv[i+3][0])) {
                    legacy_cols  = atoi(argv[++i]);
                    schema_start = i + 1;
                }
            }
            break; /* Column names must never be interpreted as CLI options. */
        }

    }

    if (!query) query = "";

    /* ---- Load schema ---- */
    Schema schema;
    memset(&schema, 0, sizeof(Schema));
    if (schema_start >= 0 && schema_start < argc) {
        if (legacy_cols > 0)
            schema_from_args(argc, argv, schema_start, legacy_cols, &schema);
        else
            schema_from_args(argc, argv, schema_start, 0, &schema);
    }

    /* ---- Init result ---- */
    CompilerResult res;
    memset(&res, 0, sizeof(CompilerResult));
    strcpy(res.chart_type, "table");

    /* ---- NL mode: convert then fall through ---- */
    char converted_query[MAX_SQL_LEN];
    if (strcmp(mode, "nl") == 0) {
        nl_to_query(query, &schema, converted_query, sizeof(converted_query));
        query = converted_query;
    }

    /* ---- Lex + Parse ---- */
    Lexer   lex;
    lexer_init(&lex, query);
    ASTNode *ast = parse(&lex, &res);

    /* ---- Semantic analysis ---- */
    if (!res.has_error)
        semantic_analyze(ast, &schema, &res);

    /* ---- SQL generation ---- */
    generate_sql(ast, &schema, &res);

    /* ---- Optimization advisor ---- */
    analyze_optimization(ast, &schema, &res);

    /* ---- Explanation ---- */
    explain_query(ast, &res);

    /* ---- Chart recommendation ---- */
    recommend_chart(ast, &res);

    /* ---- AST output ---- */
    ast_to_dot(ast, res.ast_dot, MAX_DOT_LEN);
    int text_pos = 0;
    ast_to_text(ast, 0, res.ast_text, &text_pos, MAX_DOT_LEN);

    /* ---- Output JSON ---- */
    print_result_json(&res);

    ast_free(ast);
    return 0;
}
