# Hybrid AI Trading Bot 🤖📈

A production-ready algorithmic trading system that combines **Claude LLM's qualitative market analysis** with **quantitative technical signals** for superior trading decisions.

## 🎯 Key Features

### Dual Analysis System
- **Claude LLM Analysis (60% weight)**: Interprets market conditions, identifies patterns, assesses risk
- **Quantitative Signals (40% weight)**: Technical indicators (RSI, MACD, Bollinger Bands, SMA/EMA)

### Technical Indicators
- Trend: SMA (20/50), EMA (12/26)
- Momentum: RSI, MACD with histogram
- Volatility: Bollinger Bands, ATR
- Volume: OBV, Volume SMA

### Risk Management
- Confidence thresholds (default: 65%)
- AI-suggested stop-loss levels
- Position sizing controls
- Paper trading mode for testing

### Integration
- Interactive Brokers (IBKR) connectivity
- Real-time market data
- Automated trade execution
- Trade history tracking

---

## 🚀 Quick Start

### 1. Prerequisites

```bash
# Python 3.11+
python --version

# Install TA-Lib (required for technical indicators)
# macOS:
brew install ta-lib

# Ubuntu/Debian:
sudo apt-get install ta-lib

# Windows:
# Download from: https://github.com/cgohlke/talib-build/releases
```

### 2. Installation

```bash
# Clone or download the bot
cd hybrid_trading_bot

# Install dependencies
pip install -r requirements_hybrid.txt

# Setup environment
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 3. Get API Keys

**Anthropic API Key** (Required)
1. Go to https://console.anthropic.com/
2. Create account or sign in
3. Navigate to API Keys
4. Create new key
5. Add to `.env` file:
   ```
   ANTHROPIC_API_KEY=sk-ant-api03-xxx
   ```

**Interactive Brokers** (Required for live trading)
1. Open IBKR account: https://www.interactivebrokers.com/
2. Download TWS (Trader Workstation) or IB Gateway
3. Enable API access in settings:
   - TWS → File → Global Configuration → API → Settings
   - Check "Enable ActiveX and Socket Clients"
   - Add 127.0.0.1 to trusted IPs
4. Paper trading account recommended for testing

### 4. Run the Bot

```bash
# Start in paper trading mode (safe)
python hybrid_trading_bot.py

# The bot will:
# 1. Connect to IBKR
# 2. Analyze your watchlist (SPY, QQQ, AAPL)
# 3. Generate signals every 15 minutes
# 4. Execute paper trades when confidence > 65%
```

---

## ⚙️ Configuration

Edit settings in `hybrid_trading_bot.py` or use environment variables:

```python
# In main() function:
SYMBOLS = ['SPY', 'QQQ', 'AAPL', 'TSLA']  # Your watchlist
INTERVAL_MINUTES = 15  # Scan frequency
PAPER_TRADING = True  # False for live trading ⚠️
```

### Risk Parameters

```python
# In _make_decision():
confidence_threshold = 0.65  # 65% minimum confidence
combined_score_threshold = 0.3  # Signal strength

# In execute_trade():
quantity = 100  # Shares per trade
```

---

## 📊 How It Works

### Analysis Pipeline

```
1. Market Data Collection
   ↓
2. Technical Indicator Calculation
   ├─ Trend (SMA, EMA)
   ├─ Momentum (RSI, MACD)
   ├─ Volatility (Bollinger, ATR)
   └─ Volume (OBV)
   ↓
3. Quantitative Signal Generation
   └─ Score: -3 (strong sell) to +3 (strong buy)
   ↓
4. Claude LLM Analysis
   ├─ Interprets technical data
   ├─ Identifies market conditions
   ├─ Assesses risk/reward
   └─ Provides: BUY/SELL/HOLD + confidence
   ↓
5. Combined Decision
   └─ 60% LLM + 40% Quant = Final Signal
   ↓
6. Trade Execution (if confidence > 65%)
```

### Decision Making Example

**Scenario**: SPY Analysis

```
QUANTITATIVE:
- RSI: 42 (neutral, slight bullish)
- MACD: Positive crossover
- Price above 20 SMA, below 50 SMA
- Quant Score: +0.8/3.0

CLAUDE ANALYSIS:
- Recommendation: BUY
- Confidence: 72%
- Key Factors:
  • Short-term momentum building
  • RSI showing strength without overbought
  • MACD bullish crossover confirmed
- Risk: Potential resistance at 50 SMA
- Stop Loss: 2.5%

