/*
 * sql_generator.c — Walk the AST and emit standard SQL.
 * Handles: SELECT, multi-JOIN, WHERE, GROUP BY, HAVING, ORDER BY, LIMIT.
 * FORECAST/PREDICT/ANOMALY emit a special-tagged SQL comment + fallback SELECT.
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "compiler.h"

/* ---- Buffer append helper ---- */
static void sql_append(char *buf, int max, const char *s) {
    int cur = (int)strlen(buf);
    int rem = max - cur - 1;
    if (rem <= 0) return;
    strncat(buf, s, rem);
}

static void sql_appendf(char *buf, int max, const char *fmt, ...) {
    char tmp[512];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(tmp, sizeof(tmp), fmt, ap);
    va_end(ap);
    sql_append(buf, max, tmp);
}

/* ---- Emit an expression node ---- */
static void emit_expr(ASTNode *node, char *buf, int max) {
    if (!node) return;

    switch (node->type) {
        case AST_STAR:
            sql_append(buf, max, "*");
            break;
        case AST_LITERAL_NUMBER:
            sql_append(buf, max, node->value);
            break;
        case AST_LITERAL_STRING:
            if (strcmp(node->value, "NULL") == 0)
                sql_append(buf, max, "NULL");
            else
                sql_appendf(buf, max, "'%s'", node->value);
            break;
        case AST_IDENTIFIER:
            sql_append(buf, max, node->value);
            break;
        case AST_QUALIFIED:
            sql_append(buf, max, node->value);  /* already "table.col" */
            break;
        case AST_FUNCTION:
        {
            char fn[32];
            strncpy(fn, node->value, 31);
            for (int i = 0; fn[i]; i++) fn[i] = (char)toupper((unsigned char)fn[i]);
            sql_appendf(buf, max, "%s(", fn);
            if (node->child_count > 0)
                emit_expr(node->children[0], buf, max);
            sql_append(buf, max, ")");
        }
            break;
        case AST_BINARY_OP:
            if (node->child_count >= 2) {
                sql_append(buf, max, "(");
                emit_expr(node->children[0], buf, max);
                sql_appendf(buf, max, " %s ", node->value);
                emit_expr(node->children[1], buf, max);
                sql_append(buf, max, ")");
            }
            break;
        case AST_UNARY_OP:
            sql_appendf(buf, max, "%s", node->value);
            if (node->child_count > 0)
                emit_expr(node->children[0], buf, max);
            break;
        case AST_ALIAS:
            if (node->child_count > 0)
                emit_expr(node->children[0], buf, max);
            sql_appendf(buf, max, " AS %s", node->value);
            break;
        case AST_COLUMN_LIST:
            /* IN (...) list */
            sql_append(buf, max, "(");
            for (int i = 0; i < node->child_count; i++) {
                if (i > 0) sql_append(buf, max, ", ");
                emit_expr(node->children[i], buf, max);
            }
            sql_append(buf, max, ")");
            break;
        default:
            sql_append(buf, max, node->value);
            break;
    }
}

/* ---- Emit SELECT column list ---- */
static void emit_select_list(ASTNode *col_list, char *buf, int max) {
    for (int i = 0; i < col_list->child_count; i++) {
        if (i > 0) sql_append(buf, max, ", ");
        emit_expr(col_list->children[i], buf, max);
    }
}

/* ---- Emit a complete SELECT statement ---- */
static void emit_select(ASTNode *sel, char *buf, int max) {
    sql_append(buf, max, "SELECT ");
    if (sel->extra[0] && strcmp(sel->extra, "DISTINCT") == 0)
        sql_append(buf, max, "DISTINCT ");

    /* Find and emit column list (first child of type COLUMN_LIST) */
    int has_cols = 0;
    for (int i = 0; i < sel->child_count; i++) {
        if (sel->children[i]->type == AST_COLUMN_LIST) {
            emit_select_list(sel->children[i], buf, max);
            has_cols = 1;
            break;
        }
    }
    if (!has_cols) sql_append(buf, max, "*");

    /* FROM */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_FROM) {
            sql_appendf(buf, max, "\nFROM %s", c->value);
            if (c->extra[0])
                sql_appendf(buf, max, " AS %s", c->extra);
        }
    }

    /* JOINs */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_JOIN) {
            const char *jtype = c->extra[0] ? c->extra : "INNER";
            sql_appendf(buf, max, "\n%s JOIN %s", jtype, c->value);
            if (c->child_count > 0 && c->children[0]->type == AST_JOIN_COND) {
                sql_append(buf, max, " ON ");
                if (c->children[0]->child_count > 0)
                    emit_expr(c->children[0]->children[0], buf, max);
            }
        }
    }

    /* WHERE */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_WHERE && c->child_count > 0) {
            sql_append(buf, max, "\nWHERE ");
            emit_expr(c->children[0], buf, max);
        }
    }

    /* GROUP BY */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_GROUP_BY) {
            sql_append(buf, max, "\nGROUP BY ");
            for (int j = 0; j < c->child_count; j++) {
                if (j > 0) sql_append(buf, max, ", ");
                emit_expr(c->children[j], buf, max);
            }
        }
    }

    /* HAVING */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_HAVING && c->child_count > 0) {
            sql_append(buf, max, "\nHAVING ");
            emit_expr(c->children[0], buf, max);
        }
    }

    /* ORDER BY */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_ORDER_BY) {
            sql_append(buf, max, "\nORDER BY ");
            for (int j = 0; j < c->child_count; j++) {
                if (j > 0) sql_append(buf, max, ", ");
                ASTNode *item = c->children[j];
                if (item->child_count > 0)
                    emit_expr(item->children[0], buf, max);
                if (item->extra[0])
                    sql_appendf(buf, max, " %s", item->extra);
            }
        }
    }

    /* LIMIT */
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_LIMIT)
            sql_appendf(buf, max, "\nLIMIT %s", c->value);
    }
}

