import pandas as pd
import numpy as np
from itertools import product
import matplotlib.pyplot as plt
import os
from datetime import datetime, timedelta
import pyodbc
import warnings
warnings.filterwarnings("ignore")
from sqlalchemy import create_engine, text
from sqlalchemy.types import VARCHAR, DATETIME, FLOAT
from sqlalchemy.exc import SQLAlchemyError, OperationalError
from urllib.parse import quote_plus

user_new = 'vip'
passw_new = 'Vip@db#2025!'
ip_filetranfer = '172.18.106.55'
file_tranfer = 'FileTranfer_IT-OT'
ip = '172.18.106.221'
encode_pass =quote_plus(passw_new)
engine_oedicing_new = create_engine(rf"mysql+pymysql://{user_new}:{encode_pass}@172.18.106.190/oe_dicing", pool_pre_ping = True, pool_recycle = 1800)
engine_ina = create_engine('mysql+pymysql://vip:123456@172.18.106.100/inadatabase')

imobile_df = pd.read_csv(r"F:\BIINA\00 Database\I-Mobile.csv", low_memory=False, encoding = 'latin1')
imobile_df = imobile_df[['Product','UVIR Lot','Spin Coating Machine', 'Polymer Lot', 'AR Coating Machine', 'AR Coating Date','Printing AR Date','Printing IR Date', 
                         'AVI Date', 'AVIM Date', 'AVI Machine', 'Printing AR Machine', 'Printing AR Block Screen 1', 'Printing AR Block Screen 2', 'Printing AR Block Screen 3', 'Printing AR Stage', 'Printing IR Machine', 'Printing IR Block Screen 1', 
                         'Printing IR Block Screen 2', 'Printing IR Block Screen 3','Printing IR Stage', 'LD Machine', 'LD Tape', 'LD Stage No.', 'LD Semi Tape Mount Machine', 'Spin Cleaning Machine', 'AVIM Machine']]
with engine_ina.connect() as con:
    df_nexiv_his = pd.read_sql_query(text("SELECT * FROM match_bs_history_with_nexiv"), con)

  
connection = pyodbc.connect("Driver={SQL Server};"
                            "Server=172.18.106.100;"
                            "Database=ar_shelf_manage;"
                            "UID=user;"
                            "PWD=iMobile;")

try:
    sql_query_in = """SELECT 
        i.ID AS BS_IN_ID,
        i.DATE_IN,
    	i.WORK_SHIFT,
    	i.OPT_ID,
    	i.LIFE_TIME,
        i.BS_NO,
        o.ID AS BS_OUT_ID,
        o.DATE_OUT,
        v.LOT_COL,
        v.UVIR_LOT
    FROM [ar_shelf_manage].[dbo].[KEEP_BS_OUT] o
    JOIN [ar_shelf_manage].[dbo].[KEEP_BS_IN] i
        ON o.BS_IN_ID = i.ID
        CROSS APPLY (VALUES
        ('UVIR_LOT1', o.UVIR_LOT1),
        ('UVIR_LOT2', o.UVIR_LOT2),
        ('UVIR_LOT3', o.UVIR_LOT3),
        ('UVIR_LOT4', o.UVIR_LOT4)
        ) v(LOT_COL, UVIR_LOT)
    WHERE v.UVIR_LOT IS NOT NULL
    AND i.DATE_IN >= '2025-11-01'
    AND NOT v.UVIR_LOT = '' 
    AND i.BS_NO NOT LIKE 'AG-SP%';"""
    
    df_lifetime = pd.read_sql(sql_query_in, connection)
    df_lifetime['BS_NO_6'] = df_lifetime['BS_NO'].str[3:]
finally:
    connection.close()
        
def fetch_data(engine, query):
    for i in range(2):
        try:
            with engine.connect() as con:
                return pd.read_sql_query(text(query), con)
        except OperationalError as e:
            print(f"MySQL error (try {i+1}/2): {e}")
            engine.dispose()
            if i == 1:
                raise

