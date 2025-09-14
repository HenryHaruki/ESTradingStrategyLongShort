# Pull Request: EMA Momentum Universe Trading Strategy

## Summary
This PR introduces a QuantConnect algorithmic trading strategy that uses Exponential Moving Average (EMA) crossover signals to identify momentum-based entry opportunities in a manually selected universe of stocks. The strategy implements intraday trading with comprehensive exit logic and automatic end-of-day liquidation.

## Strategy Logic

### Entry Conditions
- **Moving Average Signal**: Fast EMA (10-period) must be above Slow EMA (30-period)
- **Position Check**: Stock must not already be held in portfolio
- **Time Window**: Trades only executed between 10:00 AM - 12:00 PM EST
- **Daily Frequency**: Maximum one entry per symbol per day
- **Position Direction**: All entries are Long positions with tradingDirection variable set to 'Long'

### Long Entry Conditions (10:00 AM - 12:00 PM)
**ALL conditions must be true for entry:**

1. **Portfolio Check**: `not Portfolio[symbol].Invested` - No current position in symbol
2. **Technical Signal**: `Fast EMA > Slow EMA` - Bullish momentum signal  
3. **EMA Readiness**: `averages[symbol].is_ready()` - Both EMAs have sufficient data
4. **Same-Day Prevention**: `last_trade_date != current_date` - Not already traded today
5. **Time Window**: `10:00 AM ≤ current_time ≤ 12:00 PM` - Within entry window

**Entry Actions:**
- Set position size: `1 / number_of_symbols` (equal weight allocation)
- Record entry price, trade date, and set `tradingDirection = 'Long'`
- Debug log entry with Fast MA, Slow MA values, and trading direction

### Long Exit Conditions (Priority Order)
The strategy implements a four-tier exit logic system checked on every data tick:

**Exit Condition 1: Trailing Stop Loss (ALWAYS ACTIVE)**
- **Trigger**: `current_price ≤ (highest_price × 0.95)` AND `current_price > (entry_price × 1.005)`
- **Translation**: Price drops 5% from peak BUT still showing minimum 0.5% profit
- **Purpose**: Lock in profits while allowing for minor fluctuations

**Exit Condition 2: Hard Stop Loss (ALWAYS ACTIVE)**  
- **Trigger**: `current_price ≤ (entry_price × 0.90)`
- **Translation**: Price drops 10% below entry price
- **Purpose**: Limit maximum loss per position

**Exit Condition 3: MA Crossover Check (3:30 PM - 3:58 PM ONLY)**
- **Conditions**: `tradingDirection == 'Long'` AND `3:30 PM ≤ current_time ≤ 3:58 PM`
- **Situation A - HOLDING**: If `Fast MA > Slow MA` → Log "HOLDING", continue until 3:58 PM
- **Situation B - EXIT**: If `Slow MA > Fast MA` → Exit immediately
- **Purpose**: Late-day momentum assessment for position management

**Exit Condition 4: End-of-Day Liquidation (ALWAYS ACTIVE)**
- **Trigger**: `current_time ≥ 3:58 PM`
- **Purpose**: Force closure of all positions before market close

## Trading Scenarios & Logic Flow

### Entry Scenarios
1. **✅ Successful Entry**: 11:00 AM, Fast MA > Slow MA, not invested, not traded today → **ENTER LONG**
2. **❌ Wrong Time**: 2:00 PM, Fast MA > Slow MA, not invested → **NO ENTRY** (outside 10AM-12PM window)
3. **❌ Same Day Block**: 11:30 AM, Fast MA > Slow MA, exited earlier at 10:45 AM → **NO ENTRY** (same-day prevention)
4. **❌ Already Invested**: 11:00 AM, Fast MA > Slow MA, position exists → **NO ENTRY** (portfolio check fails)
5. **❌ No Signal**: 11:00 AM, Slow MA > Fast MA → **NO ENTRY** (bearish signal)

### Exit Scenarios & Priority Logic

#### **High Priority Exits (Always Active)**
6. **🛑 Hard Stop Loss**: Price drops to 90% of entry → **EXIT** (maximum loss protection)
7. **💰 Trailing Stop**: Price drops 5% from peak + still shows 0.5%+ profit → **EXIT** (profit lock-in)

