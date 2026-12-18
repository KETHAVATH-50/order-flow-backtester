#pragma once
#include "types.hpp"
#include <iterator>
#include <list>
#include <map>
#include <unordered_map>
#include <unordered_set>

namespace lob {
// An independent, readable representation of the same FIFO operations.
class MapStore {
    using Queue = std::list<Order>;
    using Levels = std::map<Price, Queue>;
    struct Location { Side side; Levels::iterator level; Queue::iterator node; };
    Levels levels_[2];
    std::unordered_map<Id, Location> live_;
    std::unordered_set<Id> used_;
public:
    explicit MapStore(Limits) {}
    MapStore(const MapStore&) = delete;
    MapStore& operator=(const MapStore&) = delete;
    bool seen(Id id) const { return used_.count(id); }
    void remember(Id id) { used_.insert(id); }
    auto size() const { return live_.size(); }
    Order* find(Id id) {
        auto it = live_.find(id);
        return it == live_.end() ? nullptr : &*it->second.node;
    }
    Price best(Side side) const {
        const auto& levels = levels_[index(side)];
        if (levels.empty()) return 0;
        return side == Side::Buy ? levels.rbegin()->first : levels.begin()->first;
    }
    Order& front(Side s, Price p) { return levels_[index(s)].at(p).front(); }
    void append(Order o) {
        auto it = levels_[index(o.side)].try_emplace(o.price).first;
        auto node = it->second.insert(it->second.end(), o);
        live_.emplace(o.id, Location{o.side, it, node});
    }
    void erase(Id id) {
        auto it = live_.find(id);
        const auto loc = it->second;
        live_.erase(it);
        auto& queue = loc.level->second;
        queue.erase(loc.node);
        if (queue.empty()) levels_[index(loc.side)].erase(loc.level);
    }
    template<class F> void each_at(Side s, Price p, F f) const {
        for (const auto& o : levels_[index(s)].at(p)) f(o);
    }
    template<class F> void each(F f) const {
        for (auto i = levels_[0].rbegin(); i != levels_[0].rend(); ++i)
            for (const auto& o : i->second) f(o);
        for (const auto& level : levels_[1])
            for (const auto& o : level.second) f(o);
    }
};
}
