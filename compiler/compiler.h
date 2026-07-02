/*
 * compiler.h — Master header for AnalyticsQL Compiler
 * Defines all token types, AST node types, schema types, and result types.
 */
#ifndef COMPILER_H
#define COMPILER_H

#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include <ctype.h>

/* ---- Portable case-insensitive string compare (MSYS2 / MinGW C11) ---- */
#if defined(_WIN32) || defined(__MINGW32__) || defined(__MINGW64__)
  #ifndef strcasecmp
    #define strcasecmp  _stricmp
  #endif
  #ifndef strncasecmp
    #define strncasecmp _strnicmp
  #endif
#endif

/* ===== SIZES ===== */
#define MAX_LEXEME      256
#define MAX_COLUMNS     128
#define MAX_TABLES      32
#define MAX_CHILDREN    32
#define MAX_ERRORS      64
#define MAX_CORRECTIONS 32
#define MAX_OPT_TIPS    16
#define MAX_JOINS       8
#define MAX_SQL_LEN     8192
#define MAX_DOT_LEN     16384
#define MAX_EXPL_LEN    4096

/* ===== TOKEN TYPES ===== */
typedef enum {
    /* DML Keywords */
    TK_SELECT, TK_FROM, TK_WHERE, TK_JOIN, TK_ON,
    TK_GROUP, TK_BY, TK_ORDER, TK_HAVING, TK_LIMIT,
    TK_AS, TK_AND, TK_OR, TK_NOT, TK_IN, TK_LIKE,
    TK_IS, TK_NULL, TK_DISTINCT, TK_ASC, TK_DESC,
    TK_INNER, TK_LEFT, TK_RIGHT, TK_OUTER, TK_FULL,
    TK_UNION, TK_WITH, TK_CASE, TK_WHEN, TK_THEN,
    TK_ELSE, TK_END,

    /* Analytics keywords */
    TK_LOAD, TK_FORECAST, TK_PREDICT, TK_ANOMALY,
    TK_DETECT, TK_TREND, TK_NEXT, TK_MONTHS, TK_YEARS,
    TK_USING, TK_FOR, TK_CHART, TK_KPI, TK_CLASSIFY,
    TK_INTO, TK_CLUSTER, TK_SHOW, TK_TOP, TK_ANOMALY_DETECT,

    /* Aggregate/Date functions */
    TK_SUM, TK_AVG, TK_COUNT, TK_MIN, TK_MAX,
    TK_YEAR, TK_MONTH, TK_DAY, TK_COALESCE, TK_IFNULL,

    /* Literals */
    TK_IDENTIFIER, TK_STRING, TK_NUMBER,

    /* Operators & punctuation */
    TK_DOT, TK_COMMA, TK_SEMICOLON,
    TK_LPAREN, TK_RPAREN,
    TK_STAR, TK_PLUS, TK_MINUS, TK_SLASH, TK_PERCENT,
    TK_EQ, TK_NEQ, TK_LT, TK_GT, TK_LTE, TK_GTE,

    TK_EOF,
    TK_UNKNOWN
} TokenType;

typedef struct {
    TokenType type;
    char      lexeme[MAX_LEXEME];
    int       line;
    int       col;
} Token;

/* ===== LEXER ===== */
typedef struct {
    const char *src;
    int         pos;
    int         line;
    int         col;
    Token       lookahead;
    int         has_lookahead;
} Lexer;

/* ===== AST NODE TYPES ===== */
typedef enum {
    AST_PROGRAM,
    AST_LOAD,
    AST_SELECT,
    AST_FROM,
    AST_JOIN,
    AST_WHERE,
    AST_GROUP_BY,
    AST_HAVING,
    AST_ORDER_BY,
    AST_LIMIT,
    AST_COLUMN_LIST,
    AST_COLUMN,
    AST_ALIAS,
    AST_FUNCTION,
    AST_BINARY_OP,
    AST_UNARY_OP,
    AST_IDENTIFIER,
    AST_QUALIFIED,       /* table.column */
    AST_LITERAL_STRING,
    AST_LITERAL_NUMBER,
    AST_STAR,
    AST_JOIN_COND,
    AST_ORDER_ITEM,
    AST_FORECAST,
    AST_PREDICT,
    AST_ANOMALY,
    AST_TREND,
    AST_KPI
} ASTType;

typedef struct ASTNode {
    ASTType          type;
    char             value[MAX_LEXEME];   /* main value/lexeme */
    char             extra[MAX_LEXEME];   /* alias, ASC/DESC, join type */
    struct ASTNode  *children[MAX_CHILDREN];
    int              child_count;
} ASTNode;

/* ===== SCHEMA ===== */
typedef struct {
    char name[64];
    char type[32];   /* TEXT, INTEGER, REAL */
} ColumnSchema;

typedef struct {
    char         table_name[64];
    ColumnSchema columns[MAX_COLUMNS];
    int          column_count;
} TableSchema;

typedef struct {
    TableSchema tables[MAX_TABLES];
    int         table_count;
} Schema;

/* ===== COMPILER RESULT ===== */
typedef struct {
    char wrong[MAX_LEXEME];
    char corrected[MAX_LEXEME];
    char reason[256];
} Correction;

typedef struct {
    char message[512];
    int  priority;   /* 1=high 2=medium 3=low */
} OptimizationTip;

typedef struct {
    char            sql[MAX_SQL_LEN];
    char            ast_dot[MAX_DOT_LEN];
    char            ast_text[MAX_DOT_LEN];
    char            explanation[MAX_EXPL_LEN];
    char            chart_type[32];
    Correction      corrections[MAX_CORRECTIONS];
    int             correction_count;
    OptimizationTip opt_tips[MAX_OPT_TIPS];
    int             opt_count;
    char            errors[MAX_ERRORS][512];
    int             error_count;
    int             has_error;
} CompilerResult;

/* ===== FUNCTION DECLARATIONS ===== */

/* Lexer */
void        lexer_init(Lexer *lex, const char *src);
Token       lexer_next(Lexer *lex);
Token       lexer_peek(Lexer *lex);
char        lexer_src_peek_after_ws(Lexer *lex);
const char *token_type_name(TokenType t);

/* AST */
ASTNode *ast_new(ASTType type, const char *value);
void     ast_add_child(ASTNode *parent, ASTNode *child);
void     ast_free(ASTNode *node);
void     ast_to_dot(ASTNode *root, char *buf, int max);
void     ast_to_text(ASTNode *node, int depth, char *buf, int *pos, int max);

/* Parser */
ASTNode *parse(Lexer *lex, CompilerResult *result);

/* Levenshtein */
int  levenshtein(const char *a, const char *b);
void best_match(const char *word, char candidates[][64], int n, char *out);

/* Semantic */
void semantic_analyze(ASTNode *root, Schema *schema, CompilerResult *result);

/* SQL Generator */
void generate_sql(ASTNode *root, Schema *schema, CompilerResult *result);

/* Optimizer */
void analyze_optimization(ASTNode *root, Schema *schema, CompilerResult *result);

/* Explainer */
void explain_query(ASTNode *root, CompilerResult *result);

/* Chart recommender */
void recommend_chart(ASTNode *root, CompilerResult *result);

/* Natural Language */
void nl_to_query(const char *input, Schema *schema, char *out_query, int max_len);

/* Schema from CLI args */
void schema_from_args(int argc, char *argv[], int start, int col_count, Schema *schema);

#endif /* COMPILER_H */