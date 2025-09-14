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

        # Define the manual universe
        # 3 stocks in the symbol array
        symbols = ["XM", "STX", "LUV"]     
        # symbols = ["IBM", "AAPL", "GOOGL"]
        self.symbols = [self.AddEquity(symbol,self.UniverseSettings.Resolution).Symbol for symbol in symbols]
        self.averages = {symbol: SelectionData() for symbol in self.symbols}
        self.AddUniverse(self.CoarseSelectionFunction) 

        self.entry_prices = {}  # Dictionary for highest prices
        self.highest_prices = {}  # Dictionary for highest prices
        self.last_trade_dates = {}  # Dictionary for last trade dates
        self.tradingDirection = {}  # Dictionary for trading direction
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
        for symbol in self.symbols:
            if data.ContainsKey(symbol) and data[symbol] is not None:
                current_price = data[symbol].Close
                self.averages[symbol].update(self.Time, current_price)

                # EXIT LOGIC
                # Update highest price if the stock is already invested
                # always check for the highest high, because we are using a trailing profit target exit. 
                if self.Portfolio[symbol].Invested:

                    # assign the current price into highest price, if conditions are such that current price is higher than previously stored highest price. 
                    if symbol not in self.highest_prices or current_price > self.highest_prices[symbol]:
                        self.highest_prices[symbol] = current_price

                    # Check exit logic conditions
                    self.check_exit_logic(symbol, current_price)
               
                # ENTRY CODE
                # Check for buy conditions
                
                # The line last_trade_date = self.last_trade_dates.get(symbol, None) retrieves the value associated with the key symbol from the dictionary self.last_trade_dates. If the key does not exist in the dictionary, the default value None is returned.
                # In this case, self.last_trade_dates is a dictionary that stores the last trade date for each symbol. The get() method is used to retrieve the value associated with the key symbol. If the key does not exist in the dictionary, the default value None is returned.
                # The value of last_trade_date is then used to check if the current date is different from the last trade date. This is used to prevent the algorithm from entering the same position multiple times on the same day.
                last_trade_date = self.last_trade_dates.get(symbol, None)  

                # if we have not entered before, MA is reeady, and fast MA above slow MA                
                if not self.Portfolio[symbol].Invested and self.averages[symbol].is_ready() and self.averages[symbol].fast > self.averages[symbol].slow:
                  
                    # if last trade date is not 23 Jan 2023, and if timing window is from 10am to 12pm, and 
                    if last_trade_date != self.Time.date() and time(10, 0) <= self.Time.time() <= time(12, 0):  # to debug:  and (data[symbol].Open > data[symbol].Close.GetValue(1)):
                        self.SetHoldings(symbol, 1/len(self.symbols))
                        self.entry_prices[symbol] = current_price
                        self.last_trade_dates[symbol] = self.Time.date()  # Record the trade date, which is used as a switch to block additional trades
                        self.tradingDirection[symbol] = 'Long'  # Update trading direction only when entering position
                        fast_ma = self.averages[symbol].fast.Current.Value
                        slow_ma = self.averages[symbol].slow.Current.Value
                        self.Debug(f"ENTRY: Symbol: {symbol}, Fast MA: {fast_ma:.2f}, Slow MA: {slow_ma:.2f}, Trading Direction: {self.tradingDirection[symbol]}")

    # New exit logic function that combines all exit conditions
    def check_exit_logic(self, symbol, current_price):
        """
        Comprehensive exit logic that checks multiple exit conditions:
        1. MA crossover exit (Fast MA crosses below Slow MA)
        2. Trailing stop loss
        3. Hard stop loss
        4. Time-based exit
        """
        if symbol not in self.entry_prices:
            return
            
        entry_price = self.entry_prices[symbol]
        
        # Exit Condition 1: Trailing Stop Loss (always applies)
        if symbol in self.highest_prices:
            highest_price = self.highest_prices[symbol]
            trailing_stop_price = highest_price * (1 - self.long_trailing_stop_percentage)
            min_profit_threshold = entry_price * (1 + self.long_min_profit_percentage)
            
            if current_price <= trailing_stop_price and current_price > min_profit_threshold:
                self.Liquidate(symbol)
                self.Debug(f"EXIT (Trailing Stop): {symbol} - Price: {current_price:.2f}, Trailing Stop: {trailing_stop_price:.2f}")
                self.cleanup_position(symbol)
                return
        
        # Exit Condition 2: Hard Stop Loss (always applies)
        long_stop_loss_threshold = entry_price * (1 - self.long_stop_loss_percentage)
        if current_price <= long_stop_loss_threshold:
            self.Liquidate(symbol)
            self.Debug(f"EXIT (Stop Loss): {symbol} - Price: {current_price:.2f}, Stop: {long_stop_loss_threshold:.2f}")
            self.cleanup_position(symbol)
            return

        # Exit Condition 3: MA Crossover Check (only for Long positions between 3:30 PM - 3:58 PM)
        if (symbol in self.tradingDirection and self.tradingDirection[symbol] == 'Long' and 
            time(15, 30) <= self.Time.time() <= time(15, 58) and
            self.averages[symbol].is_ready()):
            
            fast_ma = self.averages[symbol].fast.Current.Value
            slow_ma = self.averages[symbol].slow.Current.Value
            
            # Situation 1: If Fast MA > Slow MA, enter HOLDING state until 3:58 PM
            if self.averages[symbol].fast > self.averages[symbol].slow:
                self.Debug(f"HOLDING (MA Check 3:30-3:58): {symbol} - Fast MA: {fast_ma:.2f} > Slow MA: {slow_ma:.2f} - Continue until 3:58 PM")
                # Continue holding - do not exit here, wait for Exit Condition 4
                
            # Situation 2: If Slow MA > Fast MA, exit immediately
            elif self.averages[symbol].slow > self.averages[symbol].fast:
                self.Liquidate(symbol)
                self.Debug(f"EXIT (MA Crossover 3:30-3:58): {symbol} - Slow MA: {slow_ma:.2f} > Fast MA: {fast_ma:.2f} - Exit immediately")
                self.cleanup_position(symbol)
                return
        
        # Exit Condition 4: End-of-Day handled by scheduled LiquidateAll() at 3:58 PM
        # No manual time check needed here to avoid duplicate liquidation

    # Helper function to clean up position tracking variables
    # Note: last_trade_dates is NOT cleared here to prevent same-day re-entry
    def cleanup_position(self, symbol):
        if symbol in self.entry_prices:
            del self.entry_prices[symbol]
        if symbol in self.highest_prices:
            del self.highest_prices[symbol]
        if symbol in self.tradingDirection:
            del self.tradingDirection[symbol]
        # Keep last_trade_dates[symbol] to prevent re-entry on same trading day


    # function used to get out of all positions. In this strategy, we trigger it using the scheduled time at a predetermined hour at the end of the trading day. 
    def LiquidateAll(self):
        for symbol in self.Portfolio.Keys:
          if self.Portfolio[symbol].Invested:
               self.Liquidate(symbol)
        self.entry_prices.clear()  # Clear the entry prices 
        self.highest_prices.clear()  # Clear the highest prices   
        self.last_trade_dates.clear()  # Reset the last trade dates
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

