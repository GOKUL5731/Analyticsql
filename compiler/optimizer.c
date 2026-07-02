/*
 * optimizer.c — Query optimization advisor.
 * Suggests indexes, filter-before-join, LIMIT, SELECT * avoidance, etc.
 * Also sets chart_type recommendation and explanation.
 */
#include <stdio.h>
#include <string.h>
#include "compiler.h"

/* ---- Helpers ---- */
static void add_tip(CompilerResult *res, int priority, const char *msg) {
    if (res->opt_count >= MAX_OPT_TIPS) return;
    OptimizationTip *tip = &res->opt_tips[res->opt_count++];
    tip->priority = priority;
    strncpy(tip->message, msg, 511);
    tip->message[511] = '\0';
}

static int ast_has_type(ASTNode *node, ASTType t) {
    if (!node) return 0;
    if (node->type == t) return 1;
    for (int i = 0; i < node->child_count; i++)
        if (ast_has_type(node->children[i], t)) return 1;
    return 0;
}

static int count_joins(ASTNode *sel) {
    int n = 0;
    for (int i = 0; i < sel->child_count; i++)
        if (sel->children[i]->type == AST_JOIN) n++;
    return n;
}

static int has_star_select(ASTNode *sel) {
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_COLUMN_LIST) {
            for (int j = 0; j < c->child_count; j++)
                if (c->children[j]->type == AST_STAR) return 1;
        }
    }
    return 0;
}

static int has_node_type(ASTNode *sel, ASTType t) {
    for (int i = 0; i < sel->child_count; i++)
        if (sel->children[i]->type == t) return 1;
    return 0;
}

static void collect_join_columns(ASTNode *sel, char cols[][64], int *n) {
    for (int i = 0; i < sel->child_count; i++) {
        ASTNode *c = sel->children[i];
        if (c->type == AST_JOIN && c->child_count > 0) {
            ASTNode *cond = c->children[0];
            if (cond->child_count > 0) {
                ASTNode *eq = cond->children[0];
                if (eq && eq->child_count >= 2) {
                    /* Store both sides as potential index candidates */
                    if (*n < MAX_JOINS * 2) {
                        strncpy(cols[(*n)++], eq->children[0]->value, 63);
                        strncpy(cols[(*n)++], eq->children[1]->value, 63);
                    }
                }
            }
        }
    }
}

/* ---- Main optimizer ---- */
void analyze_optimization(ASTNode *root, Schema *schema, CompilerResult *res) {
    (void)schema;
    if (!root) return;

    for (int s = 0; s < root->child_count; s++) {
        ASTNode *stmt = root->children[s];
        if (!stmt || stmt->type != AST_SELECT) continue;

        /* 1. SELECT * */
        if (has_star_select(stmt))
            add_tip(res, 2, "Avoid SELECT *: specify only the columns you need to reduce data transfer.");

        /* 2. Missing LIMIT for large scans */
        if (!has_node_type(stmt, AST_LIMIT) && !has_node_type(stmt, AST_GROUP_BY))
            add_tip(res, 3, "Add LIMIT to avoid full table scans during exploration.");

        /* 3. JOIN index suggestions */
        char join_cols[MAX_JOINS * 2][64];
        int jc = 0;
        collect_join_columns(stmt, join_cols, &jc);
        for (int i = 0; i < jc; i++) {
            char msg[256];
            const char *bare = strchr(join_cols[i], '.') ?
                               strchr(join_cols[i], '.') + 1 : join_cols[i];
            snprintf(msg, sizeof(msg),
                "Add an index on '%s' to speed up JOIN lookups.", bare);
            add_tip(res, 1, msg);
        }

        /* 4. WHERE column index suggestion */
        if (has_node_type(stmt, AST_WHERE))
            add_tip(res, 2, "Consider adding an index on WHERE-clause columns for faster filtering.");

        /* 5. Multiple JOINs */
        int njoins = count_joins(stmt);
        if (njoins >= 3)
            add_tip(res, 2, "3+ JOINs detected: verify join order — filter large tables first for better performance.");

        /* 6. ORDER BY without LIMIT */
        if (has_node_type(stmt, AST_ORDER_BY) && !has_node_type(stmt, AST_LIMIT))
            add_tip(res, 2, "ORDER BY without LIMIT sorts the entire result set — add LIMIT to speed up.");

        /* 7. HAVING without GROUP BY */
        if (has_node_type(stmt, AST_HAVING) && !has_node_type(stmt, AST_GROUP_BY))
            add_tip(res, 1, "HAVING clause without GROUP BY has no effect — did you mean WHERE?");
    }
}

/* ---- Query explanation ---- */
void explain_query(ASTNode *root, CompilerResult *res) {
    if (!root || root->child_count == 0) return;

    char *expl = res->explanation;
    int   max  = MAX_EXPL_LEN;
    expl[0] = '\0';

    for (int s = 0; s < root->child_count; s++) {
        ASTNode *stmt = root->children[s];
        if (!stmt) continue;

        if (stmt->type == AST_SELECT) {
            strncat(expl, "This query retrieves data", max - (int)strlen(expl) - 1);

            /* FROM */
            for (int i = 0; i < stmt->child_count; i++) {
                if (stmt->children[i]->type == AST_FROM) {
                    char tmp[128];
                    snprintf(tmp, sizeof(tmp), " from the '%s' table", stmt->children[i]->value);
                    strncat(expl, tmp, max - (int)strlen(expl) - 1);
                }
            }

            /* JOINs */
            for (int i = 0; i < stmt->child_count; i++) {
                ASTNode *c = stmt->children[i];
                if (c->type == AST_JOIN) {
                    char tmp[128];
                    snprintf(tmp, sizeof(tmp), ", joined with '%s'", c->value);
                    strncat(expl, tmp, max - (int)strlen(expl) - 1);
                }
            }

            /* WHERE */
            if (has_node_type(stmt, AST_WHERE))
                strncat(expl, ", filtered by a WHERE condition", max - (int)strlen(expl) - 1);

            /* GROUP BY */
            if (has_node_type(stmt, AST_GROUP_BY))
                strncat(expl, ", grouped into categories", max - (int)strlen(expl) - 1);

            /* HAVING */
            if (has_node_type(stmt, AST_HAVING))
                strncat(expl, " (further filtered by HAVING)", max - (int)strlen(expl) - 1);

            /* ORDER BY */
            for (int i = 0; i < stmt->child_count; i++) {
                ASTNode *c = stmt->children[i];
                if (c->type == AST_ORDER_BY) {
                    int has_desc = 0;
                    for (int j = 0; j < c->child_count; j++)
                        if (strcmp(c->children[j]->extra, "DESC") == 0) { has_desc = 1; break; }
                    strncat(expl, has_desc ? ", sorted from highest to lowest"
                                           : ", sorted in ascending order",
                            max - (int)strlen(expl) - 1);
                }
            }

            /* LIMIT */
            for (int i = 0; i < stmt->child_count; i++) {
                if (stmt->children[i]->type == AST_LIMIT) {
                    char tmp[64];
                    snprintf(tmp, sizeof(tmp), ", limited to %s rows", stmt->children[i]->value);
                    strncat(expl, tmp, max - (int)strlen(expl) - 1);
                }
            }

            strncat(expl, ".", max - (int)strlen(expl) - 1);

        } else if (stmt->type == AST_FORECAST) {
            strncat(expl, "This query forecasts future values using historical data.",
                    max - (int)strlen(expl) - 1);
        } else if (stmt->type == AST_PREDICT) {
            char tmp[256];
            snprintf(tmp, sizeof(tmp),
                "This query predicts '%s' using data from '%s'.", stmt->value, stmt->extra);
            strncat(expl, tmp, max - (int)strlen(expl) - 1);
        } else if (stmt->type == AST_ANOMALY) {
            strncat(expl, "This query detects anomalies (outliers) in the specified column.",
                    max - (int)strlen(expl) - 1);
        }
    }
}

/* ---- Chart type recommendation ---- */
void recommend_chart(ASTNode *root, CompilerResult *res) {
    strncpy(res->chart_type, "table", sizeof(res->chart_type)-1);
    if (!root) return;

    for (int s = 0; s < root->child_count; s++) {
        ASTNode *stmt = root->children[s];
        if (!stmt || stmt->type != AST_SELECT) continue;

        int has_time_col = 0, has_aggregate = 0, has_group = 0, num_groups = 0;

        /* Check column list */
        for (int i = 0; i < stmt->child_count; i++) {
            ASTNode *c = stmt->children[i];
            if (c->type == AST_COLUMN_LIST) {
                for (int j = 0; j < c->child_count; j++) {
                    ASTNode *col = c->children[j];
                    /* Check for time-related columns */
                    if (col->type == AST_IDENTIFIER) {
                        const char *v = col->value;
                        if (strstr(v,"month") || strstr(v,"year") || strstr(v,"date") ||
                            strstr(v,"time") || strstr(v,"day") || strstr(v,"week"))
                            has_time_col = 1;
                    }
                    if (col->type == AST_FUNCTION) has_aggregate = 1;
                }
            }
            if (c->type == AST_GROUP_BY) {
                has_group = 1;
                num_groups = c->child_count;
            }
        }

        /* Decision rules */
        if (stmt->type == AST_FORECAST) {
            strncpy(res->chart_type, "line", sizeof(res->chart_type)-1);
        } else if (has_time_col && has_aggregate) {
            strncpy(res->chart_type, "line", sizeof(res->chart_type)-1);
        } else if (has_group && has_aggregate && num_groups == 1) {
            strncpy(res->chart_type, "bar", sizeof(res->chart_type)-1);
        } else if (has_group && has_aggregate && num_groups >= 2) {
            strncpy(res->chart_type, "bar", sizeof(res->chart_type)-1);
        } else if (has_aggregate && !has_group) {
            strncpy(res->chart_type, "kpi", sizeof(res->chart_type)-1);
        } else {
            strncpy(res->chart_type, "table", sizeof(res->chart_type)-1);
        }
        break;  /* use first SELECT statement */
    }
}
