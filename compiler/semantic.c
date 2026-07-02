#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "compiler.h"

static void sem_error(CompilerResult *res, const char *msg) {
    if (res->error_count >= MAX_ERRORS) return;
    strncpy(res->errors[res->error_count++], msg, 511);
    res->errors[res->error_count-1][511] = '\0';
    res->has_error = 1;
}

static void add_correction(CompilerResult *res, const char *wrong, const char *right, const char *reason) {
    if (res->correction_count >= MAX_CORRECTIONS) return;
    Correction *c = &res->corrections[res->correction_count++];
    strncpy(c->wrong,     wrong,  MAX_LEXEME-1);
    strncpy(c->corrected, right,  MAX_LEXEME-1);
    strncpy(c->reason,    reason, 255);
}

static TableSchema *find_table(Schema *schema, const char *name) {
    for (int i = 0; i < schema->table_count; i++)
        if (strcasecmp(schema->tables[i].table_name, name) == 0)
            return &schema->tables[i];
    return NULL;
}

static int get_all_columns(TableSchema *tbl, char cols[][64]) {
    for (int i = 0; i < tbl->column_count; i++)
        strncpy(cols[i], tbl->columns[i].name, 63);
    return tbl->column_count;
}

static ColumnSchema *find_column(TableSchema *tbl, const char *col_name) {
    for (int i = 0; i < tbl->column_count; i++)
        if (strcasecmp(tbl->columns[i].name, col_name) == 0)
            return &tbl->columns[i];
    return NULL;
}

static int is_numeric_type(const char *type) {
    return (strncasecmp(type, "INT", 3) == 0 ||
            strncasecmp(type, "REAL", 4) == 0 ||
            strncasecmp(type, "FLOAT", 5) == 0 ||
            strncasecmp(type, "DOUBLE", 6) == 0 ||
            strncasecmp(type, "NUMERIC", 7) == 0 ||
            strncasecmp(type, "DECIMAL", 7) == 0);
}

