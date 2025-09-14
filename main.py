#from AlgorithmImports import *
#from QuantConnect import *
#from QuantConnect import Resolution
#from QuantConnect.Indicators import *

from AlgorithmImports import *
import numpy as np
from QuantConnect import *
from datetime import time

# Comment on current code:
# 1. Long only.  if we want to do long and short, 1 way is to have 2 arrays for long symbols and short symbols. 
# 2. Current code also have no number of stocks to trade.  The holdings is determined by self.SetHoldings(symbol, 1/len(self.symbols)).  
# 3. Once we enter, there is no toggle to prevent the position a second time, prior to the Scheduled Time. 
# 4. Code does not factor in liquidity of stock or price of stock. We should decide whether this filter is done in this strategy or in an excel/python pre-processing function.
# 5. We do not allow this buy strategy to consider shorting if the conditions call for it. 
# 6. For EOD exit, we are using scheduled time, rather than a time check wihtin the OnData function.
# 7. (To do) Trailing PT stop percentage should be based on profit, rather than entry price. 
# 8. Can consider to put in additional set of MA
# 9. (To do) Write a function to figure out whether there is a gap up and gap down from the previous day.  Compare against the previous one.  https://www.youtube.com/watch?v=gjQxUMW5vJQ  can also check price criterion and volume criterion. 
# 10. (To do) Display the chart in the day before, and not just the trading day. 
# 11. (To do) Find a way to load up various stocks every day.  


