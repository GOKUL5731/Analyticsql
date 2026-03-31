#ifndef COMPILER_H
#define COMPILER_H

void tokenize(char *query);
void detect_intent(char *query);
void semantic_analysis(char *query);
void generate_sql();

#endif
