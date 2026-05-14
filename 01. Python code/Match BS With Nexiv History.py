import pandas as pd
import numpy as np
from itertools import product
import matplotlib.pyplot as plt
import os
from datetime import datetime, timedelta
import pyodbc
import warnings
from sqlalchemy import create_engine, text
from sqlalchemy.types import VARCHAR, FLOAT, DATETIME
warnings.filterwarnings("ignore")

### Check Hold
connection = pyodbc.connect("Driver={SQL Server};"
                            "Server=172.18.106.100;"
                            "Database=ar_shelf_manage;"
                            "UID=user;"
                            "PWD=iMobile;")
cursor = connection.cursor()
sql_hold = """
SELECT BS_NAME, REMARK
FROM KEEP_HOLD
WHERE IS_ACTIVE = 1
"""

df_hold = pd.read_sql(sql_hold, connection)
df_hold['BS_NAME'] = df_hold['BS_NAME'].str[3:]
df_hold = df_hold.rename(columns = {'BS_NAME' : 'BS'})
### Check Status

sql_status = """
SELECT BS_NO,STATUS
FROM KEEP_BS_OUT
WHERE NOT REMARK_STATUS LIKE 'None'
"""

df_status = pd.read_sql(sql_status, connection)
df_status = df_status.dropna()
df_status['BS_NO'] = df_status['BS_NO'].str[3:]
df_status = df_status.rename(columns = {'BS_NO' : 'BS'})

cursor.close()
connection.close()

imb = pd.read_csv(r"\\172.18.106.55\FileTranfer_IT-OT\OE\OE-BI_INA\00 Database\I-Mobile.csv",low_memory=False)

imb = imb[['UVIR Lot','Product', 'Printing AR Date', 'Printing IR Date','Printing AR Machine',  'Printing IR Machine']]

imb = imb.rename(columns = {'UVIR Lot':'Lot'})

def reshape(df):
    df['pair_id'] = np.arange(len(df)) // 2
    df = df.pivot(index='pair_id', columns=2, values=[1, 6])
    df.columns = ['X', 'Y', 'Px', 'Py']
    df = df.reset_index(drop=True)
    coords = list(product(range(1, 6), range(1, 5))) 
    df[['Y', 'X']] = coords[:len(df)]
    return df

def get_coords(df):
    x_min, y_min = df['X'].min(), df['Y'].min()
    x_max, y_max = df['X'].max(), df['Y'].max()
    ldx = df.loc[(df['X'] == x_min) & (df['Y'] == y_min), 'Px'].values[0]
    ldy = df.loc[(df['X'] == x_min) & (df['Y'] == y_min), 'Py'].values[0]
    rdx = df.loc[(df['X'] == x_max) & (df['Y'] == y_min), 'Px'].values[0]
    rdy = df.loc[(df['X'] == x_max) & (df['Y'] == y_min), 'Py'].values[0]
    rux = df.loc[(df['X'] == x_max) & (df['Y'] == y_max), 'Px'].values[0]
    ruy = df.loc[(df['X'] == x_max) & (df['Y'] == y_max), 'Py'].values[0]
    lux = df.loc[(df['X'] == x_min) & (df['Y'] == y_max), 'Px'].values[0]
    luy = df.loc[(df['X'] == x_min) & (df['Y'] == y_max), 'Py'].values[0]
    return [ldx, rdx, rux, lux], [ldy, rdy, ruy, luy]

def sort_angular(x_list, y_list):
    x_arr = np.array(x_list)
    y_arr = np.array(y_list)
    cx, cy = np.mean(x_arr), np.mean(y_arr)
    angles = np.arctan2(y_arr - cy, x_arr - cx)
    sorted_indices = np.argsort(angles)
    return x_arr[sorted_indices], y_arr[sorted_indices]

path_raw_nexiv = r"Z:\PT\PUB_PT\14 DataRecord\07 Nexiv BS pattern"

data_list = []
if os.path.exists(path_raw_nexiv):
    for raw in os.listdir(path_raw_nexiv):
        if raw.startswith('BS'):
            raw_sp = raw.split(' ')
            if len(raw_sp) > 2 and raw_sp[2] == 'PDX':
                lot_full = raw_sp[3]
                parts = lot_full.split('_')
                if len(parts) >= 5:
                    side = parts[0]
                    recipe = parts[1]
                    lot = parts[2]
                    bs = parts[3]
                    round_ins = parts[4]

                    if recipe in ['G5PX', 'g5px' ] and (len(lot) == 9 or lot in ['New','NEWBS']):
                        print(lot)
                        path_raw_data = os.path.join(path_raw_nexiv, raw)
                        data_list.append([side, recipe, lot, bs, round_ins, path_raw_data])

