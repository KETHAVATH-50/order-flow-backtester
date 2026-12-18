#pragma once
#include "map_store.hpp"
#include "flat_store.hpp"
#include <algorithm>

namespace lob {
// A single owner serializes all mutations. Callbacks receive copied fills
// synchronously and must not throw or re-enter the book.
template<class Store>
class Book {
    Limits cap_;
    Store store_;
public:
    explicit Book(Limits cap = {}) : cap_(cap), store_(cap) {}
    auto size() const { return store_.size(); }
    template<class F> void each(F f) const { store_.each(f); }
    Top top(Side side) const {
        Top t{store_.best(side), 0};
        if (t.price) store_.each_at(side, t.price, [&](Order o){ t.qty += o.qty; });
        return t;
    }

    template<class Sink = Ignore>
    Result apply(Command c, Sink emit = {}) {
        if (!c.id || c.id > cap_.ids || c.action == Action::Snapshot)
            return {Error::Invalid};
        if (c.action == Action::Cancel) {
            if (!store_.find(c.id)) return {Error::Unknown};
            store_.erase(c.id);
            return {};
        }
        const bool market = c.action == Action::Market;
        if (c.qty <= 0 || (!market && (c.price < 1 || c.price > max_price)))
            return {Error::Invalid};
        if (c.action == Action::Amend) {
            auto* old = store_.find(c.id);
            if (!old) return {Error::Unknown};
            if (old->price == c.price && c.qty <= old->qty) {
                old->qty = c.qty;   // new remaining size, priority retained
                return {Error::None, c.qty, 0};
            }
            c.side = old->side;     // copy before unlinking
            store_.erase(c.id);     // re-enter at the back, possibly crossing
        } else {
            if (store_.seen(c.id)) return {Error::Duplicate};
            // Deliberately conservative admission, even for a crossing limit.
            if (c.action == Action::Limit && store_.size() >= cap_.live) return {Error::Full};
            store_.remember(c.id);
        }
        const Side contra = other(c.side);
        if (c.action == Action::FOK) {
            // A read-only preflight ensures no partial execution can escape.
            // This educational implementation visits the entire live book.
            std::int64_t available = 0;
            store_.each([&](const Order& o) {
                if (o.side == contra && (c.side == Side::Buy ? o.price <= c.price : o.price >= c.price))
                    available += o.qty;
            });
            if (available < c.qty) return {Error::None,0,c.qty};
        }
        while (c.qty > 0) {
            const Price p = store_.best(contra);
            if (!p || (!market && (c.side == Side::Buy ? p > c.price : p < c.price))) break;
            Order& maker = store_.front(contra,p);
            const Qty q = std::min(c.qty, maker.qty);
            emit(Fill{maker.id,c.id,p,q});
            maker.qty -= q;
            c.qty -= q;
            if (maker.qty == 0) store_.erase(maker.id);
        }
        if (c.qty && (c.action == Action::Limit || c.action == Action::Amend)) {
            store_.append({c.id,c.side,c.price,c.qty});
            return {Error::None, c.qty, 0};
        }
        return {Error::None, 0, c.qty};
    }
};
using StandardBook = Book<MapStore>;
using FlatBook = Book<FlatStore>;
}
