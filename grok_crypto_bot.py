"""
Grok Crypto Bot v1.0 - X/Twitter Sentiment + Technical Analysis for Crypto
24/7 trading on Binance Testnet
Author: Elsa Tsia
Python 3.11+
"""

import pandas as pd
import numpy as np
import talib
import asyncio
from datetime import datetime
import os
from typing import Dict, List
import json
from dotenv import load_dotenv
import csv
from openai import OpenAI
import ccxt
import time

load_dotenv()


class CryptoQuantSignals:
    """Technical analysis for crypto"""
    
    @staticmethod
    def calculate_technicals(df: pd.DataFrame) -> Dict:
        """Calculate technical indicators for crypto"""
        close = df['close'].values.astype(float)
        high = df['high'].values.astype(float)
        low = df['low'].values.astype(float)
        volume = df['volume'].values.astype(float)
        
        indicators = {
            # Price
            'current_price': float(close[-1]),
            'prev_close': float(close[-2]),
            'high_20d': float(np.max(close[-480:])),  # 20 days in hours
            'low_20d': float(np.min(close[-480:])),
            
            # Trend
            'sma_20': float(talib.SMA(close, timeperiod=20)[-1]),
            'sma_50': float(talib.SMA(close, timeperiod=50)[-1]),
            'sma_200': float(talib.SMA(close, timeperiod=200)[-1]) if len(close) >= 200 else float(close[-1]),
            
            # Momentum
            'rsi': float(talib.RSI(close, timeperiod=14)[-1]),
            'macd': float(talib.MACD(close)[0][-1]),
            'macd_signal': float(talib.MACD(close)[1][-1]),
            'macd_hist': float(talib.MACD(close)[2][-1]),
            
            # Volatility
            'bbands_upper': float(talib.BBANDS(close)[0][-1]),
            'bbands_middle': float(talib.BBANDS(close)[1][-1]),
            'bbands_lower': float(talib.BBANDS(close)[2][-1]),
            'atr': float(talib.ATR(high, low, close, timeperiod=14)[-1]),
            
            # Volume
            'volume_current': float(volume[-1]),
            'volume_sma': float(talib.SMA(volume, timeperiod=20)[-1]),
            
            # Strength
            'adx': float(talib.ADX(high, low, close, timeperiod=14)[-1]),
        }
        
        # Derived
        indicators['returns_1d'] = (close[-1] - close[-24]) / close[-24]  # 24h change
        indicators['returns_7d'] = (close[-1] - close[-168]) / close[-168] if len(close) > 168 else 0
        indicators['volume_ratio'] = volume[-1] / indicators['volume_sma']
        indicators['atr_pct'] = (indicators['atr'] / close[-1]) * 100
        
        return indicators
    
    @staticmethod
    def generate_signals(indicators: Dict) -> Dict:
        """Generate crypto trading signals (more aggressive for volatile markets)"""
        signals = {
            'trend_signal': 0,
            'momentum_signal': 0,
            'volatility_signal': 0,
            'volume_signal': 0,
            'total_score': 0
        }
        
        # TREND
        price = indicators['current_price']
        sma20, sma50, sma200 = indicators['sma_20'], indicators['sma_50'], indicators['sma_200']
        
        if sma20 > sma50 > sma200:
            signals['trend_signal'] = 2
        elif sma20 > sma50:
            signals['trend_signal'] = 1
        elif sma20 < sma50 < sma200:
            signals['trend_signal'] = -2
        elif sma20 < sma50:
            signals['trend_signal'] = -1
        
        if price > sma20:
            signals['trend_signal'] += 0.5
        if price > sma50:
            signals['trend_signal'] += 0.5
            
        # MOMENTUM (crypto more volatile, adjust thresholds)
        rsi = indicators['rsi']
        if rsi < 30:
            signals['momentum_signal'] = 2
        elif rsi < 40:
            signals['momentum_signal'] = 1
        elif rsi > 70:
            signals['momentum_signal'] = -2
        elif rsi > 60:
            signals['momentum_signal'] = -1
        
        # MACD
        if indicators['macd'] > indicators['macd_signal'] and indicators['macd_hist'] > 0:
            signals['momentum_signal'] += 1
        elif indicators['macd'] < indicators['macd_signal'] and indicators['macd_hist'] < 0:
            signals['momentum_signal'] -= 1
            
        # VOLATILITY
        bb_upper, bb_lower = indicators['bbands_upper'], indicators['bbands_lower']
        bb_position = (price - bb_lower) / (bb_upper - bb_lower) if bb_upper != bb_lower else 0.5
        
        if bb_position < 0.2:
            signals['volatility_signal'] = 1
        elif bb_position > 0.8:
            signals['volatility_signal'] = -1
            
        # VOLUME (crypto needs high volume confirmation)
        if indicators['volume_ratio'] > 1.5:
            signals['volume_signal'] = 1
        elif indicators['volume_ratio'] > 1.2:
            signals['volume_signal'] = 0.5
        elif indicators['volume_ratio'] < 0.8:
            signals['volume_signal'] = -0.5
            
        # TOTAL
        signals['total_score'] = (
            signals['trend_signal'] * 1.0 +
            signals['momentum_signal'] * 0.9 +
            signals['volatility_signal'] * 0.7 +
            signals['volume_signal'] * 0.8  # Volume more important in crypto
        )
        
        return signals