now = datetime.now()
cutoff = now - timedelta(days = 15)

df_raw = pd.DataFrame(data_list, columns=['Side', 'Recipe', 'Lot', 'BS', 'Round', 'Path'])
df_raw['Lot'] = df_raw['Lot'].astype(str).str.upper()
# df_raw['Record Date'] = df_raw['Path'].str.split('_',expand=True)[6].str.split('.',expand=True)[0]
df_raw['Record Date'] = df_raw['Path'].str.split('_').str[-1].str.split('.').str[0]
df_raw['Record Date']  = pd.to_datetime(df_raw['Record Date'].astype(str), format='%Y%m%d%H%M', errors ='coerce')
df_raw = df_raw[df_raw['Record Date'] >= cutoff]
# df_raw = df_raw.drop_duplicates(subset = ['BS', 'Round'], keep='last')
df_raw = pd.merge(df_raw, df_hold, how = 'left', on = 'BS').fillna('Can_Use')
df_raw = pd.merge(df_raw, df_status, how = 'left', on = 'BS').fillna('Can_Use')
df_raw['Status'] = df_raw['REMARK'] + df_raw['STATUS']
df_raw = df_raw.drop(columns = ['REMARK', 'STATUS'])
df_raw['Status']  = df_raw['Status'].replace('Can_UseCan_Use', 'Can_Use')
df_raw = df_raw.sort_values(by = 'Record Date').reset_index(drop=True)
df_raw = df_raw[df_raw['BS'].str.len() == 6]
df_raw = pd.merge(df_raw, imb, how = 'left', on = 'Lot')

if not df_raw.empty:
    # df_raw = df_raw.drop_duplicates(subset='BS', keep='last')
    df_raw_ar = df_raw[df_raw['Side'] == 'AR']
    df_raw_ir = df_raw[df_raw['Side'] == 'IR']
else:
    df_raw_ar = pd.DataFrame()
    df_raw_ir = pd.DataFrame()

summary_list = []

# Pre-cache AR coords และ mtime เพื่อไม่ให้อ่านไฟล์ซ้ำใน nested loop
print("Pre-loading AR files...")
ar_cache = {}
for row_ar in df_raw_ar.itertuples(index=False):
    path_ar = row_ar.Path
    if path_ar in ar_cache:
        continue
    try:
        df_ar = pd.read_csv(path_ar, header=None).iloc[1:, 1:][[1, 2, 6]]
        df_ar_new = reshape(df_ar)
        ar_x_raw, ar_y_raw = get_coords(df_ar_new)
        ar_x_sorted, ar_y_sorted = sort_angular(ar_x_raw, ar_y_raw)
        mtime = os.path.getmtime(path_ar)
        ar_cache[path_ar] = (ar_x_sorted, ar_y_sorted, datetime.fromtimestamp(mtime))
    except Exception as e:
        print(f"AR cache error {path_ar}: {e}")
        ar_cache[path_ar] = None

# Pre-cache IR coords และ mtime
print("Pre-loading IR files...")
ir_cache = {}
for row_ir in df_raw_ir.itertuples(index=False):
    path_ir = row_ir.Path
    if path_ir in ir_cache:
        continue
    try:
        df_ir = pd.read_csv(path_ir, header=None).iloc[1:, 1:][[1, 2, 6]]
        df_ir_new = reshape(df_ir)
        ir_x_raw, ir_y_raw = get_coords(df_ir_new)
        ir_x_sorted, ir_y_sorted = sort_angular(ir_x_raw, ir_y_raw)
        mtime = os.path.getmtime(path_ir)
        ir_cache[path_ir] = (ir_x_sorted, ir_y_sorted, datetime.fromtimestamp(mtime))
    except Exception as e:
        print(f"IR cache error {path_ir}: {e}")
        ir_cache[path_ir] = None

print("Computing pairs...")
index_ar = 1
index_ir = 1