def check_alignment263(imobile_df, lot):
    df = pd.DataFrame()
    col = ['Lots', 'BS_AR', 'BS_IR', 'Rank']
    filter_df = imobile_df[imobile_df['UVIR Lot'] == lot]
    filter_df = filter_df[['UVIR Lot','Printing AR Machine','Printing IR Machine', 'Printing AR Block Screen 1', 'Printing AR Block Screen 2', 'Printing AR Block Screen 3', 'Printing AR Date',
                           'Printing IR Block Screen 1', 'Printing IR Block Screen 2', 'Printing IR Block Screen 3']].reset_index(drop=True)
    filter_df = filter_df.T.reset_index()
    filter_df = filter_df.rename(columns = {'index':'Name',0:'Values'})
    
    def get_val(name):
        row = filter_df[filter_df['Name'] == name]['Values'].values
        if len(row) == 0 or str(row[0]) == 'nan':
            return ''
        return row[0]
    
    ar1 = get_val('Printing AR Block Screen 1')
    ar2 = get_val('Printing AR Block Screen 2')
    ar3 = get_val('Printing AR Block Screen 3')
    ir1 = get_val('Printing IR Block Screen 1')
    ir2 = get_val('Printing IR Block Screen 2')
    ir3 = get_val('Printing IR Block Screen 3')
    
    ar_date = get_val('Printing AR Date')
    
    list_ar = [ar1, ar2, ar3]
    list_ir = [ir1, ir2, ir3]
    
    df_nexiv_his['BS_AR'] = df_nexiv_his['BS_AR'].astype(str).str.zfill(6)
    df_nexiv_his['BS_IR'] = df_nexiv_his['BS_IR'].astype(str).str.zfill(6)
        
    filter_nexiv_df = df_nexiv_his[(df_nexiv_his['Lot AR'] == lot) & (df_nexiv_his['Lot IR'] == lot)]
    
    if not filter_nexiv_df.empty:

        data = []
        for index, row in filter_nexiv_df.iterrows():
            ar_bs = row['BS_AR']
            ir_bs = row['BS_IR']
            rank = row['Rank']
            list_rank = [lot, ar_bs, ir_bs, rank]
            data.append(list_rank)
        df = pd.DataFrame(data = data, columns=col)
        return df
    
    for ar in list_ar:
        df_filter_ar = df_lifetime[(df_lifetime['UVIR_LOT'] == lot) & (df_lifetime['BS_NO_6'] == ar)]

        if df_filter_ar.empty:
            continue
        
        life_time_ar = df_filter_ar['LIFE_TIME'].values[0]
        df_fine_combine_ar = df_lifetime[(df_lifetime['LIFE_TIME'] == life_time_ar) & (df_lifetime['BS_NO_6'] == ar)]
        lot_combine_ar = df_fine_combine_ar['UVIR_LOT'].tolist()
    
        df_filter_nexiv_his_ar = df_nexiv_his[(df_nexiv_his['Lot AR'].isin(lot_combine_ar)) & (df_nexiv_his['BS_AR']==ar)]
        if df_filter_nexiv_his_ar.empty:
            print(lot, 'No Data NEXIV')
            return df
        df_filter_nexiv_his_ar = df_filter_nexiv_his_ar[df_filter_nexiv_his_ar['BS_IR'].isin(list_ir)]
        df_filter_nexiv_his_ar = df_filter_nexiv_his_ar.sort_values(by = 'Date_IR')
        df_filter_nexiv_his_ar = df_filter_nexiv_his_ar[df_filter_nexiv_his_ar['Date_IR']<=ar_date]
        df_filter_nexiv_his_ar = df_filter_nexiv_his_ar.drop_duplicates(keep = 'last', subset = ['BS_IR'])
        data = []
        for index, row in df_filter_nexiv_his_ar.iterrows():
            ar_bs = row['BS_AR']
            ir_bs = row['BS_IR']
            rank = row['Rank']
            list_rank = [lot, ar_bs, ir_bs, rank]
            data.append(list_rank)
        df = pd.DataFrame(data = data, columns=col)
    return df

query = "SELECT Date,Product,Lots, D263 FROM avijudgment_little WHERE Product = 'G5PX' AND Date >= '2026-04-01'"
df_avi = fetch_data(engine_oedicing_new, query)
df_avi = df_avi.sort_values(by = 'Date')

df_all = pd.DataFrame()
for index, row in df_avi.iterrows():
    lot = row['Lots']
    df = check_alignment263(imobile_df, lot)
    df_all = pd.concat([df_all,df])
    if not df.empty:
        print(lot)
df_all = df_all.reset_index(drop=True)

query = "SELECT Lots, D263 FROM avijudgment_little WHERE Product = 'G5PX'"
df_263 = fetch_data(engine_oedicing_new, query)

df_result = pd.merge(df_all, df_263, how = 'left', on ='Lots')

column_type = {}

for col in df_result:
    if col in ['D263']:
        column_type[col] = FLOAT()
    else:
        column_type[col] = VARCHAR(60)
    
with engine_ina.connect() as con:
    df_result.to_sql('rank_dbm_bs', con, dtype=column_type, if_exists = 'replace', index = False)
print('Save Data!!')
