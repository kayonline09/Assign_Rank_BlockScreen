import pandas as pd
import numpy as np
from itertools import product
import os
import pyodbc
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

                    if recipe == 'G5PX' and (len(lot) == 9 or lot in ['New','NEWBS']):
                        print(lot)
                        path_raw_data = os.path.join(path_raw_nexiv, raw)
                        data_list.append([side, recipe, lot, bs, round_ins, path_raw_data])

df_raw = pd.DataFrame(data_list, columns=['Side', 'Recipe', 'Lot', 'BS', 'Round', 'Path'])
df_raw = df_raw.drop_duplicates(subset = ['BS', 'Round'], keep='last')
df_raw = df_raw[df_raw['BS'].str.len() == 6]

df_raw = pd.merge(df_raw, df_hold, how = 'left', on = 'BS').fillna('Can_Use')
df_raw = pd.merge(df_raw, df_status, how = 'left', on = 'BS').fillna('Can_Use')
df_raw['Status'] = df_raw['REMARK'] + df_raw['STATUS']
df_raw = df_raw.drop(columns = ['REMARK', 'STATUS'])
df_raw['Status']  = df_raw['Status'].replace('Can_UseCan_Use', 'Can_Use')

if not df_raw.empty:
    df_raw = df_raw.drop_duplicates(subset='BS', keep='last')
    df_raw_ar = df_raw[df_raw['Side'] == 'AR']
    df_raw_ir = df_raw[df_raw['Side'] == 'IR']
else:
    df_raw_ar = pd.DataFrame()
    df_raw_ir = pd.DataFrame()

summary_list = []

