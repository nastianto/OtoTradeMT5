//+------------------------------------------------------------------+
//| GoldScalper_Hybrid.mq5                                           |
//| XAUUSD M1 scalper: FADE (mean-reversion), SAR (stop-and-reverse) |
//| atau AUTO (pilih otomatis berdasarkan ADX M5).                   |
//| BELUM DIKOMPILASI/DIUJI. Compile di MetaEditor, uji di demo.     |
//+------------------------------------------------------------------+
#property strict
#property version "1.00"
#include <Trade\Trade.mqh>

enum ENUM_GS_MODE { GS_FADE = 0, GS_SAR = 1, GS_AUTO = 2 };

input ENUM_GS_MODE InpMode          = GS_AUTO;  // Mode strategi
input long   InpMagic               = 770011;   // Magic number
input double InpRiskPct             = 0.5;      // Risiko per transaksi (% ekuitas)
input double InpFixedLot            = 0.0;      // Lot tetap (0 = pakai risiko %)
input int    InpPipPoints           = 10;       // 1 pip = berapa point (emas umumnya 10)

input group "Filter";
input int    InpSessionStartHour    = 9;        // Jam mulai (waktu SERVER broker)
input int    InpSessionEndHour      = 18;       // Jam selesai (waktu SERVER broker)
input string InpBlockWindows        = "";       // Jendela blokir harian "HH:MM-HH:MM;HH:MM-HH:MM" (berita)
input int    InpMaxSpreadPoints     = 25;       // Skip jika spread > ini (point)
input double InpMinAtrPips          = 4.0;      // ATR(14) M1 minimum (pip)
input double InpMaxAtrPips          = 15.0;     // ATR(14) M1 maksimum (pip)
input double InpAdxRangeMax         = 22.0;     // ADX M5 < ini = ranging (boleh FADE)
input double InpAdxTrendMin         = 25.0;     // ADX M5 >= ini = tren (boleh SAR)

input group "Sinyal";
input int    InpDonchianBars        = 20;
input int    InpBBPeriod            = 20;
input double InpBBDev               = 2.0;
input int    InpRsiPeriod           = 7;
input double InpRsiHigh             = 80.0;
input double InpRsiLow              = 20.0;
input double InpMinWickRatio        = 0.5;      // Wick penolakan >= rasio range candle

input group "FADE exit";
input double InpTpAtrMult           = 0.8;      // TP = mult * ATR (pip)
input double InpTpMinPips           = 10.0;
input double InpTpMaxPips           = 20.0;
input double InpSlBufferPips        = 3.0;      // SL = ujung wick + buffer
input double InpSlMinPips           = 8.0;
input double InpSlMaxPips           = 25.0;     // Skip sinyal jika SL lebih jauh
input double InpBreakEvenPips       = 7.0;
input int    InpTimeStopBars        = 7;        // Tutup jika belum profit setelah N menit

input group "SAR";
input double InpSarAtrMult          = 2.0;      // Jarak trailing = mult * ATR
input double InpSarMinPips          = 8.0;
input double InpSarMaxPips          = 25.0;
input int    InpSarMaxFlipsPerHour  = 4;

input group "Risk guard";
input double InpDailyLossPct        = 2.0;
input int    InpMaxConsecLosses     = 3;
input int    InpPauseMinutes        = 30;
input int    InpMaxTradesPerDay     = 15;
input int    InpSlippagePoints      = 30;

CTrade trade;
int hAtr, hAdx, hBB, hRsi;
datetime lastBar = 0;
int      lastOpenMode = 0;          // 1=FADE 2=SAR
double   sarDist = 0;               // jarak trailing SAR (harga)
int      flipDir = 0;               // +1 buy, -1 sell, 0 tidak ada
datetime flipTimes[];
double   dayStartEquity = 0;
int      dayKey = -1, tradesToday = 0, consecLoss = 0;
datetime pauseUntil = 0;

double PipSize() { return InpPipPoints * _Point; }

