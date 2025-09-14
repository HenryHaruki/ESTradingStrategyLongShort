# Pull Request: EMA Momentum Universe Long-Short Trading Strategy

## Summary
This PR introduces a QuantConnect algorithmic trading strategy that uses Exponential Moving Average (EMA) crossover signals to identify momentum-based entry opportunities for both Long and Short positions in a manually selected universe of stocks. The strategy implements intraday trading with comprehensive direction-specific exit logic and automatic end-of-day liquidation.

## Strategy Logic

### Entry Conditions
- **Moving Average Signals**: 
  - **Long Entry**: Fast EMA (10-period) > Slow EMA (30-period) - Bullish signal
  - **Short Entry**: Slow EMA (30-period) > Fast EMA (10-period) - Bearish signal
- **Position Check**: Stock must not already be held in portfolio
- **Time Window**: Trades only executed between 10:00 AM - 12:00 PM EST
- **Daily Frequency**: Maximum one entry per symbol per day (any direction)
- **Mutually Exclusive**: Long and Short signals cannot occur simultaneously

### Long Entry Conditions (10:00 AM - 12:00 PM)
**ALL conditions must be true for Long entry:**

1. **Portfolio Check**: `not Portfolio[symbol].Invested` - No current position in symbol
2. **Technical Signal**: `Fast EMA > Slow EMA` - Bullish momentum signal  
3. **EMA Readiness**: `averages[symbol].is_ready()` - Both EMAs have sufficient data
4. **Same-Day Prevention**: `last_trade_date != current_date` - Not traded today (any direction)
5. **Time Window**: `10:00 AM ≤ current_time ≤ 12:00 PM` - Within entry window

**Long Entry Actions:**
- Set position size: `+1 / number_of_symbols` (positive allocation)
- Record entry price, highest price tracking, trade date
- Set `tradingDirection = 'Long'`
- Debug log with Fast MA, Slow MA values, and direction

### Short Entry Conditions (10:00 AM - 12:00 PM)
**ALL conditions must be true for Short entry:**

1. **Portfolio Check**: `not Portfolio[symbol].Invested` - No current position in symbol
2. **Technical Signal**: `Slow EMA > Fast EMA` - Bearish momentum signal  
3. **EMA Readiness**: `averages[symbol].is_ready()` - Both EMAs have sufficient data
4. **Same-Day Prevention**: `last_trade_date != current_date` - Not traded today (any direction)
5. **Time Window**: `10:00 AM ≤ current_time ≤ 12:00 PM` - Within entry window

**Short Entry Actions:**
- Set position size: `-1 / number_of_symbols` (negative allocation for short)
- Record entry price, lowest price tracking, trade date
- Set `tradingDirection = 'Short'`
- Debug log with Fast MA, Slow MA values, and direction

### Long Exit Conditions (Priority Order)
The strategy implements a four-tier exit logic system for Long positions:

**Long Exit Condition 1: Trailing Stop Loss (ALWAYS ACTIVE)**
- **Trigger**: `current_price ≤ (highest_price × 0.95)` AND `current_price > (entry_price × 1.005)`
- **Translation**: Price drops 5% from peak BUT still showing minimum 0.5% profit
- **Purpose**: Lock in profits while allowing for minor fluctuations

**Long Exit Condition 2: Hard Stop Loss (ALWAYS ACTIVE)**  
- **Trigger**: `current_price ≤ (entry_price × 0.90)`
- **Translation**: Price drops 10% below entry price
- **Purpose**: Limit maximum loss per Long position

**Long Exit Condition 3: MA Crossover Check (3:30 PM - 3:58 PM ONLY)**
- **HOLDING**: If `Fast MA > Slow MA` → Log "LONG HOLDING", continue until 3:58 PM
- **EXIT**: If `Slow MA > Fast MA` → Exit immediately (bearish reversal)

### Short Exit Conditions (Priority Order)
The strategy implements inverse exit logic for Short positions:

**Short Exit Condition 1: Trailing Stop Loss (ALWAYS ACTIVE)**
- **Trigger**: `current_price ≥ (lowest_price × 1.05)` AND `current_price < (entry_price × 0.995)`
- **Translation**: Price rises 5% from lowest point BUT still showing minimum 0.5% profit
- **Purpose**: Lock in Short profits while allowing for minor fluctuations