#### **Time-Specific Exits (3:30 PM - 3:58 PM)**
8. **🔄 HOLDING State**: 3:35 PM, Fast MA > Slow MA → **LOG HOLDING**, continue until 3:58 PM
9. **❌ MA Crossover Exit**: 3:45 PM, Slow MA > Fast MA → **EXIT IMMEDIATELY** (momentum reversal)

#### **Final Exit**
10. **⏰ End-of-Day**: 3:58 PM → **FORCE EXIT** all remaining positions

### Priority Conflict Resolution

#### **Scenario: Stop vs MA Conflict (Profit Maximization)**
**Situation**: 3:35 PM, trailing stop triggered + Fast MA > Slow MA
- **Winner**: Trailing Stop (Exit with profit)
- **Logic**: Secure realized gains over potential future gains
- **Result**: Maximizes profit by locking in minimum 0.5% return

#### **Scenario: Multiple Stop Conflict (Loss Minimization)**  
**Situation**: Hard stop + trailing stop both triggered (with different risk parameters)
- **Winner**: Hard Stop (checked first in code)
- **Logic**: Loss limitation takes priority over profit-taking
- **Result**: Minimizes loss by enforcing maximum loss threshold

### Same-Day Re-Entry Prevention
11. **Early Exit → Re-Entry Attempt**: Exit at 11:30 AM via stop loss → Try re-enter at 11:45 AM → **❌ BLOCKED**
12. **Next Day Reset**: Exit today → Next trading day 10:30 AM entry attempt → **✅ ALLOWED**

### Position Sizing
Equal weight allocation: `1 / number_of_symbols` per position

## Parameters

| Parameter | Value | Description |
|-----------|-------|-------------|
| **Universe** | ["XM", "STX", "LUV"] | Manual stock selection |
| **Fast EMA** | 10 periods | Short-term trend indicator |
| **Slow EMA** | 30 periods | Long-term trend indicator |
| **Entry Window** | 10:00 AM - 12:00 PM | Trading time restriction |
| **MA Exit Window** | 3:30 PM - 3:58 PM | MA crossover monitoring period |
| **Long Trailing Stop** | 5% from highest price | Profit protection mechanism |
| **Long Stop Loss** | 10% from entry price | Risk management threshold |
| **Long Min Profit** | 0.5% | Required gain before trailing stop activates |
| **EOD Exit** | 3:58 PM | Daily position closure |
| **Resolution** | Minute | Data frequency |
| **Backtest Period** | May 27 - May 30, 2025 | Testing timeframe |
| **Initial Capital** | $100,000 | Starting portfolio value |

## Key Features

### Risk Management
- Position-level stop losses and trailing stops with configurable Long-specific variables
- Daily reset of trading flags with same-day re-entry prevention
- Forced end-of-day liquidation at 3:58 PM
- Single entry per symbol per day (maintained even after exits)
- Comprehensive exit logic with four distinct conditions

### Technical Analysis
- Dual EMA system for trend identification (10/30 periods)
- Real-time price tracking for exit signals
- Momentum-based entry filtering
- MA crossover monitoring for late-day exits (3:30 PM onwards)

### Position Tracking
- Trading direction variable ('Long') set on entry
- Detailed debug logging for all entry and exit events
- Comprehensive position cleanup while preserving same-day re-entry prevention

## Code Architecture

### Main Functions
- `check_exit_logic()`: Comprehensive exit condition handler with four distinct exit types
- `cleanup_position()`: Position tracking cleanup while preserving same-day re-entry prevention
- `LiquidateAll()`: End-of-day position closure and daily reset

### Configuration Variables
- `long_trailing_stop_percentage = 0.05`: 5% trailing stop
- `long_stop_loss_percentage = 0.10`: 10% hard stop loss
- `long_min_profit_percentage = 0.005`: 0.5% minimum profit threshold

## Known Limitations & Future Enhancements

1. **Long-only strategy** - no short selling capability
2. **Fixed universe** - manual stock selection only
3. **No liquidity/price filtering** - all symbols treated equally
4. **Basic position sizing** - equal weight allocation
5. **Fixed time windows** - entry (10AM-12PM) and exit monitoring (3:30PM+) periods

## Files Changed
- `main.py`: Complete strategy implementation with EMAMomentumUniverse class, SelectionData helper class, and comprehensive exit logic system

## Testing
Strategy configured for backtesting from May 27 - May 30, 2025 with minute-resolution data on QuantConnect platform. Includes detailed debug logging for all entry and exit events.