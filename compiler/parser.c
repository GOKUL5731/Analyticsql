/*
 * parser.c — Recursive-descent parser for AnalyticsQL.
 *
 * Grammar (simplified):
 *   program      -> statement* EOF
 *   statement    -> load_stmt | select_stmt | forecast_stmt |
 *                   predict_stmt | anomaly_stmt | kpi_stmt
 *   select_stmt  -> SELECT select_list FROM table_ref join* where?
 *                   group_by? having? order_by? limit? ';'
 *   join         -> [INNER|LEFT|RIGHT|FULL] JOIN IDENTIFIER [AS id] ON condition
 *   where        -> WHERE condition
 *   condition    -> expr (AND|OR expr)*
 *   expr         -> comparison
 *   comparison   -> term ((=|!=|<|>|<=|>=|LIKE|IN|IS) term)*
 *   term         -> factor ((+|-) factor)*
 *   factor       -> unary ((*|/) unary)*
 *   unary        -> [-] primary
 *   primary      -> NUMBER | STRING | func_call | qualified_id | '(' expr ')'
 *   func_call    -> (SUM|AVG|COUNT|MIN|MAX|YEAR|MONTH|DAY) '(' expr | '*' ')'
 *   qualified_id -> IDENTIFIER ['.' IDENTIFIER]
 */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "compiler.h"

/* ---- Error helpers ---- */
static void parser_error(CompilerResult *res, Token tok, const char *msg) {
    if (res->error_count >= MAX_ERRORS) return;
    snprintf(res->errors[res->error_count++], 512,
             "Parse error at line %d col %d near '%s': %s",
             tok.line, tok.col, tok.lexeme, msg);
    res->has_error = 1;
}

/* ---- Token helpers ---- */
static Token expect(Lexer *lex, TokenType type, CompilerResult *res) {
    Token t = lexer_next(lex);
    if (t.type != type) {
        char msg[256];
        snprintf(msg, sizeof(msg), "expected '%s', got '%s'",
                 token_type_name(type), t.lexeme);
        parser_error(res, t, msg);
    }
    return t;
}

static int match(Lexer *lex, TokenType type) {
    if (lexer_peek(lex).type == type) {
        lexer_next(lex);
        return 1;
    }
    return 0;
}

static int peek_is(Lexer *lex, TokenType type) {
    return lexer_peek(lex).type == type;
}

/* ---- Forward declarations ---- */
static ASTNode *parse_select_stmt(Lexer *lex, CompilerResult *res);
static ASTNode *parse_expression(Lexer *lex, CompilerResult *res);
static ASTNode *parse_condition(Lexer *lex, CompilerResult *res);

/* ---- Primary expression ---- */
static int is_func_keyword(TokenType t) {
    return t == TK_SUM || t == TK_AVG || t == TK_COUNT ||
           t == TK_MIN || t == TK_MAX || t == TK_YEAR  ||
           t == TK_MONTH || t == TK_DAY || t == TK_COALESCE ||
           t == TK_IFNULL;
}

