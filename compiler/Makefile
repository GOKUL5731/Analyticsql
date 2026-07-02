CC     = gcc
CFLAGS = -Wall -Wextra -std=c11 -O2
TARGET = compiler.exe
SRCS   = main.c lexer.c ast.c parser.c semantic.c \
         sql_generator.c optimizer.c natural_language.c levenshtein.c

all: $(TARGET)

$(TARGET): $(SRCS) compiler.h
	$(CC) $(CFLAGS) $(SRCS) -o $(TARGET)

clean:
	rm -f $(TARGET)

.PHONY: all clean