for row_ir in df_raw_ir.itertuples(index=False):
    path_ir = row_ir.Path
    cached_ir = ir_cache.get(path_ir)
    if cached_ir is None:
        index_ar += 1
        continue

    ir_x_sorted, ir_y_sorted, date_ir = cached_ir
    lot_ir   = row_ir.Lot
    round_ir = row_ir.Round
    bs_ir    = row_ir.BS
    status_ir = row_ir.Status
    ptmc_ir  = row_ir._asdict().get('Printing IR Machine')

    for row_ar in df_raw_ar.itertuples(index=False):
        path_ar = row_ar.Path
        cached_ar = ar_cache.get(path_ar)
        if cached_ar is None:
            continue
        try:
            ar_x_sorted, ar_y_sorted, date_ar = cached_ar
            lot_ar   = row_ar.Lot
            round_ar = row_ar.Round
            bs_ar    = row_ar.BS
            status_ar = row_ar.Status
            ptmc_ar  = row_ir._asdict().get('Printing AR Machine')

            cx_ar, cy_ar = np.mean(ar_x_sorted), np.mean(ar_y_sorted)
            cx_ir, cy_ir = np.mean(ir_x_sorted), np.mean(ir_y_sorted)

            ir_x_trans = ir_x_sorted + (cx_ar - cx_ir)
            ir_y_trans = ir_y_sorted + (cy_ar - cy_ir)

            ang_ar = np.arctan2(ar_y_sorted[2] - ar_y_sorted[0], ar_x_sorted[2] - ar_x_sorted[0])
            ang_ir = np.arctan2(ir_y_trans[2] - ir_y_trans[0], ir_x_trans[2] - ir_x_trans[0])

            theta = ang_ar - ang_ir
            cos_t, sin_t = np.cos(theta), np.sin(theta)

            dx = ir_x_trans - cx_ar
            dy = ir_y_trans - cy_ar
            ir_x_final = cx_ar + (dx * cos_t - dy * sin_t)
            ir_y_final = cy_ar + (dx * sin_t + dy * cos_t)

            dists   = np.sqrt((ar_x_sorted - ir_x_final)**2 + (ar_y_sorted - ir_y_final)**2)
            rms     = np.sqrt((dists**2).mean())
            max_err = dists.max()

            summary_list.append({
                'Index_ar': index_ar,
                'Index_IR': index_ir,
                'Lot AR': lot_ar,
                'Lot IR': lot_ir,
                'Round AR': round_ar,
                'Round IR': round_ir,
                'BS_AR': bs_ar,
                'BS_IR': bs_ir,
                'Date_AR': date_ar,
                'Date_IR': date_ir,
                'Max Error': max_err,
                'RMS': rms,
                'Status AR': status_ar,
                'Status IR': status_ir,
                'Printing AR Machine': ptmc_ar,
                'Printing IR Machine': ptmc_ir,
            })

            if max_err <= 0.1:
                print(f"Pair: AR_{bs_ar} vs IR_{bs_ir} | Max Error: {max_err:.4f} | RMS: {rms:.4f}")
                index_ir += 1

        except Exception as e:
            print(e)
            continue

    index_ar += 1
        
    # ref_x = np.array([0.000, 67.50, 67.50, 0.000])
    # ref_y = np.array([0.000, 0.000, 68.85, 68.85])
    
    # ar_x_plot = ar_x_sorted - ref_x
    # ar_y_plot = ar_y_sorted - ref_y
    # ir_x_plot = ir_x_final - ref_x
    # ir_y_plot = ir_y_final - ref_y
    
    # cent_ar_x, cent_ar_y = np.mean(ar_x_plot), np.mean(ar_y_plot)
    # cent_ir_x, cent_ir_y = np.mean(ir_x_plot), np.mean(ir_y_plot)
    
    # plt.figure(figsize=(8, 8))
    
    # plt.plot(np.append(ar_x_plot, ar_x_plot[0]), np.append(ar_y_plot, ar_y_plot[0]), 
    #           marker='v', label='AR (Blue)', color='tab:blue')
    # plt.plot(np.append(ir_x_plot, ir_x_plot[0]), np.append(ir_y_plot, ir_y_plot[0]), 
    #           marker='^', label='IR (Orange)', color='tab:orange')
    
    # plt.plot([ar_x_plot[0], ar_x_plot[2]], [ar_y_plot[0], ar_y_plot[2]], 
    #           color='tab:blue', linestyle=':', alpha=0.5)
    # plt.plot([ar_x_plot[1], ar_x_plot[3]], [ar_y_plot[1], ar_y_plot[3]], 
    #           color='tab:blue', linestyle=':', alpha=0.5)
    
    # plt.plot([ir_x_plot[0], ir_x_plot[2]], [ir_y_plot[0], ir_y_plot[2]], 
    #           color='tab:orange', linestyle=':', alpha=0.5)
    # plt.plot([ir_x_plot[1], ir_x_plot[3]], [ir_y_plot[1], ir_y_plot[3]], 
    #           color='tab:orange', linestyle=':', alpha=0.5)
    
    # plt.scatter(cent_ar_x, cent_ar_y, color='blue', s=100, marker='o', edgecolors='black', label='Centroid AR', zorder=5)
    # plt.scatter(cent_ir_x, cent_ir_y, color='orange', s=100, marker='X', edgecolors='black', label='Centroid IR', zorder=5)
    
    # offset_y = 0.02
    # plt.text(cent_ar_x, cent_ar_y - offset_y, f"C_AR: ({cent_ar_x:.2f}, {cent_ar_y:.2f})", 
    #           fontsize=9, color='blue', ha='center', va='top', fontweight='bold')
    # plt.text(cent_ir_x, cent_ir_y + offset_y, f"C_IR: ({cent_ir_x:.2f}, {cent_ir_y:.2f})", 
    #           fontsize=9, color='darkorange', ha='center', va='bottom', fontweight='bold')
    
    # for i in range(4):
    #     xa, ya = ar_x_plot[i], ar_y_plot[i]
    #     xb, yb = ir_x_plot[i], ir_y_plot[i]
    #     plt.plot([xa, xb], [ya, yb], color='red', linestyle='--', alpha=0.5)
    #     plt.text((xa + xb)/2, (ya + yb)/2, f"{dists[i]:.4f}", 
    #               fontsize=10, color='darkred', fontweight='bold')
    
    # plt.title(f'Max RMS Error: {max_err:.4f} BS_AR: {bs_ar}, BS_IR: {bs_ir}')
    # plt.xlabel('X-axis (mm)')
    # plt.ylabel('Y-axis (mm)')
    # plt.legend()
    # plt.grid(True)
    # plt.axis('equal')
    # plt.tight_layout()
    # plt.show()