double Buf(int h, int b, int shift)
{
   double v[1];
   if(CopyBuffer(h, b, shift, 1, v) != 1) return EMPTY_VALUE;
   return v[0];
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpSlippagePoints);
   hAtr = iATR(_Symbol, PERIOD_M1, 14);
   hAdx = iADX(_Symbol, PERIOD_M5, 14);
   hBB  = iBands(_Symbol, PERIOD_M1, InpBBPeriod, 0, InpBBDev, PRICE_CLOSE);
   hRsi = iRSI(_Symbol, PERIOD_M1, InpRsiPeriod, PRICE_CLOSE);
   if(hAtr == INVALID_HANDLE || hAdx == INVALID_HANDLE || hBB == INVALID_HANDLE || hRsi == INVALID_HANDLE)
      return INIT_FAILED;
   return INIT_SUCCEEDED;
}

bool HasPosition(ulong &ticket)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic)
      { ticket = t; return true; }
   }
   return false;
}

bool InBlockWindow(datetime t)
{
   if(InpBlockWindows == "") return false;
   MqlDateTime d; TimeToStruct(t, d);
   int now = d.hour * 60 + d.min;
   string parts[]; int n = StringSplit(InpBlockWindows, ';', parts);
   for(int i = 0; i < n; i++)
   {
      string se[]; if(StringSplit(parts[i], '-', se) != 2) continue;
      string a[], b[];
      if(StringSplit(se[0], ':', a) != 2 || StringSplit(se[1], ':', b) != 2) continue;
      int s = (int)StringToInteger(a[0]) * 60 + (int)StringToInteger(a[1]);
      int e = (int)StringToInteger(b[0]) * 60 + (int)StringToInteger(b[1]);
      if(now >= s && now < e) return true;
   }
   return false;
}

bool GuardsOK()
{
   datetime now = TimeCurrent();
   MqlDateTime d; TimeToStruct(now, d);
   int key = d.year * 1000 + d.day_of_year;
   if(key != dayKey) { dayKey = key; dayStartEquity = AccountInfoDouble(ACCOUNT_EQUITY); tradesToday = 0; consecLoss = 0; }
   if(d.hour < InpSessionStartHour || d.hour >= InpSessionEndHour) return false;
   if(InBlockWindow(now)) return false;
   if(now < pauseUntil) return false;
   if(tradesToday >= InpMaxTradesPerDay) return false;
   if(AccountInfoDouble(ACCOUNT_EQUITY) < dayStartEquity * (1.0 - InpDailyLossPct / 100.0)) return false;
   if((int)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) > InpMaxSpreadPoints) return false;
   return true;
}

double CalcLot(double slDist)
{
   double lot = InpFixedLot;
   if(lot <= 0)
   {
      double tv = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
      double ts = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
      double risk = AccountInfoDouble(ACCOUNT_EQUITY) * InpRiskPct / 100.0;
      double perLot = slDist / ts * tv;
      if(perLot <= 0) return 0;
      lot = risk / perLot;
   }
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double mn = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double mx = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   lot = MathFloor(lot / step) * step;
   return MathMax(mn, MathMin(mx, lot));
}

bool OpenTrade(int dir, double slDist, double tpDist, string tag)
{
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double stops = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   if(slDist < stops) slDist = stops + _Point;
   double lot = CalcLot(slDist);
   if(lot <= 0) return false;
   double price = dir > 0 ? ask : bid;
   double sl = dir > 0 ? price - slDist : price + slDist;
   double tp = 0;
   if(tpDist > 0) tp = dir > 0 ? price + tpDist : price - tpDist;
   sl = NormalizeDouble(sl, _Digits); tp = NormalizeDouble(tp, _Digits);
   bool ok = dir > 0 ? trade.Buy(lot, _Symbol, 0, sl, tp, tag) : trade.Sell(lot, _Symbol, 0, sl, tp, tag);
   if(ok) tradesToday++;
   return ok;
}

bool Candle(int shift, double &o, double &h, double &l, double &c)
{
   o = iOpen(_Symbol, PERIOD_M1, shift); h = iHigh(_Symbol, PERIOD_M1, shift);
   l = iLow(_Symbol, PERIOD_M1, shift);  c = iClose(_Symbol, PERIOD_M1, shift);
   return o > 0 && h > 0;
}

// jumlah candle besar searah pada shift 2..6 (anti-momentum)
int BigBodies(int dir, double atr)
{
   int cnt = 0;
   for(int s = 2; s <= 6; s++)
   {
      double o, h, l, c; if(!Candle(s, o, h, l, c)) continue;
      double body = c - o;
      if(dir > 0 && body > 1.5 * atr) cnt++;
      if(dir < 0 && -body > 1.5 * atr) cnt++;
   }
   return cnt;
}

