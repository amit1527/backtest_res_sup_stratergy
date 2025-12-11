#Importing all necessary Libraries and packages

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, TakeProfitRequest, StopLossRequest
from alpaca.trading.enums import OrderSide, TimeInForce, OrderClass
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from datetime import datetime
from config import API_KEY, SECRET_KEY
import pandas as pd
import math as m
import time
import matplotlib.pyplot as plt
import plotly.graph_objects as go
client = TradingClient(API_KEY, SECRET_KEY)

# def main():
#     while True:
#         try:
#             trading_job()
#         except Exception as e:
#             print("Error:", e)
        
#         time.sleep(30)  # Run every 30 seconds

# This function fetch real time stock OHLC Data from Brocker

def get_data():
    data = StockHistoricalDataClient(API_KEY, SECRET_KEY)
    req_par = StockBarsRequest(
        symbol_or_symbols='tsla',
        timeframe= TimeFrame.Minute,
        feed='iex',
        start= datetime(2025,1, 1),
        end= datetime.now()
    )
    bar = data.get_stock_bars(req_par)
    df = bar.df.reset_index()
    df = df.drop(['symbol','trade_count', 'vwap'], axis=1) #eliminating unnecessary columns
    df['timestamp'] = pd.to_datetime(df['timestamp']) # setting datetime column as index
    df = df.set_index('timestamp')
    df = df.resample('5min').agg({
        'close': 'mean',
        'open':'first',
        'high': 'max',
        'low' :'min'
    }) #Turning 1 minute data to 5 minutes
    df = df.dropna()
    df['count'] = [i for i in range(len(df))]
    new_columns = ['open', 'high', 'low', 'close', 'count']
    df = df[new_columns]
    df.columns = ['Open', 'High', 'Low', 'Close', 'Count']
    return df

#Implimenting logic for Support and Resistance Levels

def sr_lvl(df, n, l,r): # 'df' -> dataframe, 'n' -> current candle, 'l' -> no. of candles to left, 'r' -> no. of candles to right.
    if n-l <0 or n+r >= len(df):
        return 0
    
    sup_lvl = 1
    res_lvl = 1
    for i in range(n-l, n+r+1): #iterating from 'l' candles before of 'n' to 'r+1' candle after 'n'
        if n == i :
            continue
        elif df.Low[n] < df.Low[i]: #checking condition for support level
            sup_lvl= 0
        elif df.High[n] > df.High[i]: #checkiing conditions for resistance level
            res_lvl= 0
        
    if sup_lvl and res_lvl:
        return 3
    elif sup_lvl:
        return 2
    elif res_lvl:
        return 1
    else:
        return 0
    
df = get_data()

df['pivt'] = [sr_lvl(df, i, 10, 10) for i in range(len(df))] #finding suport/resisstance level.

def sig():
    return df.pivt 

#creating High and Low Frequency bar graph, for identifing most clicked support/resistence.
df1 = df[-700:-1]

high_values = df1[df1['pivt']==2]['High']
low_values = df1[df1['pivt']==1]['Low']

bin_width = 2
bin = round((high_values.max()-low_values.min()) / bin_width)

plt.Figure(figsize=(15,5))
count1, price_r1, bar1 = plt.hist(high_values, bins= bin, alpha=0.5, color='red', edgecolor='black' )
count2, price_r2, bar2 = plt.hist(low_values, bins= bin, alpha=0.5, color='green', edgecolor='black')
#plt.show()
def res():
    mask = count1 >=3
    ran = [(price_r1[i], price_r1[i+1]) for i in range(len(mask)) if mask[i]]
    return ran

def sup():
    mask = count2 >=3
    ran = [(price_r2[i], price_r2[i+1]) for i in range(len(mask)) if mask[i]]
    return ran