class GrokCryptoAnalyzer:
    """Grok with X sentiment for crypto"""
    
    def __init__(self, api_key: str = None):
        self.client = OpenAI(
            api_key=api_key or os.getenv('XAI_API_KEY'),
            base_url="https://api.x.ai/v1"
        )
        
    def format_technical_data(self, symbol: str, indicators: Dict, signals: Dict) -> str:
        """Format crypto technical data"""
        price = indicators['current_price']
        change_pct = indicators['returns_1d'] * 100
        change_7d = indicators['returns_7d'] * 100
        
        sma20, sma50 = indicators['sma_20'], indicators['sma_50']
        if sma20 > sma50:
            trend = "BULLISH"
        elif sma20 < sma50:
            trend = "BEARISH"
        else:
            trend = "NEUTRAL"
            
        summary = f"""
=== {symbol} CRYPTO ANALYSIS ===

PRICE: ${price:.2f} (24h: {change_pct:+.1f}%, 7d: {change_7d:+.1f}%)
TREND: {trend}

MOMENTUM:
- RSI: {indicators['rsi']:.1f} {"OVERSOLD" if indicators['rsi'] < 30 else "OVERBOUGHT" if indicators['rsi'] > 70 else "NEUTRAL"}
- MACD: {indicators['macd']:.3f} ({"BULLISH" if indicators['macd'] > indicators['macd_signal'] else "BEARISH"})

VOLUME: {indicators['volume_ratio']:.2f}x average

TECHNICAL SCORE: {signals['total_score']:+.1f}/5.0
"""
        return summary
    
    def analyze_crypto(self, symbol: str, indicators: Dict, signals: Dict) -> Dict:
        """Grok analysis for crypto with X sentiment"""
        
        tech_data = self.format_technical_data(symbol, indicators, signals)
        
        # Convert symbol format for X search (BTC/USDT -> $BTC)
        ticker = symbol.split('/')[0]
        
        prompt = f"""{tech_data}

You have real-time X (Twitter) access. Analyze ${ticker}:

1. Search X for ${ticker} tweets (last 2-4 hours)
2. Gauge crypto trader sentiment
3. Check for whale alerts, news, pumps/dumps
4. Note any major developments

For SWING TRADING (1-3 days in crypto):
- Target: 5-10% gains (crypto more volatile)
- Stop: 3-4%
- Risk/reward: 2:1 minimum

Return ONLY JSON:
{{
    "recommendation": "BUY|SELL|HOLD",
    "confidence": 70,
    "x_sentiment": "Bullish|Neutral|Bearish",
    "x_summary": "What crypto traders saying (1-2 sentences)",
    "key_factors": [
        "Factor 1",
        "Factor 2",
        "Factor 3"
    ],
    "catalyst": "Main driver",
    "stop_loss_pct": 3.5,
    "target_profit_pct": 8.0,
    "reasoning": "Why this trade (2-3 sentences)"
}}"""

        try:
            completion = self.client.chat.completions.create(
                model="grok-3",
                messages=[
                    {
                        "role": "system",
                        "content": "You are a crypto swing trader using X sentiment + technicals. You see real-time crypto X posts."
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
                "x_summary": "Error",
                "key_factors": ["Analysis failed"],
                "catalyst": "Error",
                "stop_loss_pct": 4.0,
                "target_profit_pct": 8.0,
                "reasoning": str(e)
            }


class GrokCryptoBot:
    """24/7 crypto trading bot"""
    
    def __init__(self, api_key: str = None, testnet: bool = True):
        self.testnet = testnet
        self.quant = CryptoQuantSignals()
        self.grok = GrokCryptoAnalyzer(api_key)
        self.trade_history = []
        
        # Signal logging mode - use Binance public API for data only
        self.exchange = ccxt.binance()  # No API keys needed for market data
        print("📊 SIGNAL LOGGING MODE (Using Binance public data)")
    
    def get_market_data(self, symbol: str, timeframe: str = '1h', limit: int = 500) -> pd.DataFrame:
        """Fetch crypto data from Binance public API"""
        try:
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['date'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('date', inplace=True)
            print(f"📊 Fetched {len(df)} candles from Binance")
            return df
        except Exception as e:
            print(f"❌ Data error: {e}")
            return pd.DataFrame()
    
    async def analyze_symbol(self, symbol: str) -> Dict:
        """Full crypto analysis"""
        print(f"\n{'='*60}")
        print(f"🔍 {symbol} - {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*60}")
        
        # Get data
        df = self.get_market_data(symbol)
        if df.empty or len(df) < 50:
            print(f"❌ Insufficient data")
            return None
        
        # Technical
        indicators = self.quant.calculate_technicals(df)
        signals = self.quant.generate_signals(indicators)
        
        print(f"\n📊 TECHNICAL:")
        print(f"   Price: ${indicators['current_price']:.4f}")
        print(f"   RSI: {indicators['rsi']:.1f}")
        print(f"   24h: {indicators['returns_1d']*100:+.1f}%")
        print(f"   Score: {signals['total_score']:+.1f}/5.0")
        
        # Grok
        print(f"\n🤖 GROK + X:")
        grok_analysis = self.grok.analyze_crypto(symbol, indicators, signals)
        
        print(f"   {grok_analysis['recommendation']} @ {grok_analysis['confidence']}%")
        print(f"   X: {grok_analysis['x_sentiment']}")
        print(f"   Catalyst: {grok_analysis['catalyst'][:60]}")
        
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
        """Combined decision for crypto"""
        
        rec_scores = {'BUY': 1, 'HOLD': 0, 'SELL': -1}
        grok_score = rec_scores.get(grok_analysis['recommendation'], 0)
        quant_score = np.clip(quant_signals['total_score'] / 5.0, -1, 1)
        
        sentiment_scores = {'Bullish': 0.3, 'Neutral': 0, 'Bearish': -0.3}
        sentiment_boost = sentiment_scores.get(grok_analysis['x_sentiment'], 0)
        
        grok_weight = 0.60
        quant_weight = 0.40
        
        combined_score = (grok_score * grok_weight) + (quant_score * quant_weight) + sentiment_boost
        confidence = grok_analysis['confidence'] / 100.0
        
        # Crypto thresholds (slightly more aggressive)
        if combined_score > 0.35 and confidence > 0.65:
            action = "BUY"
        elif combined_score < -0.35 and confidence > 0.65:
            action = "SELL"
        else:
            action = "HOLD"
        
        decision = {
            'action': action,
            'combined_score': combined_score,
            'confidence': confidence,
            'should_execute': (action != "HOLD" and confidence > 0.70),
            'entry_price': indicators['current_price'],
            'stop_loss': indicators['current_price'] * (1 - grok_analysis['stop_loss_pct']/100),
            'target_price': indicators['current_price'] * (1 + grok_analysis['target_profit_pct']/100),
            'risk_reward': grok_analysis['target_profit_pct'] / grok_analysis['stop_loss_pct']
        }
        
        print(f"\n🎯 DECISION: {action}")
        print(f"   Score: {combined_score:+.2f} | Conf: {confidence:.0%}")
        print(f"   Target: ${decision['target_price']:.4f} (+{grok_analysis['target_profit_pct']:.1f}%)")
        print(f"   Stop: ${decision['stop_loss']:.4f} (-{grok_analysis['stop_loss_pct']:.1f}%)")
        print(f"   Execute: {'YES ✅' if decision['should_execute'] else 'NO ⛔'}")
        
        return decision
    
    async def execute_trade(self, symbol: str, action: str, decision: Dict, grok_analysis: Dict):
        """Log signal only (no execution)"""
        
        # Calculate what would be traded
        position_value = 1000  # Hypothetical position size
        amount = position_value / decision['entry_price']
        
        print(f"\n📝 SIGNAL LOGGED (No execution):")
        print(f"   {action} {amount:.4f} {symbol} @ ${decision['entry_price']:.4f}")
        print(f"   Catalyst: {grok_analysis['catalyst'][:60]}")
        
        # Log signal
        trade_record = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'symbol': symbol,
            'action': action,
            'amount': amount,
            'entry_price': decision['entry_price'],
            'target_price': decision['target_price'],
            'stop_loss': decision['stop_loss'],
            'confidence': decision['confidence'],
            'combined_score': decision['combined_score'],
            'x_sentiment': grok_analysis['x_sentiment'],
            'catalyst': grok_analysis['catalyst'],
            'risk_reward': decision['risk_reward'],
            'status': 'SIGNAL_ONLY'
        }
        
        self.trade_history.append(trade_record)
        self._log_to_csv(trade_record)
        
        print(f"✅ Signal saved to grok_crypto_log.csv")
    
    def _log_to_csv(self, trade: Dict):
        """Log to CSV"""
        filename = 'grok_crypto_log.csv'
        file_exists = os.path.exists(filename)
        
        with open(filename, 'a', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=trade.keys())
            if not file_exists:
                writer.writeheader()
            writer.writerow(trade)
    
    async def run_strategy(self, symbols: List[str], interval_minutes: int = 15):
        """24/7 crypto trading loop"""
        
        print(f"\n🚀 GROK CRYPTO BOT")
        print(f"   Pairs: {', '.join(symbols)}")
        print(f"   Interval: {interval_minutes} min")
        print(f"   Mode: SIGNAL LOGGING ONLY")
        print(f"   Output: grok_crypto_log.csv")
        print(f"   24/7 Analysis Active 🌍\n")
        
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
                        
                        await asyncio.sleep(2)
                        
                    except Exception as e:
                        print(f"❌ Error: {e}")
                        continue
                
                print(f"\n⏸️  Next scan in {interval_minutes} min")
                await asyncio.sleep(interval_minutes * 60)
                
        except KeyboardInterrupt:
            print(f"\n\n🛑 Stopped")
            print(f"📊 Trades: {len(self.trade_history)}")


async def main():
    """Run crypto bot"""
    
    # Top crypto pairs
    SYMBOLS = ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'DOGE/USDT']
    
    api_key = os.getenv('XAI_API_KEY')
    if not api_key:
        print("❌ XAI_API_KEY not found")
        return
    
    print(f"✅ Grok API Key loaded")
    
    bot = GrokCryptoBot(api_key=api_key, testnet=True)
    await bot.run_strategy(SYMBOLS, interval_minutes=15)


if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║           GROK CRYPTO BOT v1.0                              ║
║        24/7 Crypto Trading on Binance                        ║
║                                                              ║
║  • X/Twitter crypto sentiment                               ║
║  • Technical analysis                                        ║
║  • Binance Testnet for safe testing                         ║
║  • Never sleeps! 🌍                                          ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n👋 Crypto bot offline")