void TryFade(double atr)
{
   double o, h, l, c; if(!Candle(1, o, h, l, c)) return;
   double range = h - l; if(range <= 0) return;
   int hiIdx = iHighest(_Symbol, PERIOD_M1, MODE_HIGH, InpDonchianBars, 2);
   int loIdx = iLowest(_Symbol, PERIOD_M1, MODE_LOW, InpDonchianBars, 2);
   double hh = iHigh(_Symbol, PERIOD_M1, hiIdx), ll = iLow(_Symbol, PERIOD_M1, loIdx);
   double bbU = Buf(hBB, 1, 1), bbL = Buf(hBB, 2, 1), bbM = Buf(hBB, 0, 1), rsi = Buf(hRsi, 0, 1);
   if(bbU == EMPTY_VALUE || rsi == EMPTY_VALUE) return;
   double pip = PipSize();
   double tpPips = MathMax(InpTpMinPips, MathMin(InpTpMaxPips, InpTpAtrMult * atr / pip));
   int dir = 0; double slPrice = 0;
   // SELL: sentuh/tembus high N-bar, di atas BB atas, RSI tinggi, tutup kembali di bawah level, wick atas panjang
   if(h >= hh && h > bbU && rsi > InpRsiHigh && c < hh && (h - MathMax(o, c)) / range >= InpMinWickRatio
      && BigBodies(+1, atr) < 3) { dir = -1; slPrice = h + InpSlBufferPips * pip; }
   if(l <= ll && l < bbL && rsi < InpRsiLow && c > ll && (MathMin(o, c) - l) / range >= InpMinWickRatio
      && BigBodies(-1, atr) < 3) { dir = +1; slPrice = l - InpSlBufferPips * pip; }
   if(dir == 0) return;
   double entry = dir > 0 ? SymbolInfoDouble(_Symbol, SYMBOL_ASK) : SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double slDist = MathAbs(entry - slPrice);
   if(slDist > InpSlMaxPips * pip) return;                 // SL terlalu jauh: skip
   if(slDist < InpSlMinPips * pip) slDist = InpSlMinPips * pip;
   // TP tidak boleh melebihi tengah Bollinger jika lebih dekat tetapi minimal TpMin
   double tpDist = tpPips * pip;
   double toMid = MathAbs(entry - bbM);
   if(toMid > InpTpMinPips * pip && toMid < tpDist) tpDist = toMid;
   OpenTrade(dir, slDist, tpDist, "FADE");
   lastOpenMode = 1;
}

double SarDistance(double atr)
{
   double pip = PipSize();
   return MathMax(InpSarMinPips * pip, MathMin(InpSarMaxPips * pip, InpSarAtrMult * atr));
}

void TrySarEntry(double atr)
{
   double o, h, l, c; if(!Candle(1, o, h, l, c)) return;
   int hiIdx = iHighest(_Symbol, PERIOD_M1, MODE_HIGH, InpDonchianBars, 2);
   int loIdx = iLowest(_Symbol, PERIOD_M1, MODE_LOW, InpDonchianBars, 2);
   double hh = iHigh(_Symbol, PERIOD_M1, hiIdx), ll = iLow(_Symbol, PERIOD_M1, loIdx);
   int dir = 0;
   if(c > hh) dir = +1; else if(c < ll) dir = -1;
   if(dir == 0) return;
   sarDist = SarDistance(atr);
   if(OpenTrade(dir, sarDist, 0, "SAR")) lastOpenMode = 2;
}

bool FlipAllowed()
{
   datetime now = TimeCurrent();
   int n = ArraySize(flipTimes), keep = 0;
   datetime tmp[]; ArrayResize(tmp, n);
   for(int i = 0; i < n; i++) if(now - flipTimes[i] < 3600) tmp[keep++] = flipTimes[i];
   ArrayResize(tmp, keep); ArrayCopy(flipTimes, tmp);
   return keep < InpSarMaxFlipsPerHour;
}