for _, row_ir in df_raw_ir.iterrows():
    bs_ir = row_ir['BS']
    path_ir = row_ir['Path']
    status_ir = row_ir['Status']
    
    df_ir = pd.read_csv(path_ir, header=None).iloc[1:, 1:][[1, 2, 6]]

    for _, row_ar in df_raw_ar.iterrows():
        bs_ar = row_ar['BS']
        path_ar = row_ar['Path']
        status_ar = row_ar['Status']
        df_ar = pd.read_csv(path_ar, header=None).iloc[1:, 1:][[1, 2, 6]]

        df_ar_new = reshape(df_ar)
        df_ir_new = reshape(df_ir)
        
        ar_x_raw, ar_y_raw = get_coords(df_ar_new)
        ir_x_raw, ir_y_raw = get_coords(df_ir_new)
        
        #y_mid_ar = (min(ar_y_raw) + max(ar_y_raw)) / 2.0
        #ar_x_flipped = ar_x_raw
        #ar_y_flipped = [2*y_mid_ar - y for y in ar_y_raw]
        
        ir_x_no_flip = ir_x_raw
        ir_y_no_flip = ir_y_raw
        
        ar_x_sorted, ar_y_sorted = sort_angular(ar_x_raw, ar_y_raw)
        ir_x_sorted, ir_y_sorted = sort_angular(ir_x_no_flip, ir_y_no_flip)
        
        cx_ar, cy_ar = np.mean(ar_x_sorted), np.mean(ar_y_sorted)
        cx_ir, cy_ir = np.mean(ir_x_sorted), np.mean(ir_y_sorted)
        
        ir_x_trans = ir_x_sorted + (cx_ar - cx_ir)
        ir_y_trans = ir_y_sorted + (cy_ar - cy_ir)
        
        ang_ar = np.arctan2(ar_y_sorted[2] - ar_y_sorted[0], ar_x_sorted[2] - ar_x_sorted[0])
        ang_ir = np.arctan2(ir_y_trans[2] - ir_y_trans[0], ir_x_trans[2] - ir_x_trans[0])
        
        theta = ang_ar - ang_ir
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        
        ir_x_final = []
        ir_y_final = []
        for i in range(4):
            dx = ir_x_trans[i] - cx_ar
            dy = ir_y_trans[i] - cy_ar
            nx = cx_ar + (dx * cos_t - dy * sin_t)
            ny = cy_ar + (dx * sin_t + dy * cos_t)
            ir_x_final.append(nx)
            ir_y_final.append(ny)
        
        ir_x_final = np.array(ir_x_final)
        ir_y_final = np.array(ir_y_final)
        
        dists = np.sqrt((ar_x_sorted - ir_x_final)**2 + (ar_y_sorted - ir_y_final)**2)
        rms = np.sqrt((dists**2).mean())
        max_err = dists.max()
        
        summary_list.append({
            'BS_AR': bs_ar,
            'BS_IR': bs_ir,
            'Max Error': max_err,
            'RMS': rms,
            'Status AR': status_ar,
            'Status IR': status_ir
        })
        
        print(f"Pair: AR_{bs_ar} vs IR_{bs_ir} | Max Error: {max_err:.4f} | RMS: {rms:.4f}")
        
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
        #          marker='v', label='AR (Blue)', color='tab:blue')
        # plt.plot(np.append(ir_x_plot, ir_x_plot[0]), np.append(ir_y_plot, ir_y_plot[0]), 
        #          marker='^', label='IR (Orange)', color='tab:orange')
        
        # plt.plot([ar_x_plot[0], ar_x_plot[2]], [ar_y_plot[0], ar_y_plot[2]], 
        #          color='tab:blue', linestyle=':', alpha=0.5)
        # plt.plot([ar_x_plot[1], ar_x_plot[3]], [ar_y_plot[1], ar_y_plot[3]], 
        #          color='tab:blue', linestyle=':', alpha=0.5)
        
        # plt.plot([ir_x_plot[0], ir_x_plot[2]], [ir_y_plot[0], ir_y_plot[2]], 
        #          color='tab:orange', linestyle=':', alpha=0.5)
        # plt.plot([ir_x_plot[1], ir_x_plot[3]], [ir_y_plot[1], ir_y_plot[3]], 
        #          color='tab:orange', linestyle=':', alpha=0.5)
        
        # plt.scatter(cent_ar_x, cent_ar_y, color='blue', s=100, marker='o', edgecolors='black', label='Centroid AR', zorder=5)
        # plt.scatter(cent_ir_x, cent_ir_y, color='orange', s=100, marker='X', edgecolors='black', label='Centroid IR', zorder=5)
        
        # offset_y = 0.02
        # plt.text(cent_ar_x, cent_ar_y - offset_y, f"C_AR: ({cent_ar_x:.2f}, {cent_ar_y:.2f})", 
        #          fontsize=9, color='blue', ha='center', va='top', fontweight='bold')
        # plt.text(cent_ir_x, cent_ir_y + offset_y, f"C_IR: ({cent_ir_x:.2f}, {cent_ir_y:.2f})", 
        #          fontsize=9, color='darkorange', ha='center', va='bottom', fontweight='bold')
        
        # for i in range(4):
        #     xa, ya = ar_x_plot[i], ar_y_plot[i]
        #     xb, yb = ir_x_plot[i], ir_y_plot[i]
        #     plt.plot([xa, xb], [ya, yb], color='red', linestyle='--', alpha=0.5)
        #     plt.text((xa + xb)/2, (ya + yb)/2, f"{dists[i]:.4f}", 
        #              fontsize=10, color='darkred', fontweight='bold')
        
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
mean = df_result['Max Error'].mean()
std = df_result['Max Error'].std()

bins = [-np.inf, mean-std, mean, mean+std, np.inf]
df_result['Rank'] = pd.cut(df_result['Max Error'], bins = bins, labels = ['A', 'B', 'C', 'D'])

rank_count = df_result['Rank'].value_counts().sort_index()
print(rank_count)
df_result = df_result.sort_values(by = ['Rank', 'BS_IR'])

df_result.to_excel(r'\\172.18.106.23\csv7_all\BIINA\00 Database\Macth BS With Nexiv.xlsx',index= False)
# print("\n--- Summary DataFrame ---")
# print(df_result)