**Short Exit Condition 2: Hard Stop Loss (ALWAYS ACTIVE)**  
- **Trigger**: `current_price ≥ (entry_price × 1.10)`
- **Translation**: Price rises 10% above entry price
- **Purpose**: Limit maximum loss per Short position

**Short Exit Condition 3: MA Crossover Check (3:30 PM - 3:58 PM ONLY)**
- **HOLDING**: If `Slow MA > Fast MA` → Log "SHORT HOLDING", continue until 3:58 PM
- **EXIT**: If `Fast MA > Slow MA` → Exit immediately (bullish reversal)

### End-of-Day Liquidation (ALWAYS ACTIVE)**
- **Trigger**: `current_time ≥ 3:58 PM`
- **Purpose**: Force closure of all positions (Long and Short) before market close

## Trading Scenarios & Logic Flow

### Long Entry Scenarios
1. **✅ Long Entry**: 11:00 AM, Fast MA > Slow MA, not invested, not traded today → **ENTER LONG** (+1/3 allocation)
2. **❌ Long Wrong Time**: 2:00 PM, Fast MA > Slow MA, not invested → **NO ENTRY** (outside 10AM-12PM window)
3. **❌ Long Same Day Block**: 11:30 AM, Fast MA > Slow MA, exited Short at 10:45 AM → **NO ENTRY** (cross-direction block)
4. **❌ Long Already Invested**: 11:00 AM, Fast MA > Slow MA, position exists → **NO ENTRY** (portfolio check fails)

### Short Entry Scenarios  
5. **✅ Short Entry**: 11:15 AM, Slow MA > Fast MA, not invested, not traded today → **ENTER SHORT** (-1/3 allocation)
6. **❌ Short Wrong Time**: 9:30 AM, Slow MA > Fast MA, not invested → **NO ENTRY** (outside 10AM-12PM window)
7. **❌ Short Same Day Block**: 11:20 AM, Slow MA > Fast MA, exited Long at 10:30 AM → **NO ENTRY** (cross-direction block)
8. **❌ Short Already Invested**: 11:00 AM, Slow MA > Fast MA, position exists → **NO ENTRY** (portfolio check fails)

### Exit Scenarios & Priority Logic

#### **Long Exit Scenarios (Always Active)**
9. **🛑 Long Hard Stop**: Price drops to 90% of entry → **LONG EXIT** (loss protection)
10. **💰 Long Trailing Stop**: Price drops 5% from peak + still shows 0.5%+ profit → **LONG EXIT** (profit lock-in)

#### **Long Time-Specific Exits (3:30 PM - 3:58 PM)**
11. **🔄 Long HOLDING**: 3:35 PM, Fast MA > Slow MA → **LOG "LONG HOLDING"**, continue until 3:58 PM
12. **❌ Long MA Exit**: 3:45 PM, Slow MA > Fast MA → **LONG EXIT** (bearish reversal)

#### **Short Exit Scenarios (Always Active)**  
13. **🛑 Short Hard Stop**: Price rises to 110% of entry → **SHORT EXIT** (loss protection)
14. **💰 Short Trailing Stop**: Price rises 5% from lowest + still shows 0.5%+ profit → **SHORT EXIT** (profit lock-in)

#### **Short Time-Specific Exits (3:30 PM - 3:58 PM)**
15. **🔄 Short HOLDING**: 3:40 PM, Slow MA > Fast MA → **LOG "SHORT HOLDING"**, continue until 3:58 PM
16. **❌ Short MA Exit**: 3:50 PM, Fast MA > Slow MA → **SHORT EXIT** (bullish reversal)

#### **Final Exit**
17. **⏰ End-of-Day**: 3:58 PM → **FORCE EXIT** all remaining positions (Long and Short)

### Priority Conflict Resolution

#### **Long Stop vs MA Conflicts (Profit Maximization)**
**Situation**: 3:35 PM, Long trailing stop triggered + Fast MA > Slow MA
- **Winner**: Trailing Stop (Exit with profit)
- **Logic**: Secure realized gains over potential future gains
- **Result**: Maximizes profit by locking in minimum 0.5% return

#### **Short Stop vs MA Conflicts (Profit Maximization)**
**Situation**: 3:40 PM, Short trailing stop triggered + Slow MA > Fast MA  
- **Winner**: Trailing Stop (Exit with profit)
- **Logic**: Secure realized gains over potential future gains
- **Result**: Maximizes profit by locking in minimum 0.5% return

