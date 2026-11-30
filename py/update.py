# runs automagically from chron schedule
#does a databse backup
#updates db using yfinance - 2 days of raw ohclv data
#when completed backs up db again

import backup.py
import StockOHLCVRaw.py

backup()

