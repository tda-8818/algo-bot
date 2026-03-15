"""
Grok Trading Bot v1.0 - X/Twitter Sentiment + Technical Analysis
Real-time social sentiment meets quantitative signals
Author: Elsa Tsia
Python 3.11+
"""

import pandas as pd
import numpy as np
from ib_insync import IB, Stock, MarketOrder
import talib
import asyncio
from datetime import datetime
import os
from typing import Dict, List
import json
from dotenv import load_dotenv
import csv
from openai import OpenAI  # Grok uses OpenAI-compatible API
import yfinance as yf

load_dotenv()


class QuantSignals:
    """Technical analysis signals"""
    
    @staticmethod
    def calculate_technicals(df: pd.DataFrame) -> Dict:
        """Calculate key technical indicators"""
        close = df['close'].values.astype(float)
        high = df['high'].values.astype(float)
        low = df['low'].values.astype(float)
        volume = df['volume'].values.astype(float)
        
        indicators = {
            # Price
            'current_price': close[-1],
            'prev_close': close[-2],
            'high_20d': np.max(close[-20:]),
            'low_20d': np.min(close[-20:]),
            
            # Trend
            'sma_20': talib.SMA(close, timeperiod=20)[-1],
            'sma_50': talib.SMA(close, timeperiod=50)[-1],
            'sma_200': talib.SMA(close, timeperiod=200)[-1] if len(close) >= 200 else close[-1],
            
            # Momentum
            'rsi': talib.RSI(close, timeperiod=14)[-1],
            'macd': talib.MACD(close)[0][-1],
            'macd_signal': talib.MACD(close)[1][-1],
            'macd_hist': talib.MACD(close)[2][-1],
            
            # Volatility
            'bbands_upper': talib.BBANDS(close)[0][-1],
            'bbands_middle': talib.BBANDS(close)[1][-1],
            'bbands_lower': talib.BBANDS(close)[2][-1],
            'atr': talib.ATR(high, low, close, timeperiod=14)[-1],
            
            # Volume
            'volume_current': volume[-1],
            'volume_sma': talib.SMA(volume, timeperiod=20)[-1],
            
            # Strength
            'adx': talib.ADX(high, low, close, timeperiod=14)[-1],
        }
        
        # Derived metrics
        indicators['returns_1d'] = (close[-1] - close[-2]) / close[-2]
        indicators['returns_5d'] = (close[-1] - close[-6]) / close[-6] if len(close) > 6 else 0
        indicators['volume_ratio'] = volume[-1] / indicators['volume_sma']
        indicators['atr_pct'] = (indicators['atr'] / close[-1]) * 100
        
        return indicators
    
    @staticmethod
    def generate_signals(indicators: Dict) -> Dict:
        """Generate swing trading signals"""
        signals = {
            'trend_signal': 0,
            'momentum_signal': 0,
            'volatility_signal': 0,
            'volume_signal': 0,
            'total_score': 0
        }
        
        # TREND (multi-timeframe)
        price = indicators['current_price']
        sma20, sma50, sma200 = indicators['sma_20'], indicators['sma_50'], indicators['sma_200']
        
        if sma20 > sma50 > sma200:
            signals['trend_signal'] = 2  # Strong uptrend
        elif sma20 > sma50:
            signals['trend_signal'] = 1  # Uptrend
        elif sma20 < sma50 < sma200:
            signals['trend_signal'] = -2  # Strong downtrend
        elif sma20 < sma50:
            signals['trend_signal'] = -1  # Downtrend
        
        # Price above SMAs adds conviction
        if price > sma20:
            signals['trend_signal'] += 0.5
        if price > sma50:
            signals['trend_signal'] += 0.5
            
        # MOMENTUM
        rsi = indicators['rsi']
        if rsi < 35:
            signals['momentum_signal'] = 2  # Oversold
        elif rsi < 45:
            signals['momentum_signal'] = 1
        elif rsi > 65:
            signals['momentum_signal'] = -2  # Overbought
        elif rsi > 55:
            signals['momentum_signal'] = -1
        
        # MACD confirmation
        if indicators['macd'] > indicators['macd_signal'] and indicators['macd_hist'] > 0:
            signals['momentum_signal'] += 1
        elif indicators['macd'] < indicators['macd_signal'] and indicators['macd_hist'] < 0:
            signals['momentum_signal'] -= 1
            
        # VOLATILITY (Bollinger Bands)
        bb_upper, bb_lower = indicators['bbands_upper'], indicators['bbands_lower']
        bb_position = (price - bb_lower) / (bb_upper - bb_lower) if bb_upper != bb_lower else 0.5
        
        if bb_position < 0.25:
            signals['volatility_signal'] = 1  # Buy zone
        elif bb_position > 0.75:
            signals['volatility_signal'] = -1  # Sell zone
            
        # VOLUME
        if indicators['volume_ratio'] > 1.3:
            signals['volume_signal'] = 1  # High volume
        elif indicators['volume_ratio'] > 1.1:
            signals['volume_signal'] = 0.5
        elif indicators['volume_ratio'] < 0.8:
            signals['volume_signal'] = -0.5
            
        # TOTAL SCORE
        signals['total_score'] = (
            signals['trend_signal'] * 1.0 +
            signals['momentum_signal'] * 0.9 +
            signals['volatility_signal'] * 0.7 +
            signals['volume_signal'] * 0.6
        )
        
        return signals