#### **Multiple Stop Conflicts (Loss Minimization)**  
**Situation**: Hard stop + trailing stop both triggered (any direction)
- **Winner**: Hard Stop (checked first in code)
- **Logic**: Loss limitation takes priority over profit-taking
- **Result**: Minimizes loss by enforcing maximum loss threshold

### Strengthened Same-Day Re-Entry Prevention
18. **Long → Short Block**: Exit Long at 11:30 AM → Try Short at 11:45 AM → **❌ BLOCKED** (cross-direction)
19. **Short → Long Block**: Exit Short at 10:45 AM → Try Long at 11:30 AM → **❌ BLOCKED** (cross-direction)
20. **Same Direction Block**: Exit Long at 2:30 PM → Try Long at 3:00 PM → **❌ BLOCKED** (same-day prevention)
21. **Next Day Reset**: Exit Short today → Next trading day 10:30 AM Long attempt → **✅ ALLOWED**

### Symbol Processing & Position Sizing
**Independent Symbol Evaluation:**
- Each symbol (XM, STX, LUV) is evaluated separately in real-time
- Symbols can have different positions simultaneously: Long XM, Short STX, No position LUV
- Each symbol maintains separate EMA calculations, entry/exit tracking, and risk management
- Entry/exit decisions are made independently based on each symbol's individual price action and EMA signals

**Position Sizing:**
- Equal weight allocation: `1 / number_of_symbols` per position
- With 3 symbols: 33.3% allocation per position
- Maximum portfolio exposure: 100% (if all 3 symbols have positions in same direction)

## Parameters

| Parameter | Value | Description |
|-----------|-------|-------------|
| **Universe** | ["XM", "STX", "LUV"] | Manual stock selection |
| **Fast EMA** | 10 periods | Short-term trend indicator |
| **Slow EMA** | 30 periods | Long-term trend indicator |
| **Entry Window** | 10:00 AM - 12:00 PM | Trading time restriction (both directions) |
| **MA Exit Window** | 3:30 PM - 3:58 PM | MA crossover monitoring period |
| **Long Trailing Stop** | 5% from highest price | Long profit protection mechanism |
| **Long Stop Loss** | 10% below entry price | Long risk management threshold |
| **Long Min Profit** | 0.5% | Required gain before Long trailing stop activates |
| **Short Trailing Stop** | 5% from lowest price | Short profit protection mechanism |
| **Short Stop Loss** | 10% above entry price | Short risk management threshold |
| **Short Min Profit** | 0.5% | Required gain before Short trailing stop activates |
| **EOD Exit** | 3:58 PM | Daily position closure (all directions) |
| **Resolution** | Minute | Data frequency |
| **Backtest Period** | May 27 - May 30, 2025 | Testing timeframe |
| **Initial Capital** | $100,000 | Starting portfolio value |

## Key Features

### Risk Management
- Position-level stop losses and trailing stops with separate Long/Short variables
- Strengthened same-day re-entry prevention (blocks any direction after any trade)
- Forced end-of-day liquidation at 3:58 PM for all positions
- Single entry per symbol per day (maintained even after exits)
- Direction-specific exit logic with four distinct conditions each

### Technical Analysis
- Dual EMA system for trend identification (10/30 periods)
- Real-time price tracking: highest prices (Long) and lowest prices (Short)
- Momentum-based entry filtering with mutually exclusive signals
- MA crossover monitoring for late-day exits (3:30 PM onwards)
- Inverse MA logic: Long holds on Fast>Slow, Short holds on Slow>Fast

### Position Tracking
- Trading direction variable ('Long' or 'Short') set on entry
- Detailed debug logging for all Long/Short entry and exit events
- Comprehensive position cleanup while preserving cross-direction re-entry prevention
- Separate price tracking dictionaries for Long (highest) and Short (lowest) positions

## Code Architecture

### Main Functions
- `check_exit_logic()`: Master exit dispatcher for Long and Short positions
- `check_long_exit_conditions()`: Long-specific exit logic with downward price protection
- `check_short_exit_conditions()`: Short-specific exit logic with upward price protection
- `cleanup_position()`: Position tracking cleanup while preserving cross-direction re-entry prevention
- `LiquidateAll()`: End-of-day position closure and daily reset for all directions