void ManagePosition(ulong ticket)
{
   if(!PositionSelectByTicket(ticket)) return;
   string cmt = PositionGetString(POSITION_COMMENT);
   long type = PositionGetInteger(POSITION_TYPE);
   double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID), ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double pip = PipSize();
   double stops = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;

   if(StringFind(cmt, "SAR") >= 0)
   {
      if(sarDist <= 0) sarDist = SarDistance(Buf(hAtr, 0, 1));
      double ns = type == POSITION_TYPE_BUY ? bid - sarDist : ask + sarDist;
      ns = NormalizeDouble(ns, _Digits);
      bool better = type == POSITION_TYPE_BUY ? (ns > sl + _Point && bid - ns > stops) : (ns < sl - _Point && ns - ask > stops);
      if(better) trade.PositionModify(ticket, ns, 0);
      return;
   }
   // FADE: break-even dan time-stop
   double profit = type == POSITION_TYPE_BUY ? bid - open : open - ask;
   if(profit >= InpBreakEvenPips * pip)
   {
      double be = NormalizeDouble(type == POSITION_TYPE_BUY ? open + pip : open - pip, _Digits);
      bool better = type == POSITION_TYPE_BUY ? (be > sl + _Point && bid - be > stops) : (be < sl - _Point && be - ask > stops);
      if(better) trade.PositionModify(ticket, be, tp);
   }
   datetime opened = (datetime)PositionGetInteger(POSITION_TIME);
   if(TimeCurrent() - opened >= InpTimeStopBars * 60 && profit <= 0) trade.PositionClose(ticket);
}

void OnTradeTransaction(const MqlTradeTransaction &t, const MqlTradeRequest &r, const MqlTradeResult &res)
{
   if(t.type != TRADE_TRANSACTION_DEAL_ADD) return;
   if(!HistoryDealSelect(t.deal)) return;
   if(HistoryDealGetString(t.deal, DEAL_SYMBOL) != _Symbol || HistoryDealGetInteger(t.deal, DEAL_MAGIC) != InpMagic) return;
   if(HistoryDealGetInteger(t.deal, DEAL_ENTRY) != DEAL_ENTRY_OUT) return;
   double pl = HistoryDealGetDouble(t.deal, DEAL_PROFIT) + HistoryDealGetDouble(t.deal, DEAL_COMMISSION) + HistoryDealGetDouble(t.deal, DEAL_SWAP);
   if(pl < 0) consecLoss++; else consecLoss = 0;
   if(consecLoss >= InpMaxConsecLosses) { pauseUntil = TimeCurrent() + InpPauseMinutes * 60; consecLoss = 0; flipDir = 0; }
   long reason = HistoryDealGetInteger(t.deal, DEAL_REASON);
   long dtype = HistoryDealGetInteger(t.deal, DEAL_TYPE);   // deal penutup BUY = SELL, dst.
   if(lastOpenMode == 2 && reason == DEAL_REASON_SL && TimeCurrent() >= pauseUntil)
      flipDir = (dtype == DEAL_TYPE_SELL) ? -1 : +1;         // balik arah
   else flipDir = 0;
}

void OnTick()
{
   ulong ticket;
   if(HasPosition(ticket)) { ManagePosition(ticket); return; }
   if(!GuardsOK()) { flipDir = 0; return; }

   double atr = Buf(hAtr, 0, 1), adx = Buf(hAdx, 0, 1);
   if(atr == EMPTY_VALUE || adx == EMPTY_VALUE) return;
   double atrPips = atr / PipSize();
   if(atrPips < InpMinAtrPips || atrPips > InpMaxAtrPips) { flipDir = 0; return; }

   bool allowFade = (InpMode == GS_FADE || InpMode == GS_AUTO) && adx < InpAdxRangeMax;
   bool allowSar  = (InpMode == GS_SAR  || InpMode == GS_AUTO) && adx >= InpAdxTrendMin;

   // flip SAR setelah SL kena (tanpa menunggu candle baru)
   if(flipDir != 0)
   {
      int d = flipDir; flipDir = 0;
      if(allowSar && FlipAllowed())
      {
         sarDist = SarDistance(atr);
         if(OpenTrade(d, sarDist, 0, "SAR")) { lastOpenMode = 2; int n = ArraySize(flipTimes); ArrayResize(flipTimes, n + 1); flipTimes[n] = TimeCurrent(); }
      }
      return;
   }

   datetime bar = iTime(_Symbol, PERIOD_M1, 0);
   if(bar == lastBar) return;      // sinyal hanya di awal candle baru (berdasar candle tertutup)
   lastBar = bar;
   if(allowFade) TryFade(atr);
   else if(allowSar) TrySarEntry(atr);
}
//+------------------------------------------------------------------+
