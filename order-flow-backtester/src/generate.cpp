// A controlled synthetic signal and a null control. No historical data implied.
#include "book.hpp"
#include <fstream>
#include <iostream>
#include <random>
#include <string>
using namespace lob;

int main(int argc, char** argv) {
    try {
        if (argc!=5) throw std::invalid_argument("usage: generate signal|null ROWS SEED OUTPUT.csv");
        const std::string mode=argv[1];
        if (mode!="signal" && mode!="null") throw std::invalid_argument("choose signal or null");
        int rows=std::stoi(argv[2]);
        if (rows<100 || rows>1000000) throw std::invalid_argument("use 100 to 1000000 rows");
        std::mt19937 rng(std::stoul(argv[3]));
        std::ofstream out(argv[4]);
        if (!out) throw std::runtime_error("cannot open output");
        out << "step,bid,bid_qty,ask,ask_qty\n";
        FlatBook book({Id(4*rows),4});
        Id id=0;
        int mid=32000, pressure=1;
        auto add = [&](Side side,int p,int q) {
            auto r=book.apply({Action::Limit,++id,side,p,q});
            if (r.resting!=q) throw std::runtime_error("invalid quote");
        };
        for (int t=0; t<rows; ++t) {
            if (rng()%100<12) pressure=-pressure;
            int half=rng()%10 ? 1 : 2;
            // Two orders per side so the displayed size is a queue sum.
            for (auto s : {Side::Buy,Side::Sell}) {
                int sign=s==Side::Buy ? 1 : -1;
                add(s,mid-sign*half,10+sign*pressure*6+int(rng()%5));
                add(s,mid-sign*half,1+int(rng()%7));
            }
            auto b=book.top(Side::Buy), a=book.top(Side::Sell);
            out << t << ',' << b.price << ',' << b.qty << ',' << a.price << ',' << a.qty << '\n';
            for (Id j=id-3; j<=id; ++j) {
                if (book.apply({Action::Cancel,j}).error!=Error::None)
                    throw std::logic_error("missing order");
            }
            // Hidden pressure changes next-step odds only in the signal regime.
            const int chance=50 + (mode=="signal" ? 32*pressure : 0);
            mid = std::clamp(mid+(int(rng()%100)<chance ? 2 : -2), 10, 65000);
        }
        if (!out.flush()) throw std::runtime_error("write failed");
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