class GrokAnalyzer:
    """Grok AI with X/Twitter sentiment analysis"""
    
    def __init__(self, api_key: str = None):
        self.client = OpenAI(
            api_key=api_key or os.getenv('XAI_API_KEY'),
            base_url="https://api.x.ai/v1"
        )
        
    def format_technical_data(self, symbol: str, indicators: Dict, signals: Dict) -> str:
        """Format technical data for Grok"""
        price = indicators['current_price']
        change_pct = indicators['returns_1d'] * 100
        
        # Trend status
        sma20, sma50, sma200 = indicators['sma_20'], indicators['sma_50'], indicators['sma_200']
        if sma20 > sma50 > sma200:
            trend = "STRONG BULLISH"
        elif sma20 > sma50:
            trend = "BULLISH"
        elif sma20 < sma50 < sma200:
            trend = "STRONG BEARISH"
        elif sma20 < sma50:
            trend = "BEARISH"
        else:
            trend = "NEUTRAL"
            
        summary = f"""
=== {symbol} TECHNICAL SNAPSHOT ===

PRICE: ${price:.2f} ({change_pct:+.2f}% today)
TREND: {trend}
- Price vs SMA20: {"ABOVE ✓" if price > sma20 else "BELOW ✗"}
- Price vs SMA50: {"ABOVE ✓" if price > sma50 else "BELOW ✗"}

MOMENTUM:
- RSI: {indicators['rsi']:.1f} {"OVERSOLD" if indicators['rsi'] < 35 else "OVERBOUGHT" if indicators['rsi'] > 65 else "NEUTRAL"}
- MACD: {indicators['macd']:.3f} ({"BULLISH" if indicators['macd'] > indicators['macd_signal'] else "BEARISH"})

VOLUME: {indicators['volume_ratio']:.2f}x average

TECHNICAL SCORE: {signals['total_score']:+.1f}/5.0
"""
        return summary
    
    def analyze_with_grok(self, symbol: str, indicators: Dict, signals: Dict) -> Dict:
        """Get Grok's analysis with X/Twitter sentiment"""
        
        tech_data = self.format_technical_data(symbol, indicators, signals)
        
        prompt = f"""{tech_data}

You have access to real-time X (Twitter) data. Your job:

1. Search X for recent tweets about ${symbol} (last 2-4 hours)
2. Analyze trader sentiment (bullish/bearish/neutral)
3. Check for breaking news, earnings, or catalysts
4. Combine with technical data above

For SWING TRADING (3-7 days):
- Target: 4-8% gains
- Stop loss: 2-3%
- Risk/reward: 2:1 minimum

Return ONLY this JSON:
{{
    "recommendation": "BUY|SELL|HOLD",
    "confidence": 70,
    "x_sentiment": "Bullish|Neutral|Bearish",
    "x_summary": "What traders are saying on X (1-2 sentences)",
    "key_factors": [
        "Factor 1 (mention if from X or technical)",
        "Factor 2",
        "Factor 3"
    ],
    "catalyst": "Main catalyst driving the trade",
    "stop_loss_pct": 2.5,
    "target_profit_pct": 6.0,
    "reasoning": "Why this is a good swing trade (2-3 sentences)"
}}

Be decisive. Swing traders want ACTION."""

        try:
            completion = self.client.chat.completions.create(
                model="grok-2-latest",  # Use latest Grok
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert swing trader analyzing stocks using X/Twitter sentiment + technical analysis. You have real-time access to X."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3,
                max_tokens=1500
            )
            
            response_text = completion.choices[0].message.content
            
            # Extract JSON
            if '```json' in response_text:
                json_str = response_text.split('```json')[1].split('```')[0].strip()
            elif '```' in response_text:
                json_str = response_text.split('```')[1].split('```')[0].strip()
            else:
                json_str = response_text.strip()
                
            analysis = json.loads(json_str)
            return analysis
            
        except Exception as e:
            print(f"❌ Grok Error: {e}")
            return {
                "recommendation": "HOLD",
                "confidence": 0,
                "x_sentiment": "Unknown",
                "x_summary": "Error fetching X data",
                "key_factors": ["Analysis failed"],
                "catalyst": "System error",
                "stop_loss_pct": 3.0,
                "target_profit_pct": 6.0,
                "reasoning": str(e)
            }