static ASTNode *parse_primary(Lexer *lex, CompilerResult *res) {
    Token t = lexer_peek(lex);

    /* Parenthesised expression */
    if (t.type == TK_LPAREN) {
        lexer_next(lex);
        ASTNode *inner = parse_expression(lex, res);
        expect(lex, TK_RPAREN, res);
        return inner;
    }

    /* Unary minus */
    if (t.type == TK_MINUS) {
        lexer_next(lex);
        ASTNode *node = ast_new(AST_UNARY_OP, "-");
        ast_add_child(node, parse_primary(lex, res));
        return node;
    }

    /* Number literal */
    if (t.type == TK_NUMBER) {
        lexer_next(lex);
        return ast_new(AST_LITERAL_NUMBER, t.lexeme);
    }

    /* String literal */
    if (t.type == TK_STRING) {
        lexer_next(lex);
        return ast_new(AST_LITERAL_STRING, t.lexeme);
    }

    /* NULL */
    if (t.type == TK_NULL) {
        lexer_next(lex);
        return ast_new(AST_LITERAL_STRING, "NULL");
    }

    /* Star (SELECT * or COUNT(*)) */
    if (t.type == TK_STAR) {
        lexer_next(lex);
        return ast_new(AST_STAR, "*");
    }

    /* Aggregate / scalar function */
    if (is_func_keyword(t.type) && lexer_src_peek_after_ws(lex) == '(') {
        lexer_next(lex);
        ASTNode *fn = ast_new(AST_FUNCTION, t.lexeme);
        expect(lex, TK_LPAREN, res);
        if (peek_is(lex, TK_STAR)) {
            lexer_next(lex);
            ast_add_child(fn, ast_new(AST_STAR, "*"));
        } else {
            ast_add_child(fn, parse_expression(lex, res));
        }
        expect(lex, TK_RPAREN, res);
        return fn;
    }

    /* Identifier or table.column */
    if (t.type == TK_IDENTIFIER || t.type == TK_MONTH || t.type == TK_YEAR) {
        lexer_next(lex);
        if (peek_is(lex, TK_DOT)) {
            lexer_next(lex); /* consume dot */
            Token col = lexer_next(lex);
            char qualified[MAX_LEXEME];
            snprintf(qualified, sizeof(qualified), "%s.%s", t.lexeme, col.lexeme);
            return ast_new(AST_QUALIFIED, qualified);
        }
        return ast_new(AST_IDENTIFIER, t.lexeme);
    }

    /* Fallback — consume unknown and return error node */
    lexer_next(lex);
    parser_error(res, t, "unexpected token in expression");
    return ast_new(AST_IDENTIFIER, t.lexeme);
}

/* ---- Factor: * / % ---- */
static ASTNode *parse_factor(Lexer *lex, CompilerResult *res) {
    ASTNode *left = parse_primary(lex, res);
    while (peek_is(lex, TK_STAR) || peek_is(lex, TK_SLASH) || peek_is(lex, TK_PERCENT)) {
        Token op = lexer_next(lex);
        ASTNode *node = ast_new(AST_BINARY_OP, op.lexeme);
        ast_add_child(node, left);
        ast_add_child(node, parse_primary(lex, res));
        left = node;
    }
    return left;
}

/* ---- Term: + - ---- */
static ASTNode *parse_term(Lexer *lex, CompilerResult *res) {
    ASTNode *left = parse_factor(lex, res);
    while (peek_is(lex, TK_PLUS) || peek_is(lex, TK_MINUS)) {
        Token op = lexer_next(lex);
        ASTNode *node = ast_new(AST_BINARY_OP, op.lexeme);
        ast_add_child(node, left);
        ast_add_child(node, parse_factor(lex, res));
        left = node;
    }
    return left;
}

/* ---- Comparison: = != < > <= >= LIKE IN IS ---- */
static ASTNode *parse_expression(Lexer *lex, CompilerResult *res) {
    ASTNode *left = parse_term(lex, res);
    Token t = lexer_peek(lex);

    while (t.type == TK_EQ  || t.type == TK_NEQ ||
           t.type == TK_LT  || t.type == TK_GT  ||
           t.type == TK_LTE || t.type == TK_GTE ||
           t.type == TK_LIKE || t.type == TK_IS ||
           t.type == TK_IN) {
        lexer_next(lex);
        char op[32];
        strncpy(op, t.lexeme, sizeof(op)-1); op[sizeof(op)-1] = '\0';

        if (t.type == TK_IS) {
            /* IS [NOT] NULL */
            if (peek_is(lex, TK_NOT)) { lexer_next(lex); strcat(op, " NOT"); }
            expect(lex, TK_NULL, res);
            ASTNode *node = ast_new(AST_BINARY_OP, op);
            ast_add_child(node, left);
            ast_add_child(node, ast_new(AST_LITERAL_STRING, "NULL"));
            left = node;
        } else if (t.type == TK_IN) {
            /* IN (v1, v2, ...) */
            ASTNode *node = ast_new(AST_BINARY_OP, "IN");
            ast_add_child(node, left);
            expect(lex, TK_LPAREN, res);
            ASTNode *list = ast_new(AST_COLUMN_LIST, "");
            do {
                ast_add_child(list, parse_expression(lex, res));
            } while (match(lex, TK_COMMA));
            expect(lex, TK_RPAREN, res);
            ast_add_child(node, list);
            left = node;
        } else {
            ASTNode *node = ast_new(AST_BINARY_OP, op);
            ast_add_child(node, left);
            ast_add_child(node, parse_term(lex, res));
            left = node;
        }
        t = lexer_peek(lex);
    }
    return left;
}

