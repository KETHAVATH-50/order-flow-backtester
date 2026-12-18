CXXFLAGS ?= -std=c++20 -O3 -Wall -Wextra -Wpedantic
ROWS ?= 12000
SEED ?= 42
.PHONY: all demo test clean
all: build/generate
build results:
	mkdir -p $@
build/generate: src/generate.cpp $(wildcard include/*.hpp) | build
	$(CXX) $(CXXFLAGS) -Iinclude $< -o $@
demo: build/generate | results
	./build/generate signal $(ROWS) $(SEED) results/signal.csv
	./build/generate null $(ROWS) $(SEED) results/null.csv
	python3 tools/analyze.py results/signal.csv --out results/signal --label "Synthetic signal"
	python3 tools/analyze.py results/null.csv --out results/null --label "Synthetic null control"
test: build/generate
	python3 -m unittest discover -s tests -v
clean:
	rm -rf build