class EMAMomentumUniverse(QCAlgorithm):

    def Initialize(self):
        self.SetStartDate(2025, 5, 27)
        self.SetEndDate(2025, 5, 30)
        self.SetCash(100000)
        self.UniverseSettings.Resolution = Resolution.MINUTE

        # Long Position Risk Management Variables
        self.long_trailing_stop_percentage = 0.05  # 5% trailing stop below highest price
        self.long_stop_loss_percentage = 0.10      # 10% stop loss below entry price
        self.long_min_profit_percentage = 0.005    # 0.5% minimum profit before trailing stop activates

        # Short Position Risk Management Variables
        self.short_trailing_stop_percentage = 0.05  # 5% trailing stop above lowest price
        self.short_stop_loss_percentage = 0.10      # 10% stop loss above entry price
        self.short_min_profit_percentage = 0.005    # 0.5% minimum profit before trailing stop activates

        # Define the manual universe - INDEPENDENT SYMBOL PROCESSING
        # Each symbol is evaluated separately with individual EMA calculations and position tracking
        # Strategy can simultaneously hold: Long XM, Short STX, No position LUV
        symbols = ["XM", "STX", "LUV"]     # 3 symbols processed independently
        # symbols = ["IBM", "AAPL", "GOOGL"]  # Alternative universe for testing
        self.symbols = [self.AddEquity(symbol,self.UniverseSettings.Resolution).Symbol for symbol in symbols]
        self.averages = {symbol: SelectionData() for symbol in self.symbols}  # Separate EMA calculations per symbol
        self.AddUniverse(self.CoarseSelectionFunction) 

        # SYMBOL-SPECIFIC POSITION TRACKING DICTIONARIES
        # Each symbol maintains separate tracking for independent risk management
        self.entry_prices = {}  # Dictionary for entry prices (per symbol)
        self.highest_prices = {}  # Dictionary for highest prices (Long positions only)
        self.lowest_prices = {}  # Dictionary for lowest prices (Short positions only)
        self.last_trade_dates = {}  # Dictionary for last trade dates (prevents same-day re-entry any direction)
        self.tradingDirection = {}  # Dictionary for trading direction ('Long' or 'Short' per symbol)
        # Schedule an event to liquidate all holdings at 3:58 PM each day
        self.Schedule.On(self.DateRules.EveryDay(), self.TimeRules.At(15, 58), self.LiquidateAll)

    def CoarseSelectionFunction(self, universe):  
        selected = []
        
        for coarse in universe:  
            symbol = coarse.Symbol

            # we create moving averages for all stofcks in the coarse selection universe, which we got from the "symbols" array
            # Only consider symbols that are part of the manual universe
            if symbol in self.symbols:
                if symbol not in self.averages:
                    self.averages[symbol] = SelectionData() 
                    self.averages[symbol].update(self.Time, coarse.AdjustedPrice)

                if self.averages[symbol].is_ready() and self.averages[symbol].fast > self.averages[symbol].slow:
                        selected.append(symbol)
        
        # once the MA are created, then we return the symbols object. 
        return selected

    def OnData(self, data):
        # INDEPENDENT SYMBOL PROCESSING LOOP
        # Each symbol (XM, STX, LUV) is evaluated separately for entry/exit decisions
        # Allows mixed portfolio: Long XM, Short STX, No position LUV simultaneously
        for symbol in self.symbols:
            if data.ContainsKey(symbol) and data[symbol] is not None:
                current_price = data[symbol].Close
                self.averages[symbol].update(self.Time, current_price)

                # EXIT LOGIC - SYMBOL-SPECIFIC PROCESSING
                # Each symbol's position tracked and managed independently
                if self.Portfolio[symbol].Invested:
                    
                    # Update highest price for Long positions
                    if symbol in self.tradingDirection and self.tradingDirection[symbol] == 'Long':
                        if symbol not in self.highest_prices or current_price > self.highest_prices[symbol]:
                            self.highest_prices[symbol] = current_price
                    
                    # Update lowest price for Short positions
                    elif symbol in self.tradingDirection and self.tradingDirection[symbol] == 'Short':
                        if symbol not in self.lowest_prices or current_price < self.lowest_prices[symbol]:
                            self.lowest_prices[symbol] = current_price

                    # Check exit logic conditions
                    self.check_exit_logic(symbol, current_price)
               
                # ENTRY LOGIC - INDEPENDENT SYMBOL EVALUATION
                # Each symbol evaluated separately for Long/Short entry opportunities
                # Mutually exclusive per symbol: Long (Fast>Slow) OR Short (Slow>Fast)
                
                # Get last trade date for same-day re-entry prevention (any direction)
                last_trade_date = self.last_trade_dates.get(symbol, None)  

                # Entry conditions checked independently for this symbol
                if (not self.Portfolio[symbol].Invested and 
                    self.averages[symbol].is_ready() and 
                    last_trade_date != self.Time.date() and 
                    time(10, 0) <= self.Time.time() <= time(12, 0)):
                    
                    fast_ma = self.averages[symbol].fast.Current.Value
                    slow_ma = self.averages[symbol].slow.Current.Value
                    
                    # LONG ENTRY: Fast MA > Slow MA (bullish signal for this specific symbol)
                    if self.averages[symbol].fast > self.averages[symbol].slow:
                        self.SetHoldings(symbol, 1/len(self.symbols))  # Equal weight: 1/3 = 33.3% allocation
                        self.entry_prices[symbol] = current_price
                        self.highest_prices[symbol] = current_price  # Initialize highest price tracking for this symbol
                        self.last_trade_dates[symbol] = self.Time.date()  # Block re-entry this symbol (any direction)
                        self.tradingDirection[symbol] = 'Long'
                        self.Debug(f"LONG ENTRY: Symbol: {symbol}, Fast MA: {fast_ma:.2f}, Slow MA: {slow_ma:.2f}, Trading Direction: {self.tradingDirection[symbol]}")
                    
                    # SHORT ENTRY: Slow MA > Fast MA (bearish signal for this specific symbol)
                    elif self.averages[symbol].slow > self.averages[symbol].fast:
                        self.SetHoldings(symbol, -1/len(self.symbols))  # Equal weight: -1/3 = -33.3% allocation (short)
                        self.entry_prices[symbol] = current_price
                        self.lowest_prices[symbol] = current_price  # Initialize lowest price tracking for this symbol
                        self.last_trade_dates[symbol] = self.Time.date()  # Block re-entry this symbol (any direction)
                        self.tradingDirection[symbol] = 'Short'
                        self.Debug(f"SHORT ENTRY: Symbol: {symbol}, Fast MA: {fast_ma:.2f}, Slow MA: {slow_ma:.2f}, Trading Direction: {self.tradingDirection[symbol]}")
                    
                    # NO ENTRY: Fast MA = Slow MA (no clear signal for this symbol)

    # SYMBOL-SPECIFIC EXIT LOGIC DISPATCHER
    def check_exit_logic(self, symbol, current_price):
        """
        Symbol-specific exit logic that checks multiple exit conditions for both Long and Short positions.
        Each symbol's position managed independently with direction-specific risk management:
        1. Trailing stop loss (direction-specific per symbol)
        2. Hard stop loss (direction-specific per symbol) 
        3. MA crossover exit (direction-specific per symbol, 3:30-3:58 PM)
        4. End-of-Day liquidation (handled by scheduled function for all symbols)
        """
        if symbol not in self.entry_prices or symbol not in self.tradingDirection:
            return
            
        entry_price = self.entry_prices[symbol]
        direction = self.tradingDirection[symbol]
        
        # Route to direction-specific exit logic for this symbol
        if direction == 'Long':
            self.check_long_exit_conditions(symbol, current_price, entry_price)
        elif direction == 'Short':
            self.check_short_exit_conditions(symbol, current_price, entry_price)

    def check_long_exit_conditions(self, symbol, current_price, entry_price):
        """Long position exit conditions"""
        
        # Long Exit Condition 1: Trailing Stop Loss
        if symbol in self.highest_prices:
            highest_price = self.highest_prices[symbol]
            trailing_stop_price = highest_price * (1 - self.long_trailing_stop_percentage)
            min_profit_threshold = entry_price * (1 + self.long_min_profit_percentage)
            
            if current_price <= trailing_stop_price and current_price > min_profit_threshold:
                self.Liquidate(symbol)
                self.Debug(f"LONG EXIT (Trailing Stop): {symbol} - Price: {current_price:.2f}, Trailing Stop: {trailing_stop_price:.2f}")
                self.cleanup_position(symbol)
                return
        
        # Long Exit Condition 2: Hard Stop Loss
        long_stop_loss_threshold = entry_price * (1 - self.long_stop_loss_percentage)
        if current_price <= long_stop_loss_threshold:
            self.Liquidate(symbol)
            self.Debug(f"LONG EXIT (Stop Loss): {symbol} - Price: {current_price:.2f}, Stop: {long_stop_loss_threshold:.2f}")
            self.cleanup_position(symbol)
            return

        # Long Exit Condition 3: MA Crossover Check (3:30 PM - 3:58 PM)
        if (time(15, 30) <= self.Time.time() <= time(15, 58) and self.averages[symbol].is_ready()):
            fast_ma = self.averages[symbol].fast.Current.Value
            slow_ma = self.averages[symbol].slow.Current.Value
            
            # HOLDING: If Fast MA > Slow MA, continue until 3:58 PM
            if self.averages[symbol].fast > self.averages[symbol].slow:
                self.Debug(f"LONG HOLDING (MA Check 3:30-3:58): {symbol} - Fast MA: {fast_ma:.2f} > Slow MA: {slow_ma:.2f}")
                
            # EXIT: If Slow MA > Fast MA, exit immediately
            elif self.averages[symbol].slow > self.averages[symbol].fast:
                self.Liquidate(symbol)
                self.Debug(f"LONG EXIT (MA Crossover 3:30-3:58): {symbol} - Slow MA: {slow_ma:.2f} > Fast MA: {fast_ma:.2f}")
                self.cleanup_position(symbol)
                return

    def check_short_exit_conditions(self, symbol, current_price, entry_price):
        """Short position exit conditions (inverse of Long)"""
        
        # Short Exit Condition 1: Trailing Stop Loss
        if symbol in self.lowest_prices:
            lowest_price = self.lowest_prices[symbol]
            trailing_stop_price = lowest_price * (1 + self.short_trailing_stop_percentage)
            min_profit_threshold = entry_price * (1 - self.short_min_profit_percentage)
            
            if current_price >= trailing_stop_price and current_price < min_profit_threshold:
                self.Liquidate(symbol)
                self.Debug(f"SHORT EXIT (Trailing Stop): {symbol} - Price: {current_price:.2f}, Trailing Stop: {trailing_stop_price:.2f}")
                self.cleanup_position(symbol)
                return
        
        # Short Exit Condition 2: Hard Stop Loss
        short_stop_loss_threshold = entry_price * (1 + self.short_stop_loss_percentage)
        if current_price >= short_stop_loss_threshold:
            self.Liquidate(symbol)
            self.Debug(f"SHORT EXIT (Stop Loss): {symbol} - Price: {current_price:.2f}, Stop: {short_stop_loss_threshold:.2f}")
            self.cleanup_position(symbol)
            return

        # Short Exit Condition 3: MA Crossover Check (3:30 PM - 3:58 PM)
        if (time(15, 30) <= self.Time.time() <= time(15, 58) and self.averages[symbol].is_ready()):
            fast_ma = self.averages[symbol].fast.Current.Value
            slow_ma = self.averages[symbol].slow.Current.Value
            
            # HOLDING: If Slow MA > Fast MA, continue until 3:58 PM
            if self.averages[symbol].slow > self.averages[symbol].fast:
                self.Debug(f"SHORT HOLDING (MA Check 3:30-3:58): {symbol} - Slow MA: {slow_ma:.2f} > Fast MA: {fast_ma:.2f}")
                
            # EXIT: If Fast MA > Slow MA, exit immediately (bullish reversal)
            elif self.averages[symbol].fast > self.averages[symbol].slow:
                self.Liquidate(symbol)
                self.Debug(f"SHORT EXIT (MA Crossover 3:30-3:58): {symbol} - Fast MA: {fast_ma:.2f} > Slow MA: {slow_ma:.2f}")
                self.cleanup_position(symbol)
                return

    # Helper function to clean up position tracking variables
    # Note: last_trade_dates is NOT cleared here to prevent same-day re-entry (any direction)
    def cleanup_position(self, symbol):
        if symbol in self.entry_prices:
            del self.entry_prices[symbol]
        if symbol in self.highest_prices:
            del self.highest_prices[symbol]
        if symbol in self.lowest_prices:
            del self.lowest_prices[symbol]
        if symbol in self.tradingDirection:
            del self.tradingDirection[symbol]
        # Keep last_trade_dates[symbol] to prevent re-entry on same trading day (Long or Short)


    # function used to get out of all positions. In this strategy, we trigger it using the scheduled time at a predetermined hour at the end of the trading day. 
    def LiquidateAll(self):
        for symbol in self.Portfolio.Keys:
          if self.Portfolio[symbol].Invested:
               self.Liquidate(symbol)
        self.entry_prices.clear()  # Clear the entry prices 
        self.highest_prices.clear()  # Clear the highest prices (Long positions)
        self.lowest_prices.clear()  # Clear the lowest prices (Short positions)   
        self.last_trade_dates.clear()  # Reset the last trade dates (both Long and Short)
        self.tradingDirection.clear()  # Clear the trading directions

class SelectionData():
    def __init__(self):
        self.entry_price = None
        self.slow = ExponentialMovingAverage(30)
        self.fast = ExponentialMovingAverage(10)
        # self.slow = ExponentialMovingAverage(200)
        # self.fast = ExponentialMovingAverage(50)

    def is_ready(self):
        return self.slow.IsReady and self.fast.IsReady

    def update(self, time, price):
        self.fast.Update(time, price)
        self.slow.Update(time, price)