static void validate_identifier(
    ASTNode *node,
    Schema  *schema,
    const char *active_table, /* primary FROM table */
    char active_joins[][64],  /* joined table names */
    int join_count,
    CompilerResult *res)
{
    if (!node) return;

    const char *name = node->value;

    /* Qualified: table.column */
    if (node->type == AST_QUALIFIED) {
        char tbl[MAX_LEXEME], col[MAX_LEXEME];
        char *dot = strchr(name, '.');
        if (!dot) return;
        int tlen = (int)(dot - name);
        strncpy(tbl, name, tlen); tbl[tlen] = '\0';
        strncpy(col, dot + 1, MAX_LEXEME-1);

        TableSchema *ts = find_table(schema, tbl);
        if (!ts) {
            char err[512], suggestion[64];
            char all_tables[MAX_TABLES][64];
            for (int i = 0; i < schema->table_count; i++)
                strncpy(all_tables[i], schema->tables[i].table_name, 63);
            best_match(tbl, all_tables, schema->table_count, suggestion);
            if (suggestion[0])
                snprintf(err, sizeof(err),
                    "Semantic: table '%s' not found. Did you mean '%s'?", tbl, suggestion);
            else
                snprintf(err, sizeof(err), "Semantic: table '%s' not found.", tbl);
            sem_error(res, err);
            if (suggestion[0]) add_correction(res, tbl, suggestion, "table name");
            return;
        }
        ColumnSchema *cs = find_column(ts, col);
        if (!cs) {
            char err[512], suggestion[64];
            char cols[MAX_COLUMNS][64];
            int nc = get_all_columns(ts, cols);
            best_match(col, cols, nc, suggestion);
            if (suggestion[0])
                snprintf(err, sizeof(err),
                    "Semantic: column '%s' not found in '%s'. Did you mean '%s'?", col, tbl, suggestion);
            else
                snprintf(err, sizeof(err),
                    "Semantic: column '%s' not found in table '%s'.", col, tbl);
            sem_error(res, err);
            if (suggestion[0]) add_correction(res, col, suggestion, "column name");
        }
        return;
    }

   
    if (node->type != AST_IDENTIFIER) return;
    if (schema->table_count == 0) return;
    int found = 0;
    TableSchema *ts = find_table(schema, active_table);
    if (ts && find_column(ts, name)) found = 1;

    for (int j = 0; j < join_count && !found; j++) {
        TableSchema *jts = find_table(schema, active_joins[j]);
        if (jts && find_column(jts, name)) found = 1;
    }

    if (!found) {
        if (find_table(schema, name)) return;
        char all_cols[MAX_COLUMNS * MAX_TABLES][64];
        int total = 0;
        if (ts)
            for (int i = 0; i < ts->column_count && total < MAX_COLUMNS*MAX_TABLES; i++)
                strncpy(all_cols[total++], ts->columns[i].name, 63);
        for (int j = 0; j < join_count; j++) {
            TableSchema *jts = find_table(schema, active_joins[j]);
            if (jts)
                for (int i = 0; i < jts->column_count && total < MAX_COLUMNS*MAX_TABLES; i++)
                    strncpy(all_cols[total++], jts->columns[i].name, 63);
        }

        char suggestion[64];
        best_match(name, all_cols, total, suggestion);
        char err[512];
        if (suggestion[0])
            snprintf(err, sizeof(err),
                "Semantic: column '%s' not found. Did you mean '%s'?", name, suggestion);
        else
            snprintf(err, sizeof(err),
                "Semantic: column '%s' not found in active tables.", name);
        sem_error(res, err);
        if (suggestion[0]) add_correction(res, name, suggestion, "column name");
    }
}
static void validate_ast_identifiers(
    ASTNode *node,
    Schema  *schema,
    const char *active_table,
    char active_joins[][64],
    int join_count,
    CompilerResult *res)
{
    if (!node) return;

    if (node->type == AST_IDENTIFIER || node->type == AST_QUALIFIED)
        validate_identifier(node, schema, active_table, active_joins, join_count, res);
    for (int i = 0; i < node->child_count; i++)
        validate_ast_identifiers(node->children[i], schema, active_table, active_joins, join_count, res);
}
static void validate_aggregate_types(ASTNode *node, Schema *schema, CompilerResult *res) {
    if (!node) return;
    if (node->type == AST_FUNCTION) {
        char fn[32]; strncpy(fn, node->value, 31);
        for (int i = 0; fn[i]; i++) fn[i] = (char)toupper((unsigned char)fn[i]);

        if (strcmp(fn,"SUM")==0 || strcmp(fn,"AVG")==0 ||
            strcmp(fn,"MIN")==0 || strcmp(fn,"MAX")==0) {
            if (node->child_count > 0) {
                ASTNode *arg = node->children[0];
                const char *col_name = (arg->type == AST_IDENTIFIER || arg->type == AST_QUALIFIED)
                                        ? arg->value : NULL;
                if (col_name) {
                    const char *bare = strchr(col_name, '.');
                    if (bare) bare++; else bare = col_name;
                    for (int t = 0; t < schema->table_count; t++) {
                        ColumnSchema *cs = find_column(&schema->tables[t], bare);
                        if (cs && !is_numeric_type(cs->type)) {
                            char err[512];
                            snprintf(err, sizeof(err),
                                "Semantic: %s(%s) — '%s' is type %s (not numeric).",
                                fn, col_name, bare, cs->type);
                            sem_error(res, err);
                        }
                    }
                }
            }
        }
    }
    for (int i = 0; i < node->child_count; i++)
        validate_aggregate_types(node->children[i], schema, res);
}
void semantic_analyze(ASTNode *root, Schema *schema, CompilerResult *res) {
    if (!root || schema->table_count == 0) return;

    for (int s = 0; s < root->child_count; s++) {
        ASTNode *stmt = root->children[s];
        if (!stmt || stmt->type != AST_SELECT) continue;
        char active_table[64] = "";
        char active_joins[MAX_JOINS][64];
        int  join_count = 0;

        for (int c = 0; c < stmt->child_count; c++) {
            ASTNode *child = stmt->children[c];
            if (child->type == AST_FROM) {
                strncpy(active_table, child->value, 63);
                if (!find_table(schema, child->value)) {
                    char err[512], suggestion[64];
                    char all_tables[MAX_TABLES][64];
                    for (int i = 0; i < schema->table_count; i++)
                        strncpy(all_tables[i], schema->tables[i].table_name, 63);
                    best_match(child->value, all_tables, schema->table_count, suggestion);
                    if (suggestion[0])
                        snprintf(err, sizeof(err),
                            "Semantic: table '%s' not found. Did you mean '%s'?", child->value, suggestion);
                    else
                        snprintf(err, sizeof(err), "Semantic: table '%s' not found.", child->value);
                    sem_error(res, err);
                    if (suggestion[0]) add_correction(res, child->value, suggestion, "table name");
                }
            } else if (child->type == AST_JOIN && join_count < MAX_JOINS) {
                /* Extract bare join table name (before AS) */
                char jtbl[64]; strncpy(jtbl, child->value, 63);
                char *sp = strchr(jtbl, ' '); if (sp) *sp = '\0';
                strncpy(active_joins[join_count++], jtbl, 63);

                if (!find_table(schema, jtbl)) {
                    char err[512];
                    snprintf(err, sizeof(err), "Semantic: joined table '%s' not found.", jtbl);
                    sem_error(res, err);
                }
            }
        }
        validate_ast_identifiers(stmt, schema, active_table, active_joins, join_count, res);
        validate_aggregate_types(stmt, schema, res);
    }
}
