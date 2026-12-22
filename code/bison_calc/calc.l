%{
#include <stdlib.h>
#define YYSTYPE double      /* must match calc.y */
#include "calc.tab.h"
%}
%option noyywrap nounput noinput
%%
[0-9]+(\.[0-9]+)?   { yylval = atof(yytext); return NUMBER; }
[ \t]+              { /* skip */ }
\n                  { return '\n'; }
.                   { return yytext[0]; }
%%
