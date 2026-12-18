#pragma once
#include <cstdint>
#include <stdexcept>

namespace lob {
using Id = std::uint32_t;      // zero is reserved for "no order"
using Price = int;             // ticks
using Qty = int;               // units
constexpr Price max_price = 65535;
enum class Side { Buy, Sell };
constexpr Side other(Side s) { return s == Side::Buy ? Side::Sell : Side::Buy; }
constexpr int index(Side s) { return s == Side::Buy ? 0 : 1; }
enum class Action { Limit, Market, IOC, FOK, Cancel, Amend, Snapshot };
struct Command {
    Action action;
    Id id = 0;
    Side side = Side::Buy;      // ignored for cancel and amend
    Price price = 0;            // ignored for market and cancel
    Qty qty = 0;
};
struct Order { Id id; Side side; Price price; Qty qty; };
struct Fill { Id maker, taker; Price price; Qty qty; };
struct Top { Price price = 0; std::int64_t qty = 0; };
enum class Error { None, Invalid, Duplicate, Unknown, Full };
inline const char* reason(Error e) {
    switch(e) {
        case Error::Invalid: return "invalid-values";
        case Error::Duplicate: return "duplicate-id";
        case Error::Unknown: return "unknown-id";
        case Error::Full: return "capacity";
        default: return "ok";
    }
}
struct Result { Error error = Error::None; Qty resting = 0, expired = 0; };
struct Limits {
    Id ids, live;
    Limits(Id max_ids = 1000000, Id max_live = 65536) : ids(max_ids), live(max_live) {
        if (!ids || !live || live > ids || ids > 10000000)
            throw std::invalid_argument("require 1 <= live <= ids <= 10000000");
    }
};
struct Ignore { void operator()(Fill) const noexcept {} };
}
