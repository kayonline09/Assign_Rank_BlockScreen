import pandas as pd
import numpy as np
from itertools import product
import matplotlib.pyplot as plt
import os
import glob

path_raw_nexiv = r"\\172.18.106.9\oe-fadata\PT\PUB_PT\14 DataRecord\07 Nexiv BS pattern"
imb = pd.read_csv(r"\\172.18.106.23\csv7_all\BIINA\00 Database\I-Mobile.csv",low_memory=False)

imb = imb[['UVIR Lot','Product', 'Printing AR Date', 'Printing IR Date','Printing AR Machine',  'Printing IR Machine']]


def reshape(df):
    df['pair_id'] = np.arange(len(df)) // 2
    df = df.pivot(index='pair_id', columns='XY', values=['Co', 'Value'])
    if len(df.columns) != 4:
        raise ValueError(f"Pivot ได้ {len(df.columns)} คอลัมน์ (คาด 4) — ข้อมูลอาจผิดรูปแบบ")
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
    return np.array([ldx, rdx, rux, lux]), np.array([ldy, rdy, ruy, luy])

def transform_coordinates(df, pitch_x=22.3, pitch_y=16.95, max_range=1.5):
    df = df.copy()

    # -- Reference points ----------------------------------
    origin = df[(df['X'] == 1) & (df['Y'] == 1)]
    ref_x  = df[(df['X'] == 4) & (df['Y'] == 1)]
    if origin.empty or ref_x.empty:
        raise ValueError("????? reference point (1,1) ???? (4,1)")

    x0, y0 = origin.iloc[0][['Px', 'Py']]
    x1, y1 = ref_x.iloc[0][['Px', 'Py']]

    # -- Translate -----------------------------------------
    df['Px_trans'] = df['Px'] - x0
    df['Py_trans'] = df['Py'] - y0

    # -- Rotate --------------------------------------------
    theta = np.arctan2(y1 - y0, x1 - x0)
    c, s  = np.cos(-theta), np.sin(-theta)

    df['Px_final'] = df['Px_trans'] * c - df['Py_trans'] * s
    df['Py_final'] = df['Px_trans'] * s + df['Py_trans'] * c

    # -- Ideal grid ----------------------------------------
    df['Ideal_Px'] = (df['X'] - 1) * pitch_x
    df['Ideal_Py'] = (df['Y'] - 1) * pitch_y

    # -- Deviation -----------------------------------------
    df['New_x'] = df['Px_final'] - df['Ideal_Px']
    df['New_y'] = df['Py_final'] - df['Ideal_Py']

    # -- Normalize New_x, New_y ??? max ??????? 1.5 --------
    scale_x = max_range / df['New_x'].abs().max()
    scale_y = max_range / df['New_y'].abs().max()

    df['New_x'] = df['New_x'] * scale_x
    df['New_y'] = df['New_y'] * scale_y

    # -- Cleanup -------------------------------------------
    df.drop(columns=['Px_trans', 'Py_trans'], inplace=True)
    return df

data_list = []
if os.path.exists(path_raw_nexiv):
    for raw in os.listdir(path_raw_nexiv):
        if raw.startswith('BS'):
            raw_sp = raw.split(' ')
            if len(raw_sp) > 2:
            # if len(raw_sp) > 2 and raw_sp[2] == 'PDX':
                lot_full = raw_sp[3]
                parts = lot_full.split('_')
                if len(parts) >= 5:
                    side, recipe, lot, bs, round_ins = parts[:5]
                    if (len(lot) == 9 or lot in ['New','NEWBS']) and round_ins in ['1', '2', '3', '4']:
                    # if recipe == 'G5PX' and (len(lot) == 9 or lot in ['New','NEWBS']) and round_ins in ['1', '2', '3', '4']:
                        path_raw_data = os.path.join(path_raw_nexiv, raw)
                        data_list.append([side, recipe, lot, bs, round_ins, path_raw_data])

df_raw = pd.DataFrame(data_list, columns=['Side', 'Recipe', 'UVIR Lot', 'BS', 'Round', 'Path'])
df_raw['UVIR Lot'] = df_raw['UVIR Lot'].astype(str).str.upper()
# df_raw = df_raw[df_raw['UVIR Lot'].isin(['PDX133120', 'PDX034237', 'PDX034316', 'PDX133118', 'PDX133146'])]
# df_raw = df_raw.drop_duplicates(subset = 'UVIR Lot', keep = 'last')

df_ar = df_raw[df_raw['Side'] == 'AR']
df_ir = df_raw[df_raw['Side'] == 'IR']

df_ar = df_ar.merge(imb, how = 'left', on = 'UVIR Lot')
df_ar = df_ar[['Side', 'Recipe', 'UVIR Lot', 'BS', 'Round', 'Path', 'Printing AR Date', 'Printing AR Machine']]
df_ar = df_ar.rename(columns = {'Printing AR Date': 'Printing Date'})

