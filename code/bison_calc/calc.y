%{
#include <math.h>
#include <stdio.h>
#define YYSTYPE double
int yylex(void);
void yyerror(const char *message) { fprintf(stderr, "calc: %s\n", message); }
%}

%token NUMBER
%left '-' '+'          /* lowest precedence first */
%left '*' '/'
%right NEG             /* unary minus: a name, not a real token */
%right '^'             /* binds tightest */

%%
input : /* nothing */
      | input line
      ;
line  : '\n'
      | expr '\n'      { printf("= %g\n", $1); }
      | error '\n'     { yyerrok; }
      ;
expr  : NUMBER
      | expr '+' expr  { $$ = $1 + $3; }
      | expr '-' expr  { $$ = $1 - $3; }
      | expr '*' expr  { $$ = $1 * $3; }
      | expr '/' expr  { $$ = $1 / $3; }
      | '-' expr %prec NEG { $$ = -$2; }
      | expr '^' expr  { $$ = pow($1, $3); }
      | '(' expr ')'   { $$ = $2; }
      ;
%%
int main(void) { return yyparse(); }