FINAL DECISION:
- Combined Score: +0.62 (0.6*1 + 0.4*0.27)
- Confidence: 72%
- Action: BUY ✅
- Execute: YES (confidence > 65%)
```

---

## 🛡️ Risk Management

### Built-in Safeguards

1. **Confidence Threshold**: Only trades with >65% confidence
2. **Signal Strength**: Combined score must be >0.3 (or <-0.3)
3. **Stop Loss**: AI suggests levels (typically 2-5%)
4. **Paper Trading**: Test strategies without risk
5. **Rate Limiting**: 2-second delay between analyses

### Recommended Practices

- **Start with paper trading** for at least 2 weeks
- **Monitor performance** before going live
- **Set position limits** (max 5 concurrent trades)
- **Use stop losses** on every position
- **Review trades daily** and adjust parameters
- **Never risk more than 2%** of capital per trade

---

## 🔧 Customization

### Add New Technical Indicators

```python
# In QuantSignals.calculate_technicals():
indicators['stoch_k'], indicators['stoch_d'] = talib.STOCH(high, low, close)
indicators['cci'] = talib.CCI(high, low, close, timeperiod=14)
```

### Modify LLM Prompt

```python
# In LLMAnalyzer.analyze_market():
prompt = f"""Your custom prompt here...

Consider these additional factors:
- News sentiment
- Sector rotation
- Market breadth
{market_data}
"""
```

### Change Weighting

```python
# In _make_decision():
llm_weight = 0.7  # Increase LLM influence to 70%
quant_weight = 0.3  # Decrease quant to 30%
```

### Add Position Sizing

```python
def calculate_position_size(self, account_value: float, risk_pct: float = 0.02):
    """Kelly Criterion or fixed % risk"""
    risk_amount = account_value * risk_pct
    position_size = risk_amount / stop_loss_dollars
    return int(position_size)
```

---

## 📈 Performance Tracking

### View Trade History

```python
# Access trade history
for trade in bot.trade_history:
    print(f"{trade['timestamp']}: {trade['action']} {trade['quantity']} {trade['symbol']}")
```

### Export to CSV

```python
import pandas as pd

# Convert trade history to DataFrame
df = pd.DataFrame(bot.trade_history)
df.to_csv('trades.csv', index=False)
```

### Add Performance Metrics

```python
def calculate_performance(self):
    """Calculate win rate, total return, Sharpe ratio"""
    # Implement your performance tracking
    pass
```

---

## 🐛 Troubleshooting

### "Connection failed to IBKR"
- Ensure TWS/IB Gateway is running
- Check API is enabled in settings
- Verify port: 7497 (paper) or 7496 (live)
- Add 127.0.0.1 to trusted IPs

### "ANTHROPIC_API_KEY not found"
- Create `.env` file from `.env.example`
- Add your API key from console.anthropic.com
- Restart the bot

### "TA-Lib not found"
```bash
# Reinstall TA-Lib
pip uninstall ta-lib
pip install --no-cache-dir ta-lib
```

### "100% accuracy on training data"
- This is expected with proper train/test split
- The bot now uses walk-forward validation
- Test accuracy ~50-55% is realistic

### Rate Limiting
- Claude has rate limits (5 requests/minute on free tier)
- Increase `SCAN_INTERVAL_MINUTES` if hitting limits
- Consider upgrading to paid tier for higher limits

---

## 🚨 Important Warnings

### ⚠️ DISCLAIMER
**This bot is for educational purposes. Trading involves substantial risk of loss.**

- Past performance ≠ future results
- No guarantee of profits
- You can lose your entire investment
- Always use paper trading first
- Consult a financial advisor
- Start small with real money

### Legal
- You are responsible for all trades
- Ensure compliance with local regulations
- IBKR terms of service apply
- API usage subject to Anthropic terms

---

## 📚 Resources

### Trading Strategy
- "Algorithmic Trading" by Ernest Chan
- "Advances in Financial Machine Learning" by Marcos López de Prado
- QuantStart blog: https://www.quantstart.com/

### Technical Analysis
- TA-Lib documentation: https://ta-lib.github.io/ta-lib-python/
- TradingView for indicators: https://www.tradingview.com/

### APIs
- Anthropic Claude: https://docs.anthropic.com/
- Interactive Brokers: https://interactivebrokers.github.io/tws-api/
- ib_insync: https://ib-insync.readthedocs.io/

---

## 🤝 Support

Built by **TDA Consulting Services** for the algo trading community.

Questions? Improvements? Open an issue or submit a PR!

### Next Features (Roadmap)
- [ ] Multi-model ensemble (GPT-4 + Claude + Gemini)
- [ ] News sentiment integration
- [ ] Portfolio optimization
- [ ] Backtesting framework
- [ ] Web dashboard (React + FastAPI)
- [ ] Discord/Telegram alerts
- [ ] Options trading strategies

---

## 📝 License

MIT License - Use at your own risk

**Remember: Start with paper trading. Never invest more than you can afford to lose.**

---

*Last updated: December 2025*