/* ---- Condition: AND / OR chains ---- */
static ASTNode *parse_condition(Lexer *lex, CompilerResult *res) {
    /* NOT prefix */
    if (peek_is(lex, TK_NOT)) {
        lexer_next(lex);
        ASTNode *node = ast_new(AST_UNARY_OP, "NOT");
        ast_add_child(node, parse_condition(lex, res));
        return node;
    }

    ASTNode *left = parse_expression(lex, res);
    while (peek_is(lex, TK_AND) || peek_is(lex, TK_OR)) {
        Token op = lexer_next(lex);
        ASTNode *node = ast_new(AST_BINARY_OP, op.lexeme);
        ast_add_child(node, left);
        ast_add_child(node, parse_expression(lex, res));
        left = node;
    }
    return left;
}

/* ---- SELECT column list ---- */
static ASTNode *parse_select_list(Lexer *lex, CompilerResult *res) {
    ASTNode *list = ast_new(AST_COLUMN_LIST, "");

    do {
        ASTNode *expr = parse_expression(lex, res);

        /* Optional alias */
        if (peek_is(lex, TK_AS)) {
            lexer_next(lex);
            Token alias = lexer_next(lex);
            ASTNode *aliased = ast_new(AST_ALIAS, alias.lexeme);
            ast_add_child(aliased, expr);
            ast_add_child(list, aliased);
        } else {
            ast_add_child(list, expr);
        }
    } while (match(lex, TK_COMMA));

    return list;
}

/* ---- JOIN clause ---- */
static ASTNode *parse_join(Lexer *lex, CompilerResult *res, const char *join_type) {
    Token tbl = lexer_next(lex);
    ASTNode *join = ast_new(AST_JOIN, tbl.lexeme);
    strncpy(join->extra, join_type, MAX_LEXEME - 1);

    /* Optional alias */
    if (peek_is(lex, TK_AS)) {
        lexer_next(lex);
        Token alias = lexer_next(lex);
        char buf[MAX_LEXEME];
        snprintf(buf, sizeof(buf), "%s AS %s", join->value, alias.lexeme);
        strncpy(join->value, buf, MAX_LEXEME - 1);
    }

    expect(lex, TK_ON, res);
    ASTNode *cond = ast_new(AST_JOIN_COND, "");
    ast_add_child(cond, parse_condition(lex, res));
    ast_add_child(join, cond);
    return join;
}

/* ---- ORDER BY ---- */
static ASTNode *parse_order_by(Lexer *lex, CompilerResult *res) {
    ASTNode *ob = ast_new(AST_ORDER_BY, "");
    do {
        ASTNode *expr = parse_expression(lex, res);
        ASTNode *item = ast_new(AST_ORDER_ITEM, "");
        ast_add_child(item, expr);
        if (peek_is(lex, TK_DESC)) { lexer_next(lex); strncpy(item->extra, "DESC", MAX_LEXEME-1); }
        else if (peek_is(lex, TK_ASC)) { lexer_next(lex); strncpy(item->extra, "ASC", MAX_LEXEME-1); }
        else strncpy(item->extra, "ASC", MAX_LEXEME-1);
        ast_add_child(ob, item);
    } while (match(lex, TK_COMMA));
    return ob;
}

