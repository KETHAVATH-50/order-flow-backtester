#pragma once
#include "types.hpp"
#include <array>
#include <bit>
#include <vector>

namespace lob {
// One leaf bit per price. A summary bit is set iff the child word is nonempty.
// 65536 prices -> 1024 leaf words -> 16 group words -> one root.
class PriceBits {
    using Word = std::uint64_t;
    std::array<Word,1024> leaf_{};
    std::array<Word,16> groups_{};
    Word root_ = 0;
    static Word mask(unsigned i) { return Word{1} << (i % 64); }
    static unsigned bit(Word w, bool high) { // w must be nonzero
        return high ? 63u - std::countl_zero(w) : std::countr_zero(w);
    }
public:
    void add(unsigned p) {
        const unsigned w = p / 64, g = w / 64;
        leaf_[w] |= mask(p);
        groups_[g] |= mask(w);
        root_ |= mask(g);
    }
    void remove(unsigned p) {
        const unsigned w = p / 64, g = w / 64;
        leaf_[w] &= ~mask(p);
        if (leaf_[w]) return;
        groups_[g] &= ~mask(w);
        if (!groups_[g]) root_ &= ~mask(g);
    }
    Price best(bool high) const {
        if (!root_) return 0;
        const unsigned g = bit(root_, high);
        const unsigned w = 64*g + bit(groups_[g], high);
        return static_cast<Price>(64*w + bit(leaf_[w], high));
    }
    template<class F> void each(bool high, F f) const {
        for (Word a = root_; a;) {
            unsigned g = bit(a, high);
            a &= ~mask(g);
            for (Word b = groups_[g]; b;) {
                unsigned w = bit(b, high);
                b &= ~mask(w);
                for (Word c = leaf_[64*g+w]; c;) {
                    unsigned i = bit(c, high);
                    c &= ~mask(i);
                    f(static_cast<Price>(4096*g + 64*w + i));
                }
            }
        }
    }
};

class FlatStore {
    struct Level { Id head = 0, tail = 0; };
    struct Node { Order order{}; Id prev = 0, next = 0; };
    static constexpr Id retired = 0xffffffffu; // accepted earlier, no longer live
    std::vector<Level> levels_[2];
    PriceBits active_[2];
    std::vector<Node> pool_;
    std::vector<Id> slot_;  // 0 unseen, sentinel retired, otherwise live pool slot
    Id free_ = 1, live_ = 0;
public:
    explicit FlatStore(Limits cap) : pool_(cap.live+1), slot_(cap.ids+1) {
        for (auto& levels : levels_) levels.resize(max_price+1);
        for (Id i = 1; i < cap.live; ++i) pool_[i].next = i+1;
    }
    bool seen(Id id) const { return slot_[id] != 0; }
    void remember(Id id) { slot_[id] = retired; }
    Id size() const { return live_; }
    Order* find(Id id) {
        Id i = slot_[id];
        return i && i != retired ? &pool_[i].order : nullptr;
    }
    Price best(Side s) const { return active_[index(s)].best(s == Side::Buy); }
    Order& front(Side s, Price p) { return pool_[levels_[index(s)][p].head].order; }
    void append(Order o) {
        // Book checks capacity before changing any state.
        Id i = free_;
        free_ = pool_[i].next;
        auto& level = levels_[index(o.side)][o.price];
        pool_[i] = {o, level.tail, 0};
        if (level.tail) pool_[level.tail].next = i;
        else {
            level.head = i;
            active_[index(o.side)].add(o.price);
        }
        level.tail = i;
        slot_[o.id] = i;
        ++live_;
    }
    void erase(Id id) {
        Id i = slot_[id];
        const auto& node = pool_[i];
        const int s = index(node.order.side);
        auto& l = levels_[s][node.order.price];
        if (node.prev) pool_[node.prev].next = node.next;
        else l.head = node.next;
        if (node.next) pool_[node.next].prev = node.prev;
        else l.tail = node.prev;
        if (!l.head) active_[s].remove(node.order.price);
        slot_[id] = retired;
        pool_[i].next = free_;
        free_ = i;
        --live_;
    }
    template<class F> void each_at(Side s, Price p, F f) const {
        for (Id i = levels_[index(s)][p].head; i; i = pool_[i].next) f(pool_[i].order);
    }
    template<class F> void each(F f) const {
        for (Side s : {Side::Buy, Side::Sell})
            active_[index(s)].each(s == Side::Buy, [&](Price p){ each_at(s,p,f); });
    }
};
}