def graph():
    fig = go.Figure(data= [go.Candlestick(x=df['Count'],
                                        hovertext= df.index,
                                        open=df.Open,
                                        close= df.Close,
                                        high=df.High,
                                        low=df.Low),
                                        go.Scatter(x= df['Count'].loc[df['pivt']==2], y= df.loc[df['pivt']==2].High+.2, mode="markers", marker=dict(size=7, color=' red'), name= 'Resistance Point'),
                                        go.Scatter(x= df['Count'].loc[df['pivt']==1], y= df.loc[df['pivt']==1].Low-.2, mode="markers", marker=dict(size=7, color='teal'), name= 'Support Point'),
                                        go.Scatter(x=df['Count'], y = [sup()[-1][0]]*len(df), line= dict(color='black', width= 2), name = 'sup_low'),
                                        go.Scatter(x=df['Count'], y = [sup()[-1][1]]*len(df), line= dict(color='black', width= 2),name = 'sup_high'),
                                        go.Scatter(x=df['Count'], y = [res()[-1][0]]*len(df), line= dict(color='purple', width= 2), name = 'res_low'),
                                        go.Scatter(x=df['Count'], y = [res()[-1][1]]*len(df), line= dict(color='purple', width= 2), name = 'res_high')])
    fig.update(layout_xaxis_rangeslider_visible= False)
    fig.update_layout(margin_l=10, margin_b=10, margin_r=10, margin_t=10)
    fig.show()
graph()
def signal_gen():
    s_H = sup()[-1][1]
    s_L = sup()[-1][0]
    r_H = res()[-1][1]
    r_L = res()[-1][0]
    df['pre_close'] = df['Close'].shift(1)
    p = df.iloc[-1].Close
    pc = df.iloc[-1].pre_close
    if (p> r_H) and ( r_L < pc <r_H):
        return 1 # 1 --> buy
    elif (p< s_L) and ( s_L < pc <s_H):
        return 2 #2 --> sell

def trading_job():
    r_r = 2
    entry_b = df.query('`pivt`==1').Open[-1]
    # buy side tp and sl
    buy_stop_loss = round(entry_b - entry_b*0.01 -1e-5,2)
    buy_profit = round(entry_b + r_r*(entry_b*0.01),2)

    #sell side tp and sl
    entry_s = df.query('`pivt`==2').Open[-1]
    sell_stop_loss = round(entry_s + entry_s*0.01 +1e-5,2)
    sell_profit = round(entry_s - r_r*(entry_s*0.01),2)
    signal = signal_gen()
    #sell
    if signal == 1:
        mo= MarketOrderRequest(
                    symbol="TSLA",
                    qty=100,
                    side=OrderSide.BUY,
                    time_in_force=TimeInForce.DAY,
                    order_class=OrderClass.BRACKET,
                    take_profit=TakeProfitRequest(limit_price=buy_profit),
                    stop_loss=StopLossRequest(stop_price=buy_stop_loss)
                    )

        bracket_order = client.submit_order(order_data=mo)
        print(f"Open : {df.Open}", " ", f"TPbuy : {buy_profit}", " ", f"SLbuy: {buy_stop_loss}", " ", f"TPsell : {sell_profit}", " ", f"SLsell : {sell_stop_loss}")
        print("Order Bought")
        
    elif signal == 2:
        mo= MarketOrderRequest(
                    symbol="TSLA",
                    qty=100,
                    side=OrderSide.SELL,
                    time_in_force=TimeInForce.DAY,
                    order_class=OrderClass.BRACKET,
                    take_profit=TakeProfitRequest(limit_price = sell_profit),
                    stop_loss=StopLossRequest(stop_price=sell_stop_loss)
                    )

        bracket_order = client.submit_order(order_data=mo)
        print(f"Open : {df.Open}", " ", f"TPbuy : {buy_profit}", " ", f"SLbuy: {buy_stop_loss}", " ", f"TPsell : {sell_profit}", " ", f"SLsell : {sell_stop_loss}")
        print("Order sold")
    
    #Buy
    
    else:
        print("NO Trade!!!")

def d_f():
    return df

# if __name__ == '__main__':
#     main()