/* ---- GROUP BY ---- */
static ASTNode *parse_group_by(Lexer *lex, CompilerResult *res) {
    ASTNode *gb = ast_new(AST_GROUP_BY, "");
    do {
        ast_add_child(gb, parse_expression(lex, res));
    } while (match(lex, TK_COMMA));
    return gb;
}

/* ---- SELECT statement ---- */
static ASTNode *parse_select_stmt(Lexer *lex, CompilerResult *res) {
    ASTNode *sel = ast_new(AST_SELECT, "");

    /* DISTINCT */
    if (peek_is(lex, TK_DISTINCT)) { lexer_next(lex); strncpy(sel->extra, "DISTINCT", MAX_LEXEME-1); }

    ast_add_child(sel, parse_select_list(lex, res));

    /* FROM */
    expect(lex, TK_FROM, res);
    Token tbl = lexer_next(lex);
    ASTNode *from = ast_new(AST_FROM, tbl.lexeme);
    if (peek_is(lex, TK_AS)) {
        lexer_next(lex);
        Token alias = lexer_next(lex);
        strncpy(from->extra, alias.lexeme, MAX_LEXEME-1);
    }
    ast_add_child(sel, from);

    /* JOINs */
    while (1) {
        Token jt = lexer_peek(lex);
        const char *jtype = "INNER";
        if (jt.type == TK_JOIN)  { lexer_next(lex); jtype = "INNER"; }
        else if (jt.type == TK_INNER) {
            lexer_next(lex); expect(lex, TK_JOIN, res); jtype = "INNER";
        } else if (jt.type == TK_LEFT) {
            lexer_next(lex);
            if (peek_is(lex, TK_OUTER)) lexer_next(lex);
            expect(lex, TK_JOIN, res); jtype = "LEFT";
        } else if (jt.type == TK_RIGHT) {
            lexer_next(lex);
            if (peek_is(lex, TK_OUTER)) lexer_next(lex);
            expect(lex, TK_JOIN, res); jtype = "RIGHT";
        } else if (jt.type == TK_FULL) {
            lexer_next(lex);
            if (peek_is(lex, TK_OUTER)) lexer_next(lex);
            expect(lex, TK_JOIN, res); jtype = "FULL OUTER";
        } else break;
        ast_add_child(sel, parse_join(lex, res, jtype));
    }

    /* WHERE */
    if (peek_is(lex, TK_WHERE)) {
        lexer_next(lex);
        ASTNode *wh = ast_new(AST_WHERE, "");
        ast_add_child(wh, parse_condition(lex, res));
        ast_add_child(sel, wh);
    }

    /* GROUP BY */
    if (peek_is(lex, TK_GROUP)) {
        lexer_next(lex);
        expect(lex, TK_BY, res);
        ast_add_child(sel, parse_group_by(lex, res));
    }

    /* HAVING */
    if (peek_is(lex, TK_HAVING)) {
        lexer_next(lex);
        ASTNode *hav = ast_new(AST_HAVING, "");
        ast_add_child(hav, parse_condition(lex, res));
        ast_add_child(sel, hav);
    }

    /* ORDER BY */
    if (peek_is(lex, TK_ORDER)) {
        lexer_next(lex);
        expect(lex, TK_BY, res);
        ast_add_child(sel, parse_order_by(lex, res));
    }

    /* LIMIT */
    if (peek_is(lex, TK_LIMIT)) {
        lexer_next(lex);
        Token num = expect(lex, TK_NUMBER, res);
        ast_add_child(sel, ast_new(AST_LIMIT, num.lexeme));
    }

    return sel;
}

/* ---- LOAD statement ---- */
static ASTNode *parse_load_stmt(Lexer *lex, CompilerResult *res) {
    Token file_tok = lexer_next(lex);  /* filename (STRING or IDENTIFIER) */
    ASTNode *load = ast_new(AST_LOAD, file_tok.lexeme);
    expect(lex, TK_AS, res);
    Token alias = lexer_next(lex);
    strncpy(load->extra, alias.lexeme, MAX_LEXEME - 1);
    return load;
}

/* ---- FORECAST statement ---- */
static ASTNode *parse_forecast_stmt(Lexer *lex, CompilerResult *res) {
    ASTNode *fc = ast_new(AST_FORECAST, "");
    ast_add_child(fc, parse_expression(lex, res));       /* metric expr */
    if (peek_is(lex, TK_FROM)) {
        lexer_next(lex);
        Token tbl = lexer_next(lex);
        ast_add_child(fc, ast_new(AST_FROM, tbl.lexeme));
    }
    if (peek_is(lex, TK_BY)) {
        lexer_next(lex);
        ast_add_child(fc, parse_expression(lex, res));   /* time column */
    }
    expect(lex, TK_FOR, res);
    expect(lex, TK_NEXT, res);
    Token n = expect(lex, TK_NUMBER, res);
    ASTNode *period = ast_new(AST_LIMIT, n.lexeme);
    /* MONTHS or YEARS */
    Token unit = lexer_peek(lex);
    if (unit.type == TK_MONTHS || unit.type == TK_YEARS) {
        lexer_next(lex);
        strncpy(period->extra, unit.lexeme, MAX_LEXEME-1);
    }
    ast_add_child(fc, period);
    return fc;
}

/* ---- PREDICT statement ---- */
static ASTNode *parse_predict_stmt(Lexer *lex, CompilerResult *res) {
    Token target = lexer_next(lex);
    ASTNode *pr = ast_new(AST_PREDICT, target.lexeme);
    expect(lex, TK_USING, res);
    Token src = lexer_next(lex);
    strncpy(pr->extra, src.lexeme, MAX_LEXEME-1);
    return pr;
}

/* ---- ANOMALY DETECT statement ---- */
static ASTNode *parse_anomaly_stmt(Lexer *lex, CompilerResult *res) {
    expect(lex, TK_DETECT, res);
    ASTNode *an = ast_new(AST_ANOMALY, "");
    ast_add_child(an, parse_expression(lex, res));  /* column */
    if (peek_is(lex, TK_FROM)) {
        lexer_next(lex);
        Token tbl = lexer_next(lex);
        ast_add_child(an, ast_new(AST_FROM, tbl.lexeme));
    }
    return an;
}

/* ---- KPI statement ---- */
static ASTNode *parse_kpi_stmt(Lexer *lex, CompilerResult *res) {
    Token name = lexer_next(lex);
    ASTNode *kpi = ast_new(AST_KPI, name.lexeme);
    expect(lex, TK_EQ, res);
    ast_add_child(kpi, parse_expression(lex, res));
    return kpi;
}

/* ---- Top-level parse ---- */
ASTNode *parse(Lexer *lex, CompilerResult *res) {
    ASTNode *program = ast_new(AST_PROGRAM, "");

    while (!peek_is(lex, TK_EOF)) {
        Token t = lexer_peek(lex);
        ASTNode *stmt = NULL;

        switch (t.type) {
            case TK_SELECT:
                lexer_next(lex);
                stmt = parse_select_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_LOAD:
                lexer_next(lex);
                stmt = parse_load_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_FORECAST:
                lexer_next(lex);
                stmt = parse_forecast_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_PREDICT:
                lexer_next(lex);
                stmt = parse_predict_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_ANOMALY:
                lexer_next(lex);
                stmt = parse_anomaly_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_KPI:
                lexer_next(lex);
                stmt = parse_kpi_stmt(lex, res);
                match(lex, TK_SEMICOLON);
                break;
            case TK_SEMICOLON:
                lexer_next(lex);  /* skip lone semicolons */
                continue;
            default:
                parser_error(res, t, "expected SELECT, LOAD, FORECAST, PREDICT, ANOMALY, or KPI");
                lexer_next(lex);  /* skip bad token */
                continue;
        }
        if (stmt) ast_add_child(program, stmt);
    }

    return program;
}