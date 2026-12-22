calc: calc.y calc.l
	bison -d calc.y
	flex calc.l
	cc -o calc calc.tab.c lex.yy.c -lm

clean:
	rm -f calc calc.tab.c calc.tab.h lex.yy.c