### Configuration Variables
**Long Position Variables:**
- `long_trailing_stop_percentage = 0.05`: 5% trailing stop below highest price
- `long_stop_loss_percentage = 0.10`: 10% hard stop loss below entry price
- `long_min_profit_percentage = 0.005`: 0.5% minimum profit threshold

**Short Position Variables:**
- `short_trailing_stop_percentage = 0.05`: 5% trailing stop above lowest price
- `short_stop_loss_percentage = 0.10`: 10% hard stop loss above entry price
- `short_min_profit_percentage = 0.005`: 0.5% minimum profit threshold

**Shared Variables:**
- `entry_prices = {}`: Entry prices for any position direction
- `last_trade_dates = {}`: Same-day re-entry prevention (any direction)
- `tradingDirection = {}`: Position direction tracking ('Long' or 'Short')

## Known Limitations & Future Enhancements

### Current Limitations
1. **Manual universe selection** - symbols hardcoded in strategy
2. **No liquidity/price filtering** - all symbols treated equally regardless of volume/price
3. **Basic position sizing** - equal weight allocation only
4. **Fixed time windows** - entry (10AM-12PM) and exit monitoring (3:30PM+) periods
5. **No dynamic universe updates** - static symbol list throughout backtest

### Planned Enhancements

#### **CSV Integration & Dynamic Universe**
- **Symbol Universe**: Download trading symbols and dates from Dropbox CSV file
- **Dynamic Loading**: Update symbol list daily based on CSV content
- **Flexible Date Range**: Configure backtest periods via CSV parameters
- **Universe Filtering**: Add CSV-based filters for market cap, volume, price, sector

#### **Output & Monitoring**
- **Trade Logging**: Export all entry/exit events to CSV format
- **Performance Metrics**: Generate daily P&L, drawdown, and risk metrics to CSV
- **Webhook Integration**: Automatically upload results to online location (Google Drive, S3, etc.)
- **Real-time Alerts**: Send trade notifications via webhooks to external systems
- **Portfolio Snapshots**: Daily position summaries with symbol-level performance

#### **Advanced Features**
- **Position Sizing Models**: Kelly Criterion, risk parity, volatility-based sizing
- **Dynamic Risk Management**: Adaptive stop levels based on volatility
- **Multi-timeframe Analysis**: Incorporate daily/weekly trend filters
- **Correlation Filters**: Avoid over-concentration in correlated symbols

## Files Changed
- `main.py`: Complete Long-Short strategy implementation with EMAMomentumUniverse class, SelectionData helper class, and comprehensive direction-specific exit logic system

## Testing
Strategy configured for backtesting from May 27 - May 30, 2025 with minute-resolution data on QuantConnect platform. 

**Current Testing Features:**
- Independent symbol evaluation: Each of 3 symbols (XM, STX, LUV) processed separately
- Detailed debug logging for all Long/Short entry and exit events per symbol
- Comprehensive scenario coverage including mixed portfolios (Long + Short simultaneously)
- Real-time position tracking with symbol-specific risk management

**Future Testing Enhancements:**
- CSV-driven backtesting with configurable symbol universe and date ranges
- Automated result export to CSV files with webhook delivery
- Performance analytics with symbol-level attribution and portfolio-level metrics

## Key Implementation Features
- **Independent Symbol Processing**: Each symbol evaluated separately with individual EMA calculations and position tracking
- **Mixed Portfolio Capability**: Can simultaneously hold Long, Short, and No positions across different symbols
- **Mutually Exclusive Entry Signals**: Per symbol - Long (Fast>Slow) and Short (Slow>Fast) cannot occur simultaneously for same symbol
- **Cross-Direction Re-Entry Prevention**: Any trade blocks both Long and Short entries for same symbol same day
- **Direction-Specific Risk Management**: Separate trailing stops, hard stops, and profit thresholds for Long vs Short
- **Inverse Exit Logic**: Long exits on downward moves, Short exits on upward moves
- **Symbol-Specific Position Tracking**: Individual dictionaries track highest prices (Longs) and lowest prices (Shorts) per symbol
- **Priority-Based Exit System**: Hard stops override trailing stops, stops override MA signals, evaluated per symbol

## Practical Example
At 11:00 AM, the strategy might simultaneously:
- Enter **Long XM** (Fast MA > Slow MA): +33.3% allocation
- Enter **Short STX** (Slow MA > Fast MA): -33.3% allocation  
- Hold **No position LUV** (EMAs equal): 0% allocation

Total Portfolio: 33.3% net exposure (Long bias)