df_result = pd.DataFrame(summary_list)
df_result = df_result[df_result['Max Error']<0.1]
df_result = df_result[df_result['Round AR'].isin(['1','2'])]
df_result = df_result[df_result['Round IR'].isin(['1','2'])]
mean = df_result['Max Error'].mean()
std = df_result['Max Error'].std()
print(mean, std)
bins = [-np.inf, mean-std, mean, mean+std, np.inf]
df_result['Rank'] = pd.cut(df_result['Max Error'], bins = bins, labels = ['A', 'B', 'C', 'D'])

rank_count = df_result['Rank'].value_counts().sort_index()
print(rank_count)
df_result = df_result.sort_values(by = ['Date_IR', 'BS_IR'], ascending = False).reset_index(drop=True)
df_result['Index_IR'] = df_result.groupby("BS_IR")['Date_IR'].transform(lambda s: pd.factorize(s)[0])

df_result.to_excel(r'\\172.18.106.23\csv7_all\BIINA\00 Database\Macth BS With Nexiv_history.xlsx',index= False)

df_to_sql = df_result[['Lot AR', 'Lot IR', 'BS_AR', 'BS_IR', 'Date_AR','Date_IR', 'Rank']]

engine = create_engine('mysql+pymysql://vip:123456@172.18.106.100/inadatabase')

column_type = {}

for col in df_to_sql:
    if col in ['Date_AR','Date_IR']:
        column_type[col] = DATETIME()
    else:
        column_type[col] = VARCHAR(60)

with engine.connect() as conn:
    conn.execute(text("DELETE FROM match_bs_history_with_nexiv"))
    conn.commit()
    
df_to_sql.to_sql(
    name = 'match_bs_history_with_nexiv',
    con = engine,
    if_exists = 'replace',
    index = False,
    # chunksize = 1000,
    dtype = column_type)
    
print("\n--- Save Complete ---")
# print(df_result)