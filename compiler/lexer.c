/*
 * lexer.c — Full tokenizer for the AnalyticsQL language.
 * Handles: keywords, identifiers, quoted strings, numbers,
 *          operators, punctuation, and -- line comments.
 * Tracks line and column for error reporting.
 */
#include "compiler.h"

/* ---- Keyword table ---- */
typedef struct { const char *word; TokenType tok; } Keyword;

static Keyword kw_table[] = {
    {"select",   TK_SELECT},  {"from",     TK_FROM},
    {"where",    TK_WHERE},   {"join",     TK_JOIN},
    {"on",       TK_ON},      {"group",    TK_GROUP},
    {"by",       TK_BY},      {"order",    TK_ORDER},
    {"having",   TK_HAVING},  {"limit",    TK_LIMIT},
    {"as",       TK_AS},      {"and",      TK_AND},
    {"or",       TK_OR},      {"not",      TK_NOT},
    {"in",       TK_IN},      {"like",     TK_LIKE},
    {"is",       TK_IS},      {"null",     TK_NULL},
    {"distinct", TK_DISTINCT},{"asc",      TK_ASC},
    {"desc",     TK_DESC},    {"inner",    TK_INNER},
    {"left",     TK_LEFT},    {"right",    TK_RIGHT},
    {"outer",    TK_OUTER},   {"full",     TK_FULL},
    {"union",    TK_UNION},   {"with",     TK_WITH},
    {"case",     TK_CASE},    {"when",     TK_WHEN},
    {"then",     TK_THEN},    {"else",     TK_ELSE},
    {"end",      TK_END},
    /* Analytics */
    {"load",     TK_LOAD},    {"forecast", TK_FORECAST},
    {"predict",  TK_PREDICT}, {"anomaly",  TK_ANOMALY},
    {"detect",   TK_DETECT},  {"trend",    TK_TREND},
    {"next",     TK_NEXT},    {"months",   TK_MONTHS},
    {"years",    TK_YEARS},   {"using",    TK_USING},
    {"for",      TK_FOR},     {"chart",    TK_CHART},
    {"kpi",      TK_KPI},     {"classify", TK_CLASSIFY},
    {"into",     TK_INTO},    {"cluster",  TK_CLUSTER},
    {"show",     TK_SHOW},    {"top",      TK_TOP},
    /* Functions */
    {"sum",      TK_SUM},     {"avg",      TK_AVG},
    {"count",    TK_COUNT},   {"min",      TK_MIN},
    {"max",      TK_MAX},     {"year",     TK_YEAR},
    {"month",    TK_MONTH},   {"day",      TK_DAY},
    {"coalesce", TK_COALESCE},{"ifnull",   TK_IFNULL},
    {NULL,       TK_UNKNOWN}
};

static TokenType lookup_keyword(const char *word) {
    char lower[MAX_LEXEME];
    int i;
    for (i = 0; word[i] && i < MAX_LEXEME - 1; i++)
        lower[i] = (char)tolower((unsigned char)word[i]);
    lower[i] = '\0';

    for (Keyword *k = kw_table; k->word; k++) {
        if (strcmp(lower, k->word) == 0)
            return k->tok;
    }
    return TK_IDENTIFIER;
}

void lexer_init(Lexer *lex, const char *src) {
    lex->src          = src;
    lex->pos          = 0;
    lex->line         = 1;
    lex->col          = 1;
    lex->has_lookahead = 0;
}

static char peek_ch(Lexer *lex) {
    return lex->src[lex->pos];
}

static char advance_ch(Lexer *lex) {
    char c = lex->src[lex->pos++];
    if (c == '\n') { lex->line++; lex->col = 1; }
    else            { lex->col++; }
    return c;
}

static void skip_whitespace_and_comments(Lexer *lex) {
    while (1) {
        char c = peek_ch(lex);
        if (c == ' ' || c == '\t' || c == '\r' || c == '\n') {
            advance_ch(lex);
        } else if (c == '-' && lex->src[lex->pos + 1] == '-') {
            /* Line comment: skip to end of line */
            while (peek_ch(lex) && peek_ch(lex) != '\n')
                advance_ch(lex);
        } else if (c == '/' && lex->src[lex->pos + 1] == '*') {
            /* Block comment */
            advance_ch(lex); advance_ch(lex);
            while (peek_ch(lex)) {
                char x = advance_ch(lex);
                if (x == '*' && peek_ch(lex) == '/') {
                    advance_ch(lex);
                    break;
                }
            }
        } else {
            break;
        }
    }
}

static Token make_token(TokenType type, const char *lexeme, int line, int col) {
    Token t;
    t.type = type;
    t.line = line;
    t.col  = col;
    strncpy(t.lexeme, lexeme, MAX_LEXEME - 1);
    t.lexeme[MAX_LEXEME - 1] = '\0';
    return t;
}