df_ir = df_ir.merge(imb, how = 'left', on = 'UVIR Lot')
df_ir = df_ir[['Side', 'Recipe', 'UVIR Lot', 'BS', 'Round', 'Path', 'Printing IR Date', 'Printing IR Machine']]
df_ir = df_ir.rename(columns = {'Printing IR Date': 'Printing Date'})

df_all = pd.concat([df_ar, df_ir], axis = 0).sort_values(by = ['Printing Date', 'Round']).reset_index(drop=True)
# df_all = df_all[df_all['Printing Date']>='2026-03-01']

base_dir = r"\\172.18.106.9\oe-fadata\PT\PUB_PT\14 DataRecord\08 Nexiv BS Pattern Picture"
os.makedirs(base_dir, exist_ok=True)

# ---- Loop plot ----
list_bs = df_all['BS'].unique().tolist()

# df_bs = df_all[df_all['UVIR Lot'].isin(['G62L17B25', 'G49L13B25', 'G29L13D25','AG1133137'])]

summary_list = []
for bs in list_bs:
    df_bs = df_all[df_all['BS'] == bs].reset_index(drop=True)

    df_bs = df_bs.sort_values(by = 'Printing Date')
    df_bs = df_bs.dropna(subset = 'Printing Date').reset_index(drop=True)
    if len(df_bs) < 3:
        continue
    
    main_recipe = df_bs.at[0, 'Recipe']
    
    bs_dir = os.path.join(base_dir, f'{main_recipe}_{bs}')
    os.makedirs(bs_dir, exist_ok=True)
    
    files = glob.glob(os.path.join(bs_dir, "*.png"))
    for f in files:
        try:
            os.remove(f)
        except OSError as e:
            print(f"Error deleting file {f}: {e}")
            
    # =======================
    # Summary figure (per BS)
    # =======================
    plt.figure(figsize=(8, 8))
    plt.title(f'Summary BS: {bs}')
    final_max_dist = 0
    max_x = 0
    max_y = 0
    
    df_first = pd.DataFrame()
    side_ = df_bs.at[0,'Side']
    recipe_ = df_bs.at[0,'Recipe']
    bs_ = df_bs.at[0,'BS']
    round_ = '1'
    path_ = r"C:\Users\OE-VIPICKER\Desktop\AVI Batfile\BS  PDX AR_G5PX_INTINTINT_99999_2_1_202603100946.csv"
    pt_date = '2026-01-01 00:00:01'
    ptmc_ = 'Auto Printing #00'
    
    initial_data = {'Side':side_, 'Recipe':recipe_,'UVIR Lot':'INTINTINT', 'BS':bs_, 'Round': round_, 'Path':path_, 'Printing Date': pt_date, 'Printing AR Machine': ptmc_, 'Printing IR Machine': ptmc_+" UVIR"}
    df_bs = pd.concat([pd.DataFrame([initial_data]), df_bs], ignore_index = True)
    for index, row in df_bs.iterrows():
        try:
            df_last = pd.DataFrame()
            
            recipe = row['Recipe']
            lot = row['UVIR Lot']
            path = row['Path']
            ptmc = row['Printing AR Machine']
            date = row['Printing Date']
            if pd.isna(ptmc):
                ptmc = row['Printing IR Machine']
            if pd.isna(ptmc):
                ptmc = ""
            try:
                df = pd.read_csv(path, header=None).iloc[1:, 1:][[1, 2, 6]]
                df = df.rename(columns ={1:'Co',2:'XY',6:'Value'})
            except:
                df = pd.read_csv(path, header=None).iloc[1:, :][[0, 1, 5]]
                df = df.rename(columns ={0:'Co', 1:'XY', 5:'Value'})
                
            df = reshape(df)
            df = transform_coordinates(df)

            mask = (
                (df['New_x'] > 1.5) | (df['New_x'] < -0.1) |
                (df['New_y'] > 1.5) | (df['New_y'] < -0.1)
            )
            df.loc[mask, ['New_x', 'New_y']] = np.nan
            
            if index == 0:
                df_first = df
                df_first = df[['X','Y','New_x', 'New_y']]
                df_first = df_first.rename(columns = {'New_x':'X_old','New_y':'Y_old'})
                
            if index == len(df_bs)-1 and index !=0 :
                df_last = df[['X','Y','New_x', 'New_y']]
                df_last = df_last.rename(columns = {'New_x':'X_new','New_y':'Y_new'})
            
            x = df.loc[(df['X']==4) & (df['Y']==5), 'New_x'].values[0]
            y = df.loc[(df['X']==4) & (df['Y']==5), 'New_y'].values[0]
            
            summary_list.append({'Index': index,'Recipe':recipe ,'Printing Machine': ptmc, 'Record Date':date, 'BS':bs, 'Lots':lot, 'X':x, 'Y':y})
            
            if index == len(df_bs)-1:
                df_compare = pd.merge(df_last, df_first, on = ['X', 'Y'], how = 'inner')
                cols_to_convert = ['X_new', 'X_old', 'Y_new', 'Y_old'] 
        
                for col in cols_to_convert:
                    df_compare[col] = pd.to_numeric(df_compare[col], errors='coerce')
                df_compare['Distance'] = np.sqrt((df_compare['X_new'] - df_compare['X_old'])**2 + (df_compare['Y_new'] - df_compare['Y_old'])**2)
                df_compare['1000Distance'] = df_compare['Distance']*1000
                idx_max = df_compare['1000Distance'].idxmax()
                
                max_distance = df_compare['1000Distance'].max()
                max_x = df_compare.loc[idx_max, 'X']
                max_y = df_compare.loc[idx_max, 'Y']
                
                if max_distance > 200:
                    max_x, max_y, max_distance = 0, 0, 0
                final_max_dist = max_distance
            # ---------- per-lot figure ----------
            plt_lot = plt.figure(figsize=(8, 8))
            plt.title(f'Recipe: {recipe} Printing: {ptmc} Lot: {lot} BS: {bs}')
            # plt.title(f'Recipe: {recipe} Printing: Lot: {lot} BS: {bs}')
            plt.scatter(df['New_x'], df['New_y'], s=50)

            for u_y in df['Y'].unique():
                sub = df[df['Y'] == u_y].sort_values('X')
                plt.plot(sub['New_x'], sub['New_y'], linewidth=1, color = 'orange')

            for u_x in df['X'].unique():
                sub = df[df['X'] == u_x].sort_values('Y')
                plt.plot(sub['New_x'], sub['New_y'], linewidth=1, color = 'orange')

            plt.xlabel('X-axis (mm)')
            plt.ylabel('Y-axis (mm)')
            plt.grid(True)
            plt.axis('equal')
            plt.tight_layout()
            print(index, recipe, bs, lot, ptmc)
            # plt.show()
            image_filename = os.path.join(bs_dir, f"{index}_{recipe}_{bs}_{lot}.png")
            plt.savefig(image_filename)
            plt.close(plt_lot)

            # ---------- add to summary ----------
            n_lot = len(df_bs)
            
            if index == 0:
                line_color = 'green'
                line_style = '-'
                line_width = 1
                line_label = 'First Lot'
            elif index == n_lot-1:
                line_color = 'red'
                line_style = '-'
                line_width = 1
                line_label = 'Last Lot'
            else:
                line_color = 'orange'
                line_style = '--'
                line_width = 0.5
                line_label = None
            plt.figure(1)
            plt.scatter(df['New_x'], df['New_y'], s=30, alpha=0.5)

            for u_y in df['Y'].unique():
                sub = df[df['Y'] == u_y].sort_values('X')
                plt.plot(sub['New_x'], sub['New_y'], 
                         linewidth=line_width,
                         color = line_color,
                         linestyle = line_style,
                         label = line_label)
                line_label = None

            for u_x in df['X'].unique():
                sub = df[df['X'] == u_x].sort_values('Y')
                plt.plot(sub['New_x'], sub['New_y'], 
                         linewidth=line_width,
                         color = line_color,
                         linestyle = line_style,
                         label = line_label)
                line_label = None
        except Exception as e:
            print(e)
            continue

    # ---------- save summary ----------
    plt.title(f'Summary BS: {bs} | Max: {final_max_dist:.2f} um at ({max_x}, {max_y})', fontsize=14)
    plt.xlabel('X-axis (mm)')
    plt.ylabel('Y-axis (mm)')
    plt.grid(True)
    plt.axis('equal')
    plt.tight_layout()
    plt.legend()
    summary_filename = os.path.join(bs_dir, f"Summary_{recipe}_{bs}.png")
    plt.savefig(summary_filename)
    plt.close()

df_result = pd.DataFrame(summary_list)
df_result = df_result.dropna(subset = 'X')
df_result['block'] = (df_result['Index'] == 0).cumsum()
df_result['dx'] = df_result.groupby('block')['X'].diff().fillna(0)
df_result['dy'] = df_result.groupby('block')['Y'].diff().fillna(0)
df_result['Diff'] = np.sqrt(df_result['dx']**2 + df_result['dy']**2)
df_result['Diff'] = df_result['Diff']*1000

df_result['x_start'] = df_result.groupby('block')['X'].transform('first')
df_result['y_start'] = df_result.groupby('block')['Y'].transform('first')
df_result['Diff_to_Start'] = np.sqrt(
    (df_result['X'] - df_result['x_start'])**2 + 
    (df_result['Y'] - df_result['y_start'])**2
)

df_result['Diff_to_Start'] = df_result['Diff_to_Start']*1000

df_result = df_result.drop(columns=['block', 'dx', 'dy', 'x_start', 'y_start'])

df_result.to_excel(r"\\172.18.106.55\FileTranfer_IT-OT\OE\OE-BI_INA\00 Database\Block Screen Difference.xlsx",index= False)