class GrokTradingBot:
    """Main bot combining Grok + Technical signals"""
    
    def __init__(self, api_key: str = None, paper_trading: bool = True):
        self.ib = IB()
        self.quant = QuantSignals()
        self.grok = GrokAnalyzer(api_key)
        self.paper_trading = paper_trading
        self.trade_history = []
        
    async def connect_broker(self, host: str = '127.0.0.1', port: int = 7497, client_id: int = 1):
        """Connect to IBKR"""
        try:
            await self.ib.connectAsync(host, port, clientId=client_id)
            if self.ib.isConnected():
                print(f"✅ Connected to IBKR (PAPER)")
                return True
            return False
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    async def get_market_data(self, symbol: str, days: int = 60) -> pd.DataFrame:
        """Fetch market data from Yahoo Finance"""
        try:
            # Download data from yfinance
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=f'{days}d', interval='1h')
            
            if df.empty:
                print(f"❌ No data returned for {symbol}")
                return pd.DataFrame()
            
            # Rename columns to match expected format
            df = df.rename(columns={
                'Open': 'open',
                'High': 'high',
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })
            
            # Keep only needed columns
            df = df[['open', 'high', 'low', 'close', 'volume']]
            
            # Reset index to have date as column
            df = df.reset_index()
            df = df.rename(columns={'Datetime': 'date', 'Date': 'date'})
            df.set_index('date', inplace=True)
            
            print(f"📊 Fetched {len(df)} bars from Yahoo Finance")
            return df
            
        except Exception as e:
            print(f"❌ Data error: {e}")
            return pd.DataFrame()
    
    async def analyze_symbol(self, symbol: str) -> Dict:
        """Full analysis pipeline"""
        print(f"\n{'='*60}")
        print(f"🔍 {symbol} - {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*60}")
        
        # Get data
        df = await self.get_market_data(symbol)
        if df.empty or len(df) < 50:
            print(f"❌ Insufficient data")
            return None
        
        # Technical analysis
        indicators = self.quant.calculate_technicals(df)
        signals = self.quant.generate_signals(indicators)
        
        print(f"\n📊 TECHNICAL:")
        print(f"   Price: ${indicators['current_price']:.2f}")
        print(f"   RSI: {indicators['rsi']:.1f}")
        print(f"   Trend: {signals['trend_signal']:+.1f}")
        print(f"   Score: {signals['total_score']:+.1f}/5.0")
        
        # Grok analysis with X sentiment
        print(f"\n🤖 GROK + X SENTIMENT:")
        grok_analysis = self.grok.analyze_with_grok(symbol, indicators, signals)
        
        print(f"   Recommendation: {grok_analysis['recommendation']}")
        print(f"   Confidence: {grok_analysis['confidence']}%")
        print(f"   X Sentiment: {grok_analysis['x_sentiment']}")
        print(f"   X Says: {grok_analysis['x_summary'][:80]}...")
        print(f"   Catalyst: {grok_analysis['catalyst']}")
        
        # Combined decision
        result = {
            'symbol': symbol,
            'timestamp': datetime.now(),
            'indicators': indicators,
            'signals': signals,
            'grok_analysis': grok_analysis,
            'final_decision': self._make_decision(signals, grok_analysis, indicators)
        }
        
        return result
    
    def _make_decision(self, quant_signals: Dict, grok_analysis: Dict, indicators: Dict) -> Dict:
        """Combine Grok + Technical for final decision"""
        
        # Convert to scores
        rec_scores = {'BUY': 1, 'HOLD': 0, 'SELL': -1}
        grok_score = rec_scores.get(grok_analysis['recommendation'], 0)
        quant_score = np.clip(quant_signals['total_score'] / 5.0, -1, 1)
        
        # Sentiment boost
        sentiment_scores = {'Bullish': 0.3, 'Neutral': 0, 'Bearish': -0.3}
        sentiment_boost = sentiment_scores.get(grok_analysis['x_sentiment'], 0)
        
        # Grok gets MORE weight (60%) because it has X sentiment edge
        grok_weight = 0.60
        quant_weight = 0.40
        
        combined_score = (grok_score * grok_weight) + (quant_score * quant_weight) + sentiment_boost
        confidence = grok_analysis['confidence'] / 100.0
        
        # Decision (lowered thresholds)
        if combined_score > 0.3 and confidence > 0.60:
            action = "BUY"
        elif combined_score < -0.3 and confidence > 0.60:
            action = "SELL"
        else:
            action = "HOLD"
        
        decision = {
            'action': action,
            'combined_score': combined_score,
            'confidence': confidence,
            'grok_weight': grok_weight,
            'quant_weight': quant_weight,
            'sentiment_boost': sentiment_boost,
            'should_execute': (action != "HOLD" and confidence > 0.65),
            'entry_price': indicators['current_price'],
            'stop_loss': indicators['current_price'] * (1 - grok_analysis['stop_loss_pct']/100),
            'target_price': indicators['current_price'] * (1 + grok_analysis['target_profit_pct']/100),
            'risk_reward': grok_analysis['target_profit_pct'] / grok_analysis['stop_loss_pct']
        }
        
        print(f"\n🎯 DECISION:")
        print(f"   {action} @ ${decision['entry_price']:.2f}")
        print(f"   Confidence: {confidence:.0%}")
        print(f"   Score: {combined_score:+.2f} (Grok {grok_weight:.0%} + Tech {quant_weight:.0%} + Sentiment {sentiment_boost:+.1f})")
        print(f"   Target: ${decision['target_price']:.2f} (+{grok_analysis['target_profit_pct']:.1f}%)")
        print(f"   Stop: ${decision['stop_loss']:.2f} (-{grok_analysis['stop_loss_pct']:.1f}%)")
        print(f"   R:R: 1:{decision['risk_reward']:.1f}")
        print(f"   Execute: {'YES ✅' if decision['should_execute'] else 'NO ⛔'}")
        
        return decision
    
    async def execute_trade(self, symbol: str, action: str, decision: Dict, grok_analysis: Dict):
        """Execute actual paper trade in IBKR"""
        
        # Calculate shares based on position size ($10,000 per trade)
        position_value = 10000
        shares = int(position_value / decision['entry_price'])
        
        print(f"\n📝 EXECUTING PAPER TRADE:")
        print(f"   {action} {shares} shares of {symbol} @ ${decision['entry_price']:.2f}")
        print(f"   Catalyst: {grok_analysis['catalyst'][:60]}")
        
        try:
            # Create stock contract
            stock = Stock(symbol, 'SMART', 'USD')
            
            # Create market order
            order = MarketOrder(action, shares)
            order.tif = 'GTC'
            
            # Place order
            trade = self.ib.placeOrder(stock, order)
            
            print(f"✅ Order placed successfully!")
            print(f"   Order ID: {trade.order.orderId}")
            
            # Wait for fill (up to 10 seconds)
            await asyncio.sleep(2)
            
            # Log trade
            trade_record = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'symbol': symbol,
                'action': action,
                'shares': shares,
                'entry_price': decision['entry_price'],
                'target_price': decision['target_price'],
                'stop_loss': decision['stop_loss'],
                'confidence': decision['confidence'],
                'combined_score': decision['combined_score'],
                'x_sentiment': grok_analysis['x_sentiment'],
                'catalyst': grok_analysis['catalyst'],
                'risk_reward': decision['risk_reward'],
                'order_id': trade.order.orderId
            }
            
            self.trade_history.append(trade_record)
            self._log_to_csv(trade_record)
            
        except Exception as e:
            print(f"❌ Trade execution failed: {e}")
            print(f"   This might be normal if market is closed")
            
            # Still log the signal attempt
            trade_record = {
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'symbol': symbol,
                'action': action,
                'shares': shares,
                'entry_price': decision['entry_price'],
                'target_price': decision['target_price'],
                'stop_loss': decision['stop_loss'],
                'confidence': decision['confidence'],
                'combined_score': decision['combined_score'],
                'x_sentiment': grok_analysis['x_sentiment'],
                'catalyst': grok_analysis['catalyst'],
                'risk_reward': decision['risk_reward'],
                'order_id': 'FAILED',
                'error': str(e)
            }
            
            self.trade_history.append(trade_record)
            self._log_to_csv(trade_record)
        
    def _log_to_csv(self, trade: Dict):
        """Log to CSV"""
        filename = 'grok_trading_log.csv'
        file_exists = os.path.exists(filename)
        
        with open(filename, 'a', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=trade.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(trade)
    
    async def run_strategy(self, symbols: List[str], interval_minutes: int = 30):
        """Main bot loop"""
        
        if not await self.connect_broker():
            return
        
        print(f"\n🚀 GROK TRADING BOT")
        print(f"   Universe: {', '.join(symbols)}")
        print(f"   Edge: X/Twitter sentiment + Technical")
        print(f"   Interval: {interval_minutes} min")
        print(f"   Log: grok_trading_log.csv\n")
        
        iteration = 0
        
        try:
            while True:
                iteration += 1
                print(f"\n{'#'*60}")
                print(f"SCAN #{iteration} - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"{'#'*60}")
                
                for symbol in symbols:
                    try:
                        analysis = await self.analyze_symbol(symbol)
                        
                        if analysis and analysis['final_decision']['should_execute']:
                            action = analysis['final_decision']['action']
                            await self.execute_trade(
                                symbol, 
                                action, 
                                analysis['final_decision'],
                                analysis['grok_analysis']
                            )
                        
                        await asyncio.sleep(3)
                        
                    except Exception as e:
                        print(f"❌ Error: {e}")
                        continue
                
                print(f"\n⏸️  Next scan in {interval_minutes} min")
                await asyncio.sleep(interval_minutes * 60)
                
        except KeyboardInterrupt:
            print(f"\n\n🛑 Stopped")
            print(f"📊 Signals: {len(self.trade_history)}")
        finally:
            self.ib.disconnect()


async def main():
    """Run Grok bot"""
    
    # Tech stocks (narrow focus)
    SYMBOLS = ['SPY', 'QQQ', 'NVDA', 'AAPL', 'TSLA']
    
    api_key = os.getenv('XAI_API_KEY')
    if not api_key:
        print("❌ XAI_API_KEY not found in .env")
        print("Get yours at: https://console.x.ai")
        return
    
    print(f"✅ Grok API Key loaded")
    
    bot = GrokTradingBot(api_key=api_key, paper_trading=True)
    await bot.run_strategy(SYMBOLS, interval_minutes=30)


if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║              GROK TRADING BOT v1.0                          ║
║        X/Twitter Sentiment + Technical Analysis             ║
║                                                              ║
║  • Real-time trader sentiment from X                        ║
║  • Breaking news & catalysts                                ║
║  • Technical confirmation                                   ║
║  • Optimized for 3-7 day swing trades                       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Shutdown complete")