Token lexer_next(Lexer *lex) {
    if (lex->has_lookahead) {
        lex->has_lookahead = 0;
        return lex->lookahead;
    }

    skip_whitespace_and_comments(lex);

    int line = lex->line, col = lex->col;
    char c = peek_ch(lex);

    if (c == '\0')
        return make_token(TK_EOF, "EOF", line, col);

    /* --- Number --- */
    if (isdigit((unsigned char)c) || (c == '.' && isdigit((unsigned char)lex->src[lex->pos+1]))) {
        char buf[MAX_LEXEME]; int bi = 0;
        while (isdigit((unsigned char)peek_ch(lex)) || peek_ch(lex) == '.')
            buf[bi++] = advance_ch(lex);
        buf[bi] = '\0';
        return make_token(TK_NUMBER, buf, line, col);
    }

    /* --- String literal (single or double quote) --- */
    if (c == '\'' || c == '"') {
        char quote = advance_ch(lex);
        char buf[MAX_LEXEME]; int bi = 0;
        while (peek_ch(lex) && peek_ch(lex) != quote && bi < MAX_LEXEME - 1)
            buf[bi++] = advance_ch(lex);
        if (peek_ch(lex) == quote) advance_ch(lex);
        buf[bi] = '\0';
        return make_token(TK_STRING, buf, line, col);
    }

    /* --- Identifier or keyword --- */
    if (isalpha((unsigned char)c) || c == '_') {
        char buf[MAX_LEXEME]; int bi = 0;
        while ((isalnum((unsigned char)peek_ch(lex)) || peek_ch(lex) == '_') && bi < MAX_LEXEME - 1)
            buf[bi++] = advance_ch(lex);
        buf[bi] = '\0';
        TokenType kw = lookup_keyword(buf);
        return make_token(kw, buf, line, col);
    }

    /* --- Operators --- */
    advance_ch(lex);
    char next = peek_ch(lex);
    char buf[4] = {c, '\0', '\0', '\0'};

    switch (c) {
        case '*': return make_token(TK_STAR,      "*", line, col);
        case '+': return make_token(TK_PLUS,      "+", line, col);
        case '-': return make_token(TK_MINUS,     "-", line, col);
        case '/': return make_token(TK_SLASH,     "/", line, col);
        case '%': return make_token(TK_PERCENT,   "%", line, col);
        case ',': return make_token(TK_COMMA,     ",", line, col);
        case ';': return make_token(TK_SEMICOLON, ";", line, col);
        case '(': return make_token(TK_LPAREN,    "(", line, col);
        case ')': return make_token(TK_RPAREN,    ")", line, col);
        case '.': return make_token(TK_DOT,       ".", line, col);
        case '=': return make_token(TK_EQ,        "=", line, col);
        case '<':
            if (next == '=') { advance_ch(lex); return make_token(TK_LTE, "<=", line, col); }
            if (next == '>') { advance_ch(lex); return make_token(TK_NEQ, "<>", line, col); }
            return make_token(TK_LT, "<", line, col);
        case '>':
            if (next == '=') { advance_ch(lex); return make_token(TK_GTE, ">=", line, col); }
            return make_token(TK_GT, ">", line, col);
        case '!':
            if (next == '=') { advance_ch(lex); return make_token(TK_NEQ, "!=", line, col); }
            break;
        default: break;
    }

    buf[0] = c; buf[1] = '\0';
    return make_token(TK_UNKNOWN, buf, line, col);
}

Token lexer_peek(Lexer *lex) {
    if (!lex->has_lookahead) {
        lex->lookahead    = lexer_next(lex);
        lex->has_lookahead = 1;
    }
    return lex->lookahead;
}

char lexer_src_peek_after_ws(Lexer *lex) {
    int p = lex->pos;
    while (lex->src[p] == ' ' || lex->src[p] == '\t' || lex->src[p] == '\r' || lex->src[p] == '\n') {
        p++;
    }
    return lex->src[p];
}

const char *token_type_name(TokenType t) {
    switch (t) {
        case TK_SELECT: return "SELECT"; case TK_FROM:  return "FROM";
        case TK_WHERE:  return "WHERE";  case TK_JOIN:  return "JOIN";
        case TK_ON:     return "ON";     case TK_GROUP: return "GROUP";
        case TK_BY:     return "BY";     case TK_ORDER: return "ORDER";
        case TK_HAVING: return "HAVING"; case TK_LIMIT: return "LIMIT";
        case TK_AS:     return "AS";     case TK_AND:   return "AND";
        case TK_OR:     return "OR";     case TK_NOT:   return "NOT";
        case TK_ASC:    return "ASC";    case TK_DESC:  return "DESC";
        case TK_SUM:    return "SUM";    case TK_AVG:   return "AVG";
        case TK_COUNT:  return "COUNT";  case TK_MIN:   return "MIN";
        case TK_MAX:    return "MAX";    case TK_YEAR:  return "YEAR";
        case TK_MONTH:  return "MONTH";  case TK_DAY:   return "DAY";
        case TK_LOAD:   return "LOAD";   case TK_FORECAST: return "FORECAST";
        case TK_PREDICT:return "PREDICT";case TK_ANOMALY: return "ANOMALY";
        case TK_FOR:    return "FOR";    case TK_NEXT:  return "NEXT";
        case TK_MONTHS: return "MONTHS"; case TK_YEARS: return "YEARS";
        case TK_KPI:    return "KPI";    case TK_IDENTIFIER: return "IDENTIFIER";
        case TK_STRING:     return "STRING";
        case TK_NUMBER:     return "NUMBER";
        case TK_STAR:   return "*";    case TK_COMMA: return ",";
        case TK_DOT:    return ".";    case TK_SEMICOLON: return ";";
        case TK_LPAREN: return "(";    case TK_RPAREN: return ")";
        case TK_EQ:     return "=";    case TK_NEQ:   return "!=";
        case TK_LT:     return "<";    case TK_GT:    return ">";
        case TK_LTE:    return "<=";   case TK_GTE:   return ">=";
        case TK_PLUS:   return "+";    case TK_MINUS: return "-";
        case TK_SLASH:  return "/";    case TK_PERCENT: return "%";
        case TK_EOF:    return "EOF";
        default: return "?";
    }
}