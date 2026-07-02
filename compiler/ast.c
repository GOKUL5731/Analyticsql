/*
 * ast.c — AST node creation, children management, DOT/text output.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "compiler.h"

static int dot_node_id = 0;

static const char *ast_type_name(ASTType t) {
    switch (t) {
        case AST_PROGRAM:        return "PROGRAM";
        case AST_LOAD:           return "LOAD";
        case AST_SELECT:         return "SELECT";
        case AST_FROM:           return "FROM";
        case AST_JOIN:           return "JOIN";
        case AST_WHERE:          return "WHERE";
        case AST_GROUP_BY:       return "GROUP BY";
        case AST_HAVING:         return "HAVING";
        case AST_ORDER_BY:       return "ORDER BY";
        case AST_LIMIT:          return "LIMIT";
        case AST_COLUMN_LIST:    return "COLUMNS";
        case AST_COLUMN:         return "COLUMN";
        case AST_ALIAS:          return "ALIAS";
        case AST_FUNCTION:       return "FUNCTION";
        case AST_BINARY_OP:      return "BINARY_OP";
        case AST_UNARY_OP:       return "UNARY_OP";
        case AST_IDENTIFIER:     return "IDENTIFIER";
        case AST_QUALIFIED:      return "QUALIFIED";
        case AST_LITERAL_STRING: return "STRING";
        case AST_LITERAL_NUMBER: return "NUMBER";
        case AST_STAR:           return "*";
        case AST_JOIN_COND:      return "JOIN_COND";
        case AST_ORDER_ITEM:     return "ORDER_ITEM";
        case AST_FORECAST:       return "FORECAST";
        case AST_PREDICT:        return "PREDICT";
        case AST_ANOMALY:        return "ANOMALY";
        case AST_TREND:          return "TREND";
        case AST_KPI:            return "KPI";
        default:                 return "UNKNOWN";
    }
}

ASTNode *ast_new(ASTType type, const char *value) {
    ASTNode *node = (ASTNode *)calloc(1, sizeof(ASTNode));
    if (!node) { fprintf(stderr, "OOM\n"); exit(1); }
    node->type        = type;
    node->child_count = 0;
    strncpy(node->value, value ? value : "", MAX_LEXEME - 1);
    node->extra[0] = '\0';
    return node;
}

void ast_add_child(ASTNode *parent, ASTNode *child) {
    if (!parent || !child) return;
    if (parent->child_count >= MAX_CHILDREN) return;
    parent->children[parent->child_count++] = child;
}

void ast_free(ASTNode *node) {
    if (!node) return;
    for (int i = 0; i < node->child_count; i++)
        ast_free(node->children[i]);
    free(node);
}

/* ---- Graphviz DOT output ---- */

static void dot_escape(const char *src, char *dst, int max) {
    int j = 0;
    for (int i = 0; src[i] && j < max - 2; i++) {
        if (src[i] == '"')  { dst[j++] = '\\'; dst[j++] = '"'; }
        else if (src[i] == '<')  { dst[j++] = '&'; if(j < max-4){dst[j++]='l';dst[j++]='t';dst[j++]=';';} }
        else dst[j++] = src[i];
    }
    dst[j] = '\0';
}

static void dot_node(ASTNode *node, int id, char *buf, int *pos, int max) {
    char label[512], esc_val[MAX_LEXEME*2], esc_type[64];
    dot_escape(ast_type_name(node->type), esc_type, sizeof(esc_type));
    dot_escape(node->value, esc_val, sizeof(esc_val));

    if (node->value[0])
        snprintf(label, sizeof(label), "%s\\n%s", esc_type, esc_val);
    else
        snprintf(label, sizeof(label), "%s", esc_type);

    /* Pick color by category */
    const char *color = "#4A90E2";
    if (node->type == AST_FUNCTION)      color = "#E67E22";
    if (node->type == AST_BINARY_OP)     color = "#9B59B6";
    if (node->type == AST_LITERAL_STRING || node->type == AST_LITERAL_NUMBER) color = "#27AE60";
    if (node->type == AST_IDENTIFIER || node->type == AST_QUALIFIED) color = "#1ABC9C";

    *pos += snprintf(buf + *pos, max - *pos,
        "  n%d [label=\"%s\", style=filled, fillcolor=\"%s\", fontcolor=white, fontname=\"Helvetica\"];\n",
        id, label, color);
}

static int dot_recurse(ASTNode *node, char *buf, int *pos, int max) {
    if (!node) return -1;
    int my_id = dot_node_id++;
    dot_node(node, my_id, buf, pos, max);
    for (int i = 0; i < node->child_count; i++) {
        int child_id = dot_recurse(node->children[i], buf, pos, max);
        if (child_id >= 0)
            *pos += snprintf(buf + *pos, max - *pos,
                "  n%d -> n%d;\n", my_id, child_id);
    }
    return my_id;
}

void ast_to_dot(ASTNode *root, char *buf, int max) {
    dot_node_id = 0;
    int pos = 0;
    pos += snprintf(buf + pos, max - pos,
        "digraph AST {\n"
        "  rankdir=TB;\n"
        "  graph [bgcolor=\"#1e1e1e\", fontname=\"Helvetica\"];\n"
        "  node  [shape=box, rounded=true, margin=0.2];\n"
        "  edge  [color=\"#888888\"];\n");
    dot_recurse(root, buf, &pos, max);
    if (pos < max - 4)
        strcat(buf, "}\n");
}

/* ---- Text tree output ---- */
void ast_to_text(ASTNode *node, int depth, char *buf, int *pos, int max) {
    if (!node || *pos >= max - 4) return;

    const char *indent_chars = "  ";
    for (int i = 0; i < depth && *pos < max - 4; i++)
        *pos += snprintf(buf + *pos, max - *pos, "%s", indent_chars);

    if (node->value[0])
        *pos += snprintf(buf + *pos, max - *pos, "[%s: %s]\n",
                         ast_type_name(node->type), node->value);
    else
        *pos += snprintf(buf + *pos, max - *pos, "[%s]\n",
                         ast_type_name(node->type));

    for (int i = 0; i < node->child_count; i++)
        ast_to_text(node->children[i], depth + 1, buf, pos, max);
}