/* ---- Main SQL generator ---- */
void generate_sql(ASTNode *root, Schema *schema, CompilerResult *res) {
    (void)schema;  /* may be used later for name-qualification */
    char *buf = res->sql;
    int   max = MAX_SQL_LEN;
    buf[0] = '\0';

    if (!root) {
        sql_append(buf, max, "SELECT * FROM dataset LIMIT 50;");
        return;
    }

    for (int i = 0; i < root->child_count; i++) {
        ASTNode *stmt = root->children[i];
        if (!stmt) continue;

        if (i > 0) sql_append(buf, max, "\n\n");

        switch (stmt->type) {
            case AST_SELECT:
                emit_select(stmt, buf, max);
                sql_append(buf, max, ";");
                break;

            case AST_LOAD:
                /* LOAD is handled by Python; emit a comment */
                sql_appendf(buf, max, "-- LOAD '%s' AS %s", stmt->value, stmt->extra);
                break;

            case AST_FORECAST:
            {
                /* Tag output so Python invokes forecast_engine */
                const char *metric_val = "amount";
                const char *tbl_val    = "dataset";
                const char *periods    = "6";

                if (stmt->child_count > 0) {
                    ASTNode *m = stmt->children[0];
                    if (m->type == AST_FUNCTION && m->child_count > 0)
                        metric_val = m->children[0]->value;
                    else
                        metric_val = m->value;
                }

                for (int j = 1; j < stmt->child_count; j++) {
                    ASTNode *c = stmt->children[j];
                    if (c->type == AST_FROM) {
                        tbl_val = c->value;
                    } else if (c->type == AST_LIMIT) {
                        periods = c->value;
                    }
                }

                sql_appendf(buf, max,
                    "-- __FORECAST__ metric=%s table=%s periods=%s",
                    metric_val, tbl_val, periods);
                /* Fallback regular SELECT */
                sql_appendf(buf, max,
                    "\nSELECT * FROM %s LIMIT 100;", tbl_val);
            }
                break;

            case AST_PREDICT:
                sql_appendf(buf, max,
                    "-- __PREDICT__ target=%s source=%s\nSELECT * FROM %s LIMIT 100;",
                    stmt->value, stmt->extra, stmt->extra);
                break;

            case AST_ANOMALY:
            {
                const char *col = "amount";
                const char *tbl = "dataset";
                for (int j = 0; j < stmt->child_count; j++) {
                    ASTNode *c = stmt->children[j];
                    if (c->type == AST_IDENTIFIER || c->type == AST_QUALIFIED) {
                        col = c->value;
                    } else if (c->type == AST_FROM) {
                        tbl = c->value;
                    }
                }
                sql_appendf(buf, max,
                    "-- __ANOMALY__ column=%s table=%s\nSELECT * FROM %s LIMIT 500;",
                    col, tbl, tbl);
            }
                break;

            case AST_KPI:
            {
                const char *kpi_name = stmt->value;
                sql_appendf(buf, max, "-- __KPI__ name=%s\nSELECT ", kpi_name);
                if (stmt->child_count > 0)
                    emit_expr(stmt->children[0], buf, max);
                sql_appendf(buf, max, " AS %s;", kpi_name);
            }
                break;

            default:
                sql_append(buf, max, "SELECT * FROM dataset LIMIT 50;");
                break;
        }
    }

    if (buf[0] == '\0')
        sql_append(buf, max, "SELECT * FROM dataset LIMIT 50